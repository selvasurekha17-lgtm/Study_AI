"""Authentication, registration, profile, and password reset endpoints."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, log_audit
from app.config import settings
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.database import get_db
from app.models.platform import StudentLoginSession
from app.models.user import PasswordResetToken, StudentProfile, User, UserRole
from app.schemas import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_me(user: User) -> dict:
    profile = user.student_profile
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "profile": {
            "class_level": profile.class_level if profile else 12,
            "board": profile.board if profile else "CBSE",
            "target_year": profile.target_year if profile else 2027,
            "target_percentage": profile.target_percentage if profile else 90,
            "daily_study_minutes": profile.daily_study_minutes if profile else 120,
            "current_streak_days": profile.current_streak_days if profile else 0,
            "longest_streak_days": profile.longest_streak_days if profile else 0,
            "total_xp": profile.total_xp if profile else 0,
            "privacy_hide_email": profile.privacy_hide_email if profile else True,
            "reduced_motion": profile.reduced_motion if profile else False,
            "bio": profile.bio if profile else "",
        },
    }


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    email_norm = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT.value,  # Self-registration is always student role
        is_minor_consent_acknowledged=payload.is_minor_consent_acknowledged,
    )
    db.add(user)
    db.flush()

    db.add(StudentProfile(user_id=user.id, class_level=12, board="CBSE"))
    db.commit()
    db.refresh(user)

    log_audit(db, user.id, "student_registered", "user", user.id, request=request)
    token = create_access_token(user.id, user.role, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account has been disabled.")

    now = datetime.now(timezone.utc)
    user.last_login_at = now
    db.add(
        StudentLoginSession(
            user_id=user.id,
            login_at=now,
            last_active_at=now,
            ip_address=request.client.host if request.client else None,
            user_agent=(request.headers.get("user-agent") or "")[:250] or None,
        )
    )
    db.commit()
    db.refresh(user)

    log_audit(db, user.id, "user_login", "user", user.id, request=request)
    token = create_access_token(user.id, user.role, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    latest = (
        db.query(StudentLoginSession)
        .filter(
            StudentLoginSession.user_id == current_user.id,
            StudentLoginSession.logout_at.is_(None),
        )
        .order_by(StudentLoginSession.login_at.desc())
        .first()
    )
    if latest:
        latest.logout_at = now
        latest.last_active_at = now
        db.commit()
    log_audit(db, current_user.id, "user_logout", "user", current_user.id)
    return {"message": "Signed out successfully."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest = (
        db.query(StudentLoginSession)
        .filter(
            StudentLoginSession.user_id == current_user.id,
            StudentLoginSession.logout_at.is_(None),
        )
        .order_by(StudentLoginSession.login_at.desc())
        .first()
    )
    if latest:
        latest.last_active_at = datetime.now(timezone.utc)
        db.commit()
    return _serialize_me(current_user)


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    profile = current_user.student_profile
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()

    if payload.target_year is not None:
        profile.target_year = payload.target_year
    if payload.target_percentage is not None:
        profile.target_percentage = payload.target_percentage
    if payload.daily_study_minutes is not None:
        profile.daily_study_minutes = payload.daily_study_minutes
    if payload.privacy_hide_email is not None:
        profile.privacy_hide_email = payload.privacy_hide_email
    if payload.reduced_motion is not None:
        profile.reduced_motion = payload.reduced_motion
    if payload.bio is not None:
        profile.bio = payload.bio.strip()

    db.commit()
    db.refresh(current_user)
    return _serialize_me(current_user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email_norm).first()
    resp: dict = {
        "message": "If an account exists with that email, a password reset link/token has been generated."
    }
    if user:
        raw_token, token_hash = generate_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        db.commit()
        # In development only (no SMTP configured), return the token for local testing
        if settings.ENVIRONMENT == "development":
            resp["dev_reset_token"] = raw_token
            resp["note"] = "Development mode: configure SMTP/email provider for production delivery."
    return resp


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    token_hash = hash_reset_token(payload.token)
    rec = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=400, detail="Invalid or already-used reset token.")

    exp = rec.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    user = db.query(User).filter(User.id == rec.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    rec.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Password reset successfully. You can now sign in with your new password."}

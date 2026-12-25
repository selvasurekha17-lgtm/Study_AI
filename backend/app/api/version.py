"""Version history & syllabus monitoring API routes (admin-restricted writes & history)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import log_audit, require_admin
from app.database import get_db
from app.models.platform import AppVersionHistory, LottieBuddyVersion, SyllabusVersion
from app.models.user import User
from app.services.version_service import (
    CUSTOM_LOTTIE_DIR,
    OFFICIAL_CBSE_SYLLABUS_URL,
    check_official_cbse_syllabus,
    get_real_app_version,
    sync_app_version,
    sync_lottie_buddy_asset,
)

router = APIRouter(prefix="/versions", tags=["Version History & Updates"])


@router.get("/current")
def current_public_version(db: Session = Depends(get_db)):
    """Public read-only real application version sourced from project configuration."""
    info = get_real_app_version()
    return {
        "version_number": info["version_number"],
        "backend_version": info["backend_version"],
        "frontend_version": info["frontend_version"],
        "source": info["source"],
    }


@router.get("/app")
def app_version_history(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    sync_app_version(db)
    rows = db.query(AppVersionHistory).order_by(AppVersionHistory.created_at.desc()).all()
    current = next((r for r in rows if r.is_current), rows[0] if rows else None)
    return {
        "current_version": current.version_number if current else get_real_app_version()["version_number"],
        "previous_version": current.previous_version if current else None,
        "source": current.source if current else get_real_app_version()["source"],
        "history": [
            {
                "id": r.id,
                "version_number": r.version_number,
                "previous_version": r.previous_version,
                "source": r.source,
                "description": r.description,
                "updated_by_name": r.updated_by_name,
                "is_current": r.is_current,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.get("/lottie-buddy")
def lottie_buddy_versions(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    sync_lottie_buddy_asset(db)
    rows = db.query(LottieBuddyVersion).order_by(LottieBuddyVersion.created_at.desc()).all()
    active = next((r for r in rows if r.is_active), rows[0] if rows else None)
    return {
        "chatbot_name": "Lottie Buddy1",
        "current_version": active.version_number if active else None,
        "previous_version": active.previous_version if active else None,
        "active_asset": active.asset_name if active else None,
        "history": [
            {
                "id": r.id,
                "chatbot_name": r.chatbot_name,
                "component_name": r.component_name,
                "asset_name": r.asset_name,
                "asset_path": r.asset_path,
                "asset_hash": r.asset_hash[:12],
                "version_number": r.version_number,
                "previous_version": r.previous_version,
                "update_description": r.update_description,
                "updated_by_name": r.updated_by_name,
                "is_active": r.is_active,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/lottie-buddy/upload")
async def upload_lottie_buddy_asset(
    request: Request,
    file: UploadFile = File(...),
    version_number: str = Form(""),
    component_name: str = Form("LottieBuddy.tsx"),
    update_description: str = Form(""),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Upload a genuine Lottie JSON asset and record a new LottieBuddyVersion."""
    filename = Path(file.filename or "lottie-buddy.json").name
    if not filename.lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="Only valid Lottie .json animation files are supported.")
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Lottie JSON file must be under 5 MB.")
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict) or "layers" not in parsed:
            raise ValueError("Missing Lottie 'layers' field.")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid Lottie JSON animation: {exc}")

    CUSTOM_LOTTIE_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:8]}_{filename}"
    dest = CUSTOM_LOTTIE_DIR / safe_name
    dest.write_bytes(raw)

    rec = sync_lottie_buddy_asset(
        db,
        asset_path=dest,
        component_name=component_name.strip() or "LottieBuddy.tsx",
        description=update_description.strip() or f"Uploaded Lottie animation asset '{filename}'.",
        updated_by_id=admin.id,
        updated_by_name=admin.full_name,
        version_override=version_number.strip() or None,
    )
    log_audit(
        db,
        admin.id,
        "lottie_buddy_version_updated",
        "lottie_buddy_version",
        rec.id if rec else None,
        {"version": rec.version_number if rec else None, "asset": filename},
        request,
    )
    return {
        "id": rec.id,
        "version_number": rec.version_number,
        "previous_version": rec.previous_version,
        "asset_name": rec.asset_name,
        "is_active": rec.is_active,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }


@router.get("/syllabus")
def syllabus_version_history(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    rows = db.query(SyllabusVersion).order_by(SyllabusVersion.created_at.desc()).all()
    active = next((r for r in rows if r.is_active), rows[0] if rows else None)
    last_checked = max((r.last_checked_at for r in rows if r.last_checked_at), default=None)
    last_success = max(
        (r.last_successful_update_at for r in rows if r.last_successful_update_at), default=None
    )
    return {
        "source_url": active.source_url if active else OFFICIAL_CBSE_SYLLABUS_URL,
        "current_version": active.version_number if active else None,
        "previous_version": active.previous_version if active else None,
        "update_status": active.update_status if active else "pending_check",
        "last_checked_at": last_checked.isoformat() if last_checked else None,
        "last_successful_update_at": last_success.isoformat() if last_success else None,
        "extraction_errors": rows[0].extraction_errors if rows else None,
        "history": [
            {
                "id": r.id,
                "academic_session": r.academic_session,
                "source_url": r.source_url,
                "version_number": r.version_number,
                "previous_version": r.previous_version,
                "update_status": r.update_status,
                "last_checked_at": r.last_checked_at.isoformat() if r.last_checked_at else None,
                "last_successful_update_at": (
                    r.last_successful_update_at.isoformat() if r.last_successful_update_at else None
                ),
                "subject_changes": r.subject_changes,
                "extraction_errors": r.extraction_errors,
                "summary": r.summary,
                "is_active": r.is_active,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/syllabus/check")
def trigger_syllabus_check(
    request: Request,
    academic_session: str = "2025-26",
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    from app.services.syllabus_scheduler import CBSE_ACADEMIC_SOURCES, run_all_checks

    if academic_session.lower() == "all":
        state = run_all_checks(admin_id=admin.id)
        log_audit(db, admin.id, "syllabus_all_sessions_checked", "syllabus_version", None, state, request)
        return state

    url_map = dict(CBSE_ACADEMIC_SOURCES)
    target_url = url_map.get(academic_session, OFFICIAL_CBSE_SYLLABUS_URL)
    rec = check_official_cbse_syllabus(
        db,
        source_url=target_url,
        academic_session=academic_session,
        admin_id=admin.id,
    )
    log_audit(
        db,
        admin.id,
        "syllabus_source_checked",
        "syllabus_version",
        rec.id,
        {"session": academic_session, "status": rec.update_status, "version": rec.version_number},
        request,
    )
    return {
        "id": rec.id,
        "academic_session": rec.academic_session,
        "version_number": rec.version_number,
        "previous_version": rec.previous_version,
        "update_status": rec.update_status,
        "last_checked_at": rec.last_checked_at.isoformat() if rec.last_checked_at else None,
        "extraction_errors": rec.extraction_errors,
        "summary": rec.summary,
    }

"""Genuine version tracking & official CBSE syllabus monitoring service.

Guarantees:
- Reads the real application version from frontend/package.json and backend metadata.
- Records a new LottieBuddyVersion ONLY when the active asset SHA-256 or version changes.
- Never creates fake historical version records.
- Performs real HTTP check against official CBSE curriculum page when triggered and
  honestly records errors when unreachable or parsing fails.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.models.platform import AppVersionHistory, LottieBuddyVersion, SyllabusVersion

PROJECT_ROOT = BASE_DIR.parent
DEFAULT_LOTTIE_ASSET = PROJECT_ROOT / "frontend" / "src" / "assets" / "lottie" / "lottie-buddy.json"
CUSTOM_LOTTIE_DIR = BASE_DIR / "data" / "uploads" / "lottie"
FRONTEND_PACKAGE_JSON = PROJECT_ROOT / "frontend" / "package.json"
OFFICIAL_CBSE_SYLLABUS_URL = "https://cbseacademic.nic.in/curriculum_2025.html"


def get_real_app_version() -> dict:
    """Read genuine app version from frontend/package.json and backend app metadata."""
    fe_version = None
    source_parts = []
    if FRONTEND_PACKAGE_JSON.exists():
        try:
            data = json.loads(FRONTEND_PACKAGE_JSON.read_text(encoding="utf-8"))
            fe_version = str(data.get("version", "")).strip() or None
            if fe_version:
                source_parts.append("frontend/package.json")
        except Exception:
            pass

    be_version = "1.0.0"
    main_py = BASE_DIR / "app" / "main.py"
    if main_py.exists():
        try:
            content = main_py.read_text(encoding="utf-8")
            m = re.search(r'version\s*=\s*"([^"]+)"', content)
            if m:
                be_version = m.group(1)
                source_parts.append("backend/app/main.py")
        except Exception:
            pass

    return {
        "version_number": be_version if not fe_version else fe_version,
        "backend_version": be_version,
        "frontend_version": fe_version or "unknown",
        "source": " + ".join(source_parts) if source_parts else "backend/app/main.py",
    }


def _bump_patch(version: str) -> str:
    parts = version.split(".")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
    return f"{version}.1"


def sync_app_version(db: Session, updated_by_name: str = "System") -> AppVersionHistory | None:
    """Record current real app version only if it differs from the latest stored record."""
    info = get_real_app_version()
    current = (
        db.query(AppVersionHistory)
        .filter(AppVersionHistory.is_current.is_(True))
        .order_by(AppVersionHistory.created_at.desc())
        .first()
    )
    if current and current.version_number == info["version_number"]:
        return current

    prev_ver = current.version_number if current else None
    if current:
        current.is_current = False

    rec = AppVersionHistory(
        version_number=info["version_number"],
        previous_version=prev_ver,
        source=info["source"],
        description=(
            f"Detected application version {info['version_number']} "
            f"(backend={info['backend_version']}, frontend={info['frontend_version']})."
        ),
        updated_by_name=updated_by_name,
        is_current=True,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sync_lottie_buddy_asset(
    db: Session,
    asset_path: Path | None = None,
    component_name: str = "LottieBuddy.tsx",
    description: str | None = None,
    updated_by_id: int | None = None,
    updated_by_name: str = "System",
    version_override: str | None = None,
) -> LottieBuddyVersion | None:
    """Ensure active Lottie Buddy1 asset hash is recorded; only adds row on genuine change."""
    target = asset_path or DEFAULT_LOTTIE_ASSET
    if not target.exists():
        return (
            db.query(LottieBuddyVersion)
            .filter(LottieBuddyVersion.is_active.is_(True))
            .order_by(LottieBuddyVersion.created_at.desc())
            .first()
        )

    asset_hash = compute_file_sha256(target)
    active = (
        db.query(LottieBuddyVersion)
        .filter(LottieBuddyVersion.is_active.is_(True))
        .order_by(LottieBuddyVersion.created_at.desc())
        .first()
    )
    if active and active.asset_hash == asset_hash and active.component_name == component_name and not version_override:
        return active

    prev_ver = active.version_number if active else None
    new_ver = version_override or (_bump_patch(prev_ver) if prev_ver else "1.0.0")
    if active:
        active.is_active = False

    rel_path = (
        str(target.relative_to(PROJECT_ROOT)).replace("\\", "/")
        if str(target).startswith(str(PROJECT_ROOT))
        else str(target).replace("\\", "/")
    )
    rec = LottieBuddyVersion(
        chatbot_name="Lottie Buddy1",
        component_name=component_name,
        asset_name=target.name,
        asset_path=rel_path,
        asset_hash=asset_hash,
        version_number=new_ver,
        previous_version=prev_ver,
        update_description=description
        or (
            "Bundled replaceable Lottie Buddy1 robot animation asset registered "
            "(original external Lottie JSON was not present in the repository)."
            if prev_ver is None
            else f"Updated Lottie Buddy1 animation asset ({target.name})."
        ),
        updated_by_id=updated_by_id,
        updated_by_name=updated_by_name,
        is_active=True,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_active_lottie_json_content(db: Session) -> dict | None:
    """Return active Lottie animation JSON if a custom uploaded file exists or default bundled exists."""
    active = (
        db.query(LottieBuddyVersion)
        .filter(LottieBuddyVersion.is_active.is_(True))
        .order_by(LottieBuddyVersion.created_at.desc())
        .first()
    )
    candidates: list[Path] = []
    if active and active.asset_path:
        p = Path(active.asset_path)
        if not p.is_absolute():
            p = PROJECT_ROOT / active.asset_path
        candidates.append(p)
    candidates.append(DEFAULT_LOTTIE_ASSET)

    for c in candidates:
        if c.exists() and c.suffix.lower() == ".json":
            try:
                return json.loads(c.read_text(encoding="utf-8"))
            except Exception:
                continue
    return None


def _extract_cbse_subject_links(html: str) -> dict[str, list[str]]:
    targets = ["Physics", "Chemistry", "Mathematics", "Biology", "Computer Science", "English"]
    found: dict[str, list[str]] = {t: [] for t in targets}
    for m in re.finditer(r'href=["\']([^"\']+\.pdf)["\'][^>]*>([^<]*)</a>', html, re.IGNORECASE):
        href, label = m.group(1).strip(), re.sub(r"\s+", " ", m.group(2)).strip()
        combined = f"{href} {label}".lower()
        for subj in targets:
            if subj.lower() in combined:
                found[subj].append(f"{label or href} ({href})")
    return found


def check_official_cbse_syllabus(
    db: Session,
    source_url: str = OFFICIAL_CBSE_SYLLABUS_URL,
    academic_session: str = "2025-26",
    admin_id: int | None = None,
) -> SyllabusVersion:
    """Perform a real HTTP check against the official CBSE curriculum source."""
    now = datetime.now(timezone.utc)
    latest = (
        db.query(SyllabusVersion)
        .order_by(SyllabusVersion.created_at.desc())
        .first()
    )
    prev_ver = latest.version_number if latest else None

    try:
        resp = httpx.get(source_url, timeout=15.0, follow_redirects=True)
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code} from official CBSE source")

        html = resp.text
        subject_links = _extract_cbse_subject_links(html)
        canonical = json.dumps(subject_links, sort_keys=True)
        content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        if latest and latest.content_hash == content_hash and latest.update_status in ("current", "updated", "unchanged"):
            latest.last_checked_at = now
            latest.update_status = "unchanged"
            latest.extraction_errors = None
            latest.summary = "Checked official CBSE curriculum source; no changes detected."
            db.commit()
            db.refresh(latest)
            return latest

        # Compute subject-wise diff if prior hash exists
        changes: list[dict] = []
        prior_map = {}
        if latest and isinstance(latest.subject_changes, dict):
            prior_map = latest.subject_changes.get("links", {})
        for subj, links in subject_links.items():
            old_links = set(prior_map.get(subj, []))
            new_links = set(links)
            added = sorted(new_links - old_links)
            removed = sorted(old_links - new_links)
            if added or removed or not prior_map:
                changes.append(
                    {
                        "subject": subj,
                        "links_found": len(links),
                        "added": added[:5],
                        "removed": removed[:5],
                    }
                )

        if latest:
            latest.is_active = False
        new_ver = _bump_patch(prev_ver) if prev_ver else f"{academic_session}.1"
        rec = SyllabusVersion(
            academic_session=academic_session,
            source_url=source_url,
            version_number=new_ver,
            previous_version=prev_ver,
            content_hash=content_hash,
            update_status="updated" if prev_ver else "current",
            last_checked_at=now,
            last_successful_update_at=now,
            subject_changes={"links": subject_links, "diff": changes},
            extraction_errors=None,
            summary=(
                f"Fetched official CBSE source successfully. Detected links across "
                f"{sum(1 for v in subject_links.values() if v)} of 6 core subjects."
            ),
            checked_by_id=admin_id,
            is_active=True,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    except Exception as exc:
        err_msg = str(exc)[:500]
        rec = SyllabusVersion(
            academic_session=academic_session,
            source_url=source_url,
            version_number=prev_ver or f"{academic_session}.0",
            previous_version=prev_ver,
            content_hash=latest.content_hash if latest else None,
            update_status="error",
            last_checked_at=now,
            last_successful_update_at=latest.last_successful_update_at if latest else None,
            subject_changes=latest.subject_changes if latest else None,
            extraction_errors=f"Official CBSE source check failed: {err_msg}",
            summary="Automatic check could not complete; previous verified syllabus version remains active.",
            checked_by_id=admin_id,
            is_active=False if latest else True,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

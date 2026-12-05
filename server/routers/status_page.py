"""Public Status Page API router (zero-trust summary, aggregate and anonymized only)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from core.database import get_db
from services.system_service import build_public_status_summary

router = APIRouter(tags=["Status Page"])


@router.get("/api/status-page/summary")
def public_status_summary(request: Request, db: Session = Depends(get_db)):
    """Public read-only operational status summary across assets and synthetic probes."""
    return build_public_status_summary(db)

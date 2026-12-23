"""Transport-only Universal SNMP Network Devices HTTP API router."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.network_device_service import (
    create_device_entry,
    delete_device_entry,
    get_device_detail_payload,
    get_device_metrics_payload,
    list_devices_payload,
    poll_device_now_entry,
    test_snmp_adhoc_entry,
    update_device_entry,
    update_interface_config,
)

router = APIRouter(tags=["Network Devices"])


def _require_network_manage(user: User) -> None:
    if user.is_master_admin:
        return
    if user.role in ("operator", "operator_utama", "operator-utama") and (user.has_perm("can_probing") or user.has_perm("can_manage_servers")):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: Operator network/probing permission is required",
    )


@router.get("/api/network-devices")
def list_network_devices(
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_devices_payload(db, search=search, status_filter=status_filter)


@router.get("/api/network-devices/{device_id}")
def get_network_device(
    device_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_device_detail_payload(db, device_id, user)


@router.post("/api/network-devices/test-adhoc")
async def test_network_device_adhoc(
    body: dict = Body(...),
    user: User = Depends(get_current_user),
):
    _require_network_manage(user)
    return await test_snmp_adhoc_entry(body)


@router.post("/api/network-devices")
async def create_network_device(
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_network_manage(user)
    return await create_device_entry(db, user, body)


@router.put("/api/network-devices/{device_id}")
async def update_network_device(
    device_id: int,
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_network_manage(user)
    return await update_device_entry(db, user, device_id, body)


@router.delete("/api/network-devices/{device_id}")
def delete_network_device(
    device_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_network_manage(user)
    return delete_device_entry(db, user, device_id)


@router.post("/api/network-devices/{device_id}/poll")
async def poll_network_device_now(
    device_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_network_manage(user)
    return await poll_device_now_entry(db, device_id, user)


@router.put("/api/network-devices/{device_id}/interfaces/{iface_id}")
def configure_network_interface(
    device_id: int,
    iface_id: int,
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_network_manage(user)
    return update_interface_config(db, user, device_id, iface_id, body)


@router.get("/api/network-devices/{device_id}/metrics")
def get_network_device_metrics(
    device_id: int,
    interface_id: Optional[int] = None,
    hours: int = 6,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_device_metrics_payload(db, device_id, interface_id=interface_id, hours=hours)

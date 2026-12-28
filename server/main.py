import asyncio
import logging
from contextlib import asynccontextmanager
import os
import re
import secrets
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from config import settings
from core.database import SessionLocal
from core.schema_sync import ensure_schema_columns
from routers import api_agent, auth, servers, problems, terminal, files, users, audit, probes, maintenance, status_page, reports, network_devices, messages, trusted_ssh
from routers import settings as settings_router
from services.operator_message_service import prune_operator_messages, sync_operator_messages
from services.problem_service import check_all_servers_stale, run_retention_prune
from services.probe_service import run_due_probes
from services.snmp_service import run_due_network_devices
from services.maintenance_service import evaluate_maintenance_windows


def _run_stale_and_maintenance_tick() -> None:
    """Run synchronous stale-host and maintenance-window checks in a worker thread."""
    db = SessionLocal()
    try:
        check_all_servers_stale(db)
        evaluate_maintenance_windows(db)
        sync_operator_messages(db)
    except Exception as exc:
        db.rollback()
        logging.getLogger("pantau").warning("Stale/maintenance tick failed: %s", exc)
    finally:
        db.close()


def _run_retention_tick() -> None:
    """Run synchronous retention pruning in a worker thread."""
    db = SessionLocal()
    try:
        run_retention_prune(db)
        prune_operator_messages(db)
    except Exception as exc:
        db.rollback()
        logging.getLogger("pantau").warning("Retention tick failed: %s", exc)
    finally:
        db.close()


async def _stale_monitor_loop():
    """Periodically evaluate host connectivity, maintenance windows, and synthetic probes."""
    while True:
        await asyncio.sleep(15)
        await asyncio.to_thread(_run_stale_and_maintenance_tick)
        try:
            await run_due_probes(SessionLocal)
        except Exception:
            logging.getLogger("pantau").exception("Error in _stale_monitor_loop run_due_probes")
        try:
            await run_due_network_devices(SessionLocal)
        except Exception:
            logging.getLogger("pantau").exception("Error in _stale_monitor_loop run_due_network_devices")


async def _retention_loop():
    """Periodically prune expired sessions and old telemetry/audit/command history."""
    while True:
        await asyncio.sleep(3600)
        await asyncio.to_thread(_run_retention_tick)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(ensure_schema_columns)
    from services.ai_advisor_service import register_auto_incident_ai_hooks
    register_auto_incident_ai_hooks()
    task = asyncio.create_task(_stale_monitor_loop())
    ret_task = asyncio.create_task(_retention_loop())
    try:
        yield
    finally:
        task.cancel()
        ret_task.cancel()


app = FastAPI(
    title="Pantau Server",
    version=settings.APP_VERSION,
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


_AGENT_LOG_MUTATION_RE = re.compile(r"^/api/logs/\d+/(?:status|progress|result)$")


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    path = request.url.path
    is_agent_api_key_route = (
        bool(request.headers.get("x-api-key"))
        and (
            path.startswith(("/api/report", "/api/commands", "/api/agent/"))
            or bool(_AGENT_LOG_MUTATION_RE.match(path))
        )
    )
    if (
        request.method in ("POST", "PUT", "PATCH", "DELETE")
        and request.url.path.startswith("/api/")
        and request.url.path not in ("/api/auth/login", "/api/auth/login-2fa")
        and "pantau_session" in request.cookies
        and not request.headers.get("authorization", "").lower().startswith("bearer ")
        and not is_agent_api_key_route
    ):
        csrf_cookie = request.cookies.get("pantau_csrf", "")
        csrf_header = request.headers.get("x-csrf-token", "")
        if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
            return JSONResponse(status_code=403, content={"detail": "CSRF validation failed"})

    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    response.headers.setdefault("X-Request-ID", req_id)
    response.headers.setdefault("X-Process-Time-Ms", str(elapsed_ms))
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' ws: wss:; "
        "frame-ancestors 'self'; base-uri 'self'; form-action 'self'",
    )
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


if settings.allowed_origins_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )

# Include Backend Routers
app.include_router(api_agent.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(servers.router)
app.include_router(files.router)
app.include_router(problems.router)
app.include_router(terminal.router)
app.include_router(audit.router)
app.include_router(settings_router.router)
app.include_router(probes.router)
app.include_router(maintenance.router)
app.include_router(status_page.router)
app.include_router(reports.router)
app.include_router(network_devices.router)
app.include_router(messages.router)
app.include_router(trusted_ssh.router)

@app.get("/api/health")
def healthcheck():
    return {"status": "ok", "app": "pantau-server", "version": settings.APP_VERSION}


@app.get("/api/system/version")
def system_version():
    return {"version": settings.APP_VERSION, "app": "pantau-server"}

# Static Files & SPA fallback
frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    dist_real = os.path.realpath(frontend_dist)

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        clean_rel = full_path.lstrip("/")
        if clean_rel == "api" or clean_rel.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "API endpoint not found"})
        target_real = os.path.realpath(os.path.join(dist_real, clean_rel))
        if (
            os.path.commonpath([dist_real, target_real]) == dist_real
            and os.path.isfile(target_real)
        ):
            return FileResponse(target_real)
        return FileResponse(os.path.join(dist_real, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.SERVER_HOST, port=settings.SERVER_PORT, reload=True)

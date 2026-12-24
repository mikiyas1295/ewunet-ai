import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import admin, analyses, auth, reports, users
from app.core.config import get_settings
from app.core.db import Base, init_engine

log = logging.getLogger("ewunet")


class SecurityMiddleware(BaseHTTPMiddleware):
    """Security headers, request-size cap, and Origin check for state-changing requests."""

    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        if int(request.headers.get("content-length") or 0) > s.max_request_bytes:
            return JSONResponse({"error": {"code": "too_large", "message": "Request too large."}}, status_code=413)
        origin = request.headers.get("origin")
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and origin and origin not in s.allowed_origins:
            return JSONResponse({"error": {"code": "bad_origin", "message": "Origin not allowed."}}, status_code=403)
        resp = await call_next(request)
        resp.headers.update({
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
        })
        if s.cookie_secure:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="Ewunet AI API", version="0.1.0", docs_url="/docs", openapi_url="/api/v1/openapi.json")
    app.add_middleware(SecurityMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=s.allowed_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token"])

    @app.exception_handler(HTTPException)
    async def http_exc(_: Request, exc: HTTPException):
        d = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
        return JSONResponse({"error": d}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def val_exc(_: Request, exc: RequestValidationError):
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]  # no input values echoed back
        return JSONResponse({"error": {"code": "validation_error", "message": "Invalid input.", "fields": fields}}, status_code=422)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        log.exception("unhandled error")  # stack trace in server log only
        return JSONResponse({"error": {"code": "internal_error", "message": "Something went wrong."}}, status_code=500)

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(analyses.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")

    @app.get("/api/v1/health", tags=["system"])
    def health():
        return {"status": "ok"}

    return app


def get_app() -> FastAPI:  # run with: uvicorn app.main:get_app --factory
    from app import models  # noqa: F401  (registers tables)
    engine = init_engine()
    if get_settings().env == "development":
        Base.metadata.create_all(bind=engine)  # production uses Alembic migrations instead
    from app.workers.jobs import recover_interrupted
    recover_interrupted()
    return create_app()

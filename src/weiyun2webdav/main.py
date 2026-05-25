import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

from weiyun2webdav.auth import AuthError
from weiyun2webdav.backend import WeiyunBackendError
from weiyun2webdav.config import Settings, load_settings
from weiyun2webdav.dav import create_dav_router
from weiyun2webdav.factory import BackendFactory, create_backend_factory
from weiyun2webdav.mcp import WeiyunMcpError


def create_app(
    settings: Settings | None = None,
    backend_factory: BackendFactory | None = None,
) -> FastAPI:
    resolved_settings = settings or load_settings()
    resolved_factory = backend_factory or create_backend_factory(resolved_settings)
    app = FastAPI(title="weiyun2webdav")
    _install_handlers(app)
    app.include_router(
        create_dav_router(
            resolved_factory,
            resolved_settings.tmp_dir,
            resolved_settings.dav_prefix,
        ),
        prefix=resolved_settings.dav_prefix,
    )
    return app


def main() -> None:
    uvicorn.run("weiyun2webdav.main:create_app", factory=True, host="0.0.0.0", port=8000)


def _install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AuthError)
    async def auth_error(request: Request, exc: AuthError):
        return PlainTextResponse(
            str(exc),
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="weiyun2webdav"'},
        )

    @app.exception_handler(WeiyunBackendError)
    async def backend_error(_request: Request, exc: WeiyunBackendError):
        return PlainTextResponse(str(exc), status_code=400)

    @app.exception_handler(WeiyunMcpError)
    async def mcp_error(_request: Request, exc: WeiyunMcpError):
        return PlainTextResponse(str(exc), status_code=502)

    @app.exception_handler(ValueError)
    async def value_error(_request: Request, exc: ValueError):
        return PlainTextResponse(str(exc), status_code=400)

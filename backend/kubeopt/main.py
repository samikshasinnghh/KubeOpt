import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from kubeopt.api.routes import dashboard, health, recommendations
from kubeopt.config import get_settings
from kubeopt.errors import KubeOptError
from kubeopt.logging import setup_logging

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.include_router(health.router)
    app.include_router(dashboard.router)
    app.include_router(recommendations.router)

    @app.exception_handler(KubeOptError)
    async def handle_kubeopt_error(request: Request, exc: KubeOptError) -> JSONResponse:
        logger.warning("%s on %s: %s", exc.code, request.url.path, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    return app


app = create_app()

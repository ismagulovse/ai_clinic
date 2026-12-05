"""The single ASGI application."""

from fastapi import FastAPI

from clinic_api.database import make_engine
from clinic_api.errors import internal_error_handler
from clinic_api.health import router as health_router
from clinic_api.modules.registry import register_modules
from clinic_api.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Clinic API")
    app.state.engine = make_engine(settings.database_url.get_secret_value())
    register_modules(app)
    app.include_router(health_router)
    app.add_exception_handler(Exception, internal_error_handler)
    return app


app = create_app()

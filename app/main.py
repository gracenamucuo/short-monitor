from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_database
from app.routers.accounts import router as accounts_router
from app.routers.fetch import router as fetch_router
from app.routers.keywords import router as keywords_router
from app.routers.pages import router as pages_router
from app.routers.videos import router as videos_router
from app.services import scheduler_service


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug)

    app.mount("/static", StaticFiles(directory="app/static"), name="static")
    app.include_router(pages_router)
    app.include_router(videos_router)
    app.include_router(keywords_router)
    app.include_router(accounts_router)
    app.include_router(fetch_router)

    @app.on_event("startup")
    def on_startup() -> None:
        init_database()
        scheduler_service.start_scheduler()

    @app.on_event("shutdown")
    def on_shutdown() -> None:
        scheduler_service.shutdown_scheduler()

    return app


app = create_app()

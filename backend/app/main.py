from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes.auth import router as auth_router
from app.routes.chat import router as chat_router
from app.routes.health import router as health_router
from app.routes.history import router as history_router
from app.routes.sources import router as sources_router
from app.store import store

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    # Touch the store so database tables and seed data are ensured on boot.
    _ = store

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(sources_router)
app.include_router(history_router)
app.include_router(chat_router)

from __future__ import annotations

import logging
from logging import StreamHandler

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from .config import settings
from .database import lifespan
from .routers import auth as auth_router
from .routers import stats as stats_router
from .routers import ws as ws_router
from .routers import alerts as alerts_router
from .routers import thresholds as thresholds_router


def setup_logging() -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not root.handlers:
        handler = StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s")
        handler.setFormatter(formatter)
        root.addHandler(handler)


setup_logging()
app = FastAPI(title="Monitoring System", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(stats_router.router)
app.include_router(ws_router.router)
app.include_router(alerts_router.router)
app.include_router(thresholds_router.router)


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


# Простая точка входа UI
@app.get("/")
async def root_redirect():
    return RedirectResponse(url="/ui/login.html")


# Статика UI
app.mount("/ui", StaticFiles(directory="app/static", html=True), name="ui")

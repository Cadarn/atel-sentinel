"""FastAPI Application Factory for ATel-Sentinel."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from atel_sentinel.api.routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="ATel-Sentinel Backend API",
        description="Autonomous Astronomy Agent API for Transient Intelligence, Scientific Entity Extraction & Knowledge Graphs",
        version="0.1.0"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    return app


app = create_app()

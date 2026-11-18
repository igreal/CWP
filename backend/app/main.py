"""CWP10 API — arranque limpio (BD vacía hasta /api/setup)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agents, auth, governance, misc
from app.core.otel import init_otel
from app.db import Base, engine

app = FastAPI(title="CWP10", version="10.0.0-dev")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5180", "http://frontend:5180"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_otel(app, engine)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)


@app.get("/health")
def health():
    return {"status": "ok", "version": "10.0.0-dev"}


app.include_router(auth.router)
app.include_router(agents.router)
app.include_router(governance.router)
app.include_router(misc.router)

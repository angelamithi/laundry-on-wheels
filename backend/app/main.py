import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Base, SessionLocal, engine
from .routers import admin, auth, customer, payments, rider
from .seed import ensure_seed

settings = get_settings()
settings.check()
logging.basicConfig(level=logging.INFO)



@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_seed(db)
    yield


app = FastAPI(title="Laundry on Wheels API", lifespan=lifespan, docs_url=None if settings.is_production else "/docs",
              redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])

for r in (auth.router, customer.router, rider.router, admin.router, payments.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True, "mpesa": settings.mpesa_env, "ai": bool(settings.anthropic_api_key)}

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.config import settings
from app.db.database import engine
from app.db.models.models import Base

# ------------------------------
# ROUTERS — CLEAN STRUCTURE
# ------------------------------

# Mentorship (single parent router)
from app.routes.mentorship import router as mentorship_router

# Fellowship
from app.routes.fellowship.fellowships import router as fellowships_router
from app.routes.fellowship.fellowship_admin import router as fellowship_admin_router
from app.routes.fellowship.fellowship_status import router as fellowship_status_router

# System
from app.routes.system.admin import router as admin_router
from app.routes.system.auth import router as auth_router
from app.routes.system.creators import router as creators_router
from app.routes.system.users import router as users_router


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lawvriksh.service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle"""
    logger.info("🚀 Starting LawVriksh Mentorship & Fellowship Service")

    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created / verified")
    except Exception as e:
        logger.error(f"❌ DB initialization error: {e}")
        raise

    yield

    logger.info("👋 Shutting down LawVriksh Service")


app = FastAPI(
    title="LawVriksh Mentorship & Fellowship Service",
    description="Handles Mentorship, Fellowship & System APIs.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc" if settings.DEBUG else None
)


# ------------------------------------------------------
# CORS
# ------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------
# ROUTER MOUNTING
# ------------------------------------------------------

# 1️⃣ Mentorship (from __init__.py)
app.include_router(mentorship_router, prefix="/api/mentorship")

# 2️⃣ Fellowship
app.include_router(fellowships_router, prefix="/api/fellowships")
app.include_router(fellowship_admin_router, prefix="/api/fellowships/admin")
app.include_router(fellowship_status_router, prefix="/api/fellowships/status")

# 3️⃣ System
app.include_router(admin_router, prefix="/api/system/admin")
app.include_router(auth_router, prefix="/api/system/auth")
app.include_router(creators_router, prefix="/api/system/creators")
app.include_router(users_router, prefix="/api/system/users")


# ------------------------------------------------------
# BASIC ROUTES
# ------------------------------------------------------
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "LawVriksh Mentorship & Fellowship"}


@app.get("/")
async def root():
    return {
        "message": "LawVriksh Mentorship & Fellowship Service",
        "version": "2.0.0",
        "status": "running",
        "docs_url": "/docs" if settings.DEBUG else "disabled",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )

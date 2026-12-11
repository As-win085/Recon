from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.config import Settings

from app.api.knowledge import router as knowledge_router
from app.api.guardrails import router as guardrails_router
from app.api.organization import router as organization_router
from app.api.policies import router as policies_router
from app.api.assistant import router as assistant_router
from app.api.agents import router as agents_router
from app.auth.router import router as auth_router

settings = Settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(knowledge_router)
app.include_router(guardrails_router)
app.include_router(organization_router)
app.include_router(policies_router)
app.include_router(assistant_router)
app.include_router(auth_router)
app.include_router(agents_router)


@app.get("/")
async def root():
    return {
        "name": "Recon",
        "message": "Recon backend is running.",
        "version": "0.1.0",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "recon-backend",
    }


@app.get("/ready")
async def readiness():
    try:
        from app.database import check_database_connection
        await check_database_connection()
        return {
            "status": "ready",
            "database": "connected",
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "database": "disconnected",
                "error": str(exc),
            },
        )
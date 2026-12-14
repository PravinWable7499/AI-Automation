
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.database import engine
from backend.routes.auth_routes import router as auth_router
from backend.routes.dashboard_routes import router as dashboard_router
from backend.routes.lead_enrichment_routes import router as lead_enrichment_router

from backend.routes.buyer_discovery_routes import (
    router as buyer_discovery_router
)
# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="AI Steel Sales Automation",
    description="AI Agentic B2B Sales Automation System",
    version="1.0.0"
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# HOME / HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "status": "success",
        "message": "AI Steel Sales Automation API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "success",
        "message": "Backend is running"
    }


# --------------------------------------------------
# DATABASE CONNECTION TEST
# --------------------------------------------------

@app.get("/test-db")
def test_database():

    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT version()")
            )

            database_version = result.scalar()

        return {
            "status": "success",
            "message": "Neon PostgreSQL connected successfully",
            "database_version": database_version
        }

    except Exception as e:

        return {
            "status": "error",
            "message": str(e)
        }


# --------------------------------------------------
# ROUTE REGISTRATION
# --------------------------------------------------


app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(buyer_discovery_router)
app.include_router(lead_enrichment_router)


# --------------------------------------------------
# APPLICATION STARTUP MESSAGE
# --------------------------------------------------

@app.on_event("startup")
def startup_event():

    print("========================================")
    print(" AI STEEL SALES AUTOMATION")
    print(" Backend Started Successfully")
    print("========================================")
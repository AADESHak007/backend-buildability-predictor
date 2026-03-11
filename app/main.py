from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

from app.routers import analyze , utils

## app instance : ----

app = FastAPI(
    title= "Buildability Predictor API",
    description=(
        "Automates the App Gap ASO Winnability SOP. "
        "Searches both App Store and Google Play for a brand keyword, "
        "analyzes competitor metadata using AI, scores the opportunity "
        "out of 100, and returns a verdict with recommended app title."
    ),
    version= "1.0.0"
)

#CORS open for all for now 

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "development" else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Icluding Routers
app.include_router(analyze.router)
app.include_router(utils.router)

# app startup

@app.on_event("startup")
async def on_startup():
    print("ASO analyszation API started")
    print (f"Environment: {settings.app_env}")
    print (f"Cache TTL: {settings.cache_ttl}")
    print (f"Max store results: {settings.max_store_results}")

# app shutdown

@app.on_event("shutdown")
async def on_shutdown():
    print("ASO analyszation API shutdown")
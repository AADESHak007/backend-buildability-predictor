from fastapi import APIRouter

from app.core.cache import cache
from app.core.config import settings
from app.models.schemas import (
    CacheClearResponse,
    CacheStatsResponse,
    HealthResponse,
)

router = APIRouter(tags=["Utilities"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version="1.0.0",
        environment=settings.app_env,
    )


@router.get(
    "/cache/stats",
    response_model=CacheStatsResponse,
    summary="See all currently cached keywords",
)
async def cache_stats() -> CacheStatsResponse:
    keys = cache.keys()
    return CacheStatsResponse(
        cached_keywords=keys,
        total_cached=len(keys),
    )


@router.delete(
    "/cache",
    response_model=CacheClearResponse,
    summary="Clear the entire cache",
)
async def clear_cache() -> CacheClearResponse:
    count = cache.clear()
    return CacheClearResponse(
        cleared=count,
        message=f"Cleared {count} cached result(s).",
    )


@router.delete(
    "/cache/{keyword}",
    response_model=CacheClearResponse,
    summary="Clear cache for a single keyword",
)
async def clear_keyword_cache(keyword: str) -> CacheClearResponse:
    deleted = cache.delete(keyword.lower().strip())
    return CacheClearResponse(
        cleared=1 if deleted else 0,
        message=f"Cache for '{keyword}' cleared." if deleted else f"'{keyword}' was not cached.",
    )

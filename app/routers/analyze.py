import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.core.cache import cache
from app.core.config import settings
from app.models.schemas import (
    AnalysisReport,
    AnalyzeRequest,
    BatchAnalyzeRequest,
    BatchAnalysisReport,
    StoreSearchResult,
    Store
)
from app.services.app_store import search_app_store
from app.services.play_store import search_play_store
from app.services.ai_analysis import analyze_competitors
from app.services.scoring import calculate_score, format_as_markdown
from app.services.market_intel import fetch_market_intel

router = APIRouter(prefix="/analyze", tags=["Analysis"])
logger = logging.getLogger(__name__)


# ── Core pipeline (reused by single + batch) ─────────────────────────────────
async def _run_pipeline(keyword: str) -> AnalysisReport:
    """
    Runs the full 5-step pipeline for one keyword.
    Returns a cached result immediately if available.
    """
    keyword_clean = keyword.strip()
    cache_key = keyword_clean.lower()

    # Step 0: Cache check
    cached = cache.get(cache_key)
    if cached:
        cached.cached = True
        return cached

    # Step 1 + 2: Market Intelligence (New Step 2)
    # Fetch Volume, KD, and Suggestions
    market_intel = await fetch_market_intel(keyword_clean)

    # Step 3: Fetch both stores (with error hardening)
    try:
        app_store_result = await search_app_store(keyword_clean, max_results=settings.max_store_results)
    except Exception as exc:
        logger.error(f"App Store search failed for {keyword_clean}: {exc}")
        app_store_result = StoreSearchResult(store=Store.APP_STORE, keyword=keyword_clean)

    try:
        play_store_result = await search_play_store(keyword_clean, max_results=settings.max_store_results)
    except Exception as exc:
        logger.error(f"Play Store search failed for {keyword_clean}: {exc}")
        play_store_result = StoreSearchResult(store=Store.PLAY_STORE, keyword=keyword_clean)

    # Step 4: Combine all competitors for AI analysis
    all_competitors = app_store_result.competitors + play_store_result.competitors
    ai_result = await analyze_competitors(keyword_clean, all_competitors)

    # Step 5: Score
    report = calculate_score(keyword_clean, app_store_result, play_store_result, ai_result)

    # Step 6: Inject Market Intel data into the report
    report.search_popularity = market_intel.get("search_popularity")
    report.keyword_difficulty = market_intel.get("keyword_difficulty")
    report.market_suggestions = market_intel.get("market_suggestions", [])

    # Step 7: Cache
    cache.set(cache_key, report)

    return report


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/",
    summary="Analyze a single keyword",
    description=(
        "Runs the full ASO Winnability SOP for one brand keyword. "
        "Searches both App Store and Google Play, runs AI competitor analysis, "
        "and returns a scored report with verdict and recommended app title."
    ),
)
async def analyze_single(
    request: AnalyzeRequest, 
    format: str = Query("json", description="Response format: 'json' or 'markdown'")
):
    report = await _run_pipeline(request.keyword)
    
    if format == "markdown":
        markdown_content = format_as_markdown(report)
        return PlainTextResponse(content=markdown_content)
        
    return report


@router.post(
    "/batch",
    response_model=BatchAnalysisReport,
    summary="Analyze up to 25 keywords at once",
    description=(
        "Runs the full pipeline for each keyword. "
        "Keywords are processed sequentially with a 1s delay to avoid rate limiting. "
        "Failed keywords are included in results with an error field set. "
        "Max 25 keywords per request."
    ),
)
async def analyze_batch(request: BatchAnalyzeRequest) -> BatchAnalysisReport:
    # Deduplicate while preserving order
    seen = set()
    unique_keywords = []
    for kw in request.keywords:
        kw_clean = kw.lower().strip()
        if kw_clean not in seen:
            seen.add(kw_clean)
            unique_keywords.append(kw)

    results = []
    for i, kw in enumerate(unique_keywords):
        # Add a 1-second delay between keywords (except before the first one)
        if i > 0:
            await asyncio.sleep(1)
            
        try:
            report = await _run_pipeline(kw)
            results.append(report)
        except Exception as exc:
            results.append(AnalysisReport(
                keyword=kw,
                verdict="Skip",
                score=0,
                scoring_breakdown={}, # Type error if expected ScoringBreakdown
                error=str(exc),
            ))

    failed = sum(1 for r in results if r.error is not None)

    return BatchAnalysisReport(
        total=len(results),
        completed=len(results) - failed,
        failed=failed,
        results=results,
    )

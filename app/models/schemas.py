from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────

class Verdict(str, Enum):
    INSTANT_WIN  = "Instant Win"
    STRONG       = "Strong"
    MODERATE     = "Moderate"
    HARD         = "Hard"
    SKIP         = "Skip"
    DISQUALIFIED = "Disqualified"


class Store(str, Enum):
    APP_STORE  = "app_store"
    PLAY_STORE = "play_store"

class AnalyzeRequest(BaseModel):
    """Single keyword analysis request."""
    keyword: str = Field(
        ...,
        min_length=2,
        max_length=100,
        examples=["namelix"],
        description="Brand name to research (e.g. 'namelix', 'tinywow')"
    )

    class Config:
        json_schema_extra = {
            "example": {"keyword": "namelix"}
        }


class BatchAnalyzeRequest(BaseModel):
    """Batch analysis — up to 25 keywords at once."""
    keywords: list[str] = Field(
        ...,
        min_length=1,
        max_length=25,
        examples=[["namelix", "tinywow", "numbeo"]],
        description="List of brand names to analyze (max 25)"
    )

    class Config:
        json_schema_extra = {
            "example": {"keywords": ["namelix", "tinywow", "numbeo"]}
        }


# ─────────────────────────────────────────────
# 2. Internal Models (service → service)
# ─────────────────────────────────────────────

class CompetitorApp(BaseModel):
    """One app result from a store search."""
    store: Store
    app_id: str
    name: str
    developer: str
    rating: float | None = None
    review_count: int | None = None
    last_updated: str | None = None          # ISO date string
    description: str | None = None
    icon_url: str | None = None
    keyword_in_title: bool = False
    keyword_in_description: bool = False
    keyword_count: int = 0                   # Count of keyword in description


class StoreSearchResult(BaseModel):
    """Raw results from one store for one keyword."""
    store: Store
    keyword: str
    official_app_found: bool = False
    total_results: int = 0                   # Raw count of apps ranking
    competitors: list[CompetitorApp] = []
    error: str | None = None                 # populated if the store call failed


class AIAnalysis(BaseModel):
    """What the LLM returns after reading competitor descriptions."""
    keyword_targeted_indirectly: bool = False
    optimization_level: str = "None"         # None | Low | Medium | High
    insight: str = ""
    recommended_title: str = ""
    recommended_action: str = ""


class ScoringBreakdown(BaseModel):
    """Point-by-point scoring — matches the SOP scorecard exactly."""
    no_official_app: int = 0          # max 25
    keyword_not_in_title: int = 0     # max 20
    keyword_not_in_desc: int = 0      # max 20
    low_review_count: int = 0         # max 20
    low_rating_or_abandoned: int = 0  # max 15
    total: int = 0                    # max 100


# ─────────────────────────────────────────────
# 3. Response Models
# ─────────────────────────────────────────────

class AnalysisReport(BaseModel):
    """Full report for a single keyword — this is what the API returns."""
    keyword: str
    verdict: Verdict
    score: int
    scoring_breakdown: ScoringBreakdown
    
    # Market Intelligence (Step 2)
    search_popularity: int | None = None     # 5-100 score
    keyword_difficulty: int | None = None    # 0-100 score
    market_suggestions: list[str] = []       # Autocomplete data
    downloads_estimate: dict | None = None   # Daily downloads estimate dict

    # Store data
    app_store_results: list[CompetitorApp] = []
    play_store_results: list[CompetitorApp] = []
    official_app_found: bool = False

    # AI layer
    ai_analysis: AIAnalysis | None = None

    # Human-readable output
    recommended_title: str = ""
    insight: str = ""

    # Meta
    cached: bool = False
    error: str | None = None          # if something failed but we still scored
    kd_data_source: str = "fallback"  # "asoworld" = real data, "fallback" = heuristic estimate



class BatchAnalysisReport(BaseModel):
    """Response for the /analyze/batch endpoint."""
    total: int
    completed: int
    failed: int
    results: list[AnalysisReport]


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    environment: str


class CacheStatsResponse(BaseModel):
    cached_keywords: list[str]
    total_cached: int


class CacheClearResponse(BaseModel):
    cleared: int
    message: str
from datetime import datetime, timezone
import re
from app.models.schemas import (
    AnalysisReport,
    AIAnalysis,
    CompetitorApp,
    ScoringBreakdown,
    StoreSearchResult,
    Verdict,
    Store
)
from app.services.respect_math import RespectMathEstimator


# ── Constants (SOP thresholds) ───────────────────────────────
POINTS_NO_OFFICIAL_APP      = 25
POINTS_KEYWORD_NOT_IN_TITLE = 20
POINTS_KEYWORD_NOT_IN_DESC  = 20
POINTS_LOW_REVIEW_COUNT     = 20
POINTS_LOW_QUALITY          = 15

REVIEW_THRESHOLD      = 500    # below = low competition
RATING_THRESHOLD      = 3.5    # below = poor competitor
ABANDONED_DAYS        = 180    # 6 months without update = abandoned

VERDICT_THRESHOLDS = {
    Verdict.INSTANT_WIN:  90,
    Verdict.STRONG:       70,
    Verdict.MODERATE:     50,
    Verdict.HARD:         30,
    Verdict.SKIP:          0,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_abandoned(last_updated: str | None) -> bool:
    """Returns True if the app hasn't been updated in 6+ months (Step 5)."""
    if not last_updated:
        return False
    try:
        # Step 5: Last update 6+ months ago (180 days)
        updated = datetime.fromisoformat(last_updated.replace("Z", "+00:00"))
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        age_days = (datetime.now(timezone.utc) - updated).days
        return age_days >= ABANDONED_DAYS
    except (ValueError, TypeError):
        # Fallback to year check if ISO fails
        abandoned_years = ["2020", "2021", "2022", "2023"]
        return any(year in last_updated for year in abandoned_years)

def _get_verdict(score: int) -> Verdict:
    for verdict, threshold in VERDICT_THRESHOLDS.items():
        if score >= threshold:
            return verdict
    return Verdict.SKIP


# ── Main scoring function ─────────────────────────────────────────────────────

def calculate_score(
    keyword: str,
    app_store_result: StoreSearchResult,
    play_store_result: StoreSearchResult,
    ai_analysis: AIAnalysis | None,
) -> AnalysisReport:
    """
    Runs the full SOP scorecard against collected data.
    """
    all_competitors = app_store_result.competitors + play_store_result.competitors
    official_found = app_store_result.official_app_found or play_store_result.official_app_found
    breakdown = ScoringBreakdown()
    
    # Track "Perfect Vacuum" Signal (SOP Step 1)
    total_found = app_store_result.total_results + play_store_result.total_results
    is_perfect_vacuum = (total_found == 0)
    
    # Calculate RespectASO mathematical signals
    math_popularity = RespectMathEstimator.estimate_popularity(all_competitors, keyword)
    math_difficulty = RespectMathEstimator.calculate_difficulty(all_competitors, keyword)
    math_downloads = RespectMathEstimator.estimate_downloads(math_popularity)

    # 1. No official app (+25)
    if not official_found:
        breakdown.no_official_app = POINTS_NO_OFFICIAL_APP
    else:
        return AnalysisReport(
            keyword=keyword,
            verdict=Verdict.DISQUALIFIED,
            score=0,
            scoring_breakdown=breakdown,
            app_store_results=app_store_result.competitors,
            play_store_results=play_store_result.competitors,
            official_app_found=True,
            ai_analysis=ai_analysis,
            search_popularity=math_popularity,
            keyword_difficulty=math_difficulty,
            downloads_estimate=math_downloads,
            kd_data_source="respect_math",
            recommended_title=ai_analysis.recommended_title if ai_analysis else f"{keyword.capitalize()} App",
            insight="🔴 Official brand app exists. Gap is closed.",
        )

    if is_perfect_vacuum:
        # SOP Step 1: 0 results = perfect vacuum
        breakdown.no_official_app = 25
        breakdown.keyword_not_in_title = 20
        breakdown.keyword_not_in_desc = 20
        breakdown.low_review_count = 20
        breakdown.low_rating_or_abandoned = 15
        breakdown.total = 100
        insight = "✅ PERFECT VACUUM: Zero results for brand keyword. No one is targeting this yet."
    elif not all_competitors:
        # Results exist but we couldn't parse competitors
        breakdown.total = 25
        insight = "No direct competitors parsed, but results exist in the store."
    else:
        # Find the main competitor to beat (Step 3, 4, 5)
        main_comp = all_competitors[0]
        for comp in all_competitors:
            if (comp.review_count or 0) > (main_comp.review_count or 0):
                main_comp = comp

        # 2. Keyword NOT in top competitor title (+20)
        if not main_comp.keyword_in_title:
            breakdown.keyword_not_in_title = POINTS_KEYWORD_NOT_IN_TITLE

        # 3. Keyword NOT in top competitor description (+20)
        if main_comp.keyword_count == 0:
            breakdown.keyword_not_in_desc = POINTS_KEYWORD_NOT_IN_DESC

        # 4. Top competitor reviews (+20)
        rev_count = main_comp.review_count or 0
        if rev_count < REVIEW_THRESHOLD:
            breakdown.low_review_count = POINTS_LOW_REVIEW_COUNT

        # 5. Low quality or abandoned (+15)
        is_low_quality = (main_comp.rating or 5.0) < RATING_THRESHOLD
        is_abandoned = _is_abandoned(main_comp.last_updated)
        if is_low_quality or is_abandoned:
            breakdown.low_rating_or_abandoned = POINTS_LOW_QUALITY

        breakdown.total = (
            breakdown.no_official_app +
            breakdown.keyword_not_in_title +
            breakdown.keyword_not_in_desc +
            breakdown.low_review_count +
            breakdown.low_rating_or_abandoned
        )

        # STEP 4 DECISION MATRIX: "Green Zone" Check
        if not main_comp.keyword_in_title and main_comp.keyword_count == 0 and rev_count < 500:
            insight = "🟢 TRIPLE HIT: Undefended Title + Undefended Description + Low Reviews. Build #1 in days."
        else:
            insight = ai_analysis.insight if ai_analysis else "Competition analyzed based on SOP signals."

    verdict = _get_verdict(breakdown.total)

    return AnalysisReport(
        keyword=keyword,
        verdict=verdict,
        score=breakdown.total,
        scoring_breakdown=breakdown,
        app_store_results=app_store_result.competitors,
        play_store_results=play_store_result.competitors,
        official_app_found=official_found,
        ai_analysis=ai_analysis,
        search_popularity=math_popularity,
        keyword_difficulty=math_difficulty,
        downloads_estimate=math_downloads,
        kd_data_source="respect_math",
        recommended_title=ai_analysis.recommended_title if ai_analysis else "",
        insight=insight,
        error=app_store_result.error or play_store_result.error
    )


def format_as_markdown(report: AnalysisReport) -> str:
    """renders the report as a clean markdown string."""
    emoji_map = {
        Verdict.INSTANT_WIN: "🚀",
        Verdict.STRONG: "✅",
        Verdict.MODERATE: "⚖️",
        Verdict.HARD: "⚠️",
        Verdict.SKIP: "❌",
        Verdict.DISQUALIFIED: "🚫"
    }
    emoji = emoji_map.get(report.verdict, "❓")
    
    md = f"# ASO Report: {report.keyword}\n"
    md += f"**Verdict:** {emoji} {report.verdict}  |  **Score:** {report.score}/100\n\n"
    
    if report.search_popularity is not None:
        md += f"**Search Popularity (est):** {report.search_popularity}/100\n"
        md += f"**Keyword Difficulty (est):** {report.keyword_difficulty}/100\n\n"

    if report.downloads_estimate:
        md += "## Estimated Daily Downloads (per position)\n"
        md += f"**Total Daily Searches (est):** {report.downloads_estimate.get('daily_searches')}\n\n"
        md += "| Position | TTR (%) | Downloads |\n"
        md += "| :--- | :--- | :--- |\n"
        for pos in report.downloads_estimate.get("positions", [])[:10]:
            md += f"| #{pos['pos']} | {pos['ttr']}% | {pos['downloads_low']} - {pos['downloads_high']} |\n"
        md += "\n"
    
    md += "## Scoring Breakdown\n"
    md += "| Signal | Points |\n"
    md += "| :--- | :--- |\n"
    md += f"| No Official App | {report.scoring_breakdown.no_official_app} |\n"
    md += f"| Keyword Not In Title | {report.scoring_breakdown.keyword_not_in_title} |\n"
    md += f"| Keyword Not In Description | {report.scoring_breakdown.keyword_not_in_desc} |\n"
    md += f"| Low Review Count | {report.scoring_breakdown.low_review_count} |\n"
    md += f"| Low Rating or Abandoned | {report.scoring_breakdown.low_rating_or_abandoned} |\n\n"
    
    md += "## Competitors Found\n"
    md += "| App Name | Store | Reviews | Rating | Keyword in Title | Density |\n"
    md += "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
    
    all_comps = report.app_store_results + report.play_store_results
    for c in all_comps:
        store_label = "App Store" if c.store == Store.APP_STORE else "Play Store"
        revs = c.review_count if c.review_count is not None else "N/A"
        rat = f"{c.rating:.1f}" if c.rating is not None else "N/A"
        in_title = "Yes" if c.keyword_in_title else "No"
        md += f"| {c.name} | {store_label} | {revs} | {rat} | {in_title} | {c.keyword_count} |\n"
    md += "\n"
    
    md += "## AI Analysis\n"
    if report.ai_analysis:
        md += f"{report.ai_analysis.insight}\n\n"
        md += f"**Recommended Title:** {report.ai_analysis.recommended_title}\n"
        md += f"**Action:** {report.ai_analysis.recommended_action}\n"
    else:
        md += f"{report.insight}\n\n"
        md += f"**Recommended Title:** {report.recommended_title}\n"
        md += f"**Action:** Run AI analysis for recommendations.\n"
        
    return md
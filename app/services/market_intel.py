import httpx
from typing import Dict, List, Optional
from app.core.config import settings


async def fetch_suggestions(keyword: str) -> Dict:
    """
    Fetches autocomplete suggestions from Google Suggest (free, unauthenticated).
    Also detects 'utility intent' signals from the suggestions.
    """
    results = {
        "market_suggestions": [],
        "utility_intent_found": False
    }
    try:
        async with httpx.AsyncClient() as client:
            url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={keyword}"
            response = await client.get(url, timeout=5.0)
            if response.status_code == 200:
                data = response.json()
                suggestions = data[1] if len(data) > 1 else []
                results["market_suggestions"] = suggestions[:5]
                utility_words = ["generator", "editor", "tracker", "converter", "alerts", "maker", "tool"]
                results["utility_intent_found"] = any(
                    u in s.lower() for u in utility_words for s in suggestions
                )
    except Exception:
        pass
    return results


async def fetch_asoworld_intel(
    keyword: str,
    top_app_id: str,
    platform: int,  # 1 = iOS App Store, 2 = Google Play
) -> Dict:
    """
    Fetches real search popularity and keyword score from ASOWorld's
    /openApi/Keyword/listKeywords endpoint.

    This endpoint accepts an appId + a word filter, returning only keywords
    that match our target — giving us precise hot/pop/score data with no guessing.

    Response fields:
      hot   → raw search volume indicator (0–100)
      pop   → search popularity score (0–100)
      score → composite opportunity score (0–100, higher = better keyword for ranking)
      num   → number of apps competing for this keyword
    """
    if not settings.asoworld_api_key:
        return {}

    try:
        async with httpx.AsyncClient() as client:
            url = "https://asoworld.com/openApi/Keyword/listKeywords"
            headers = {
                "Authorization": f"Bearer {settings.asoworld_api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "appId": top_app_id,
                "region": "US",
                "platform": platform,
                "word": keyword.strip(),  # Direct keyword filter — no post-processing needed
                "page": 0,
                "pageSize": 10,
            }
            resp = await client.post(url, json=payload, headers=headers, timeout=10.0)

            if resp.status_code == 200:
                data = resp.json()
                keyword_list = data.get("P", {}).get("list", [])

                if not keyword_list:
                    return {}

                # Take the best match — first result with our keyword
                matched = None
                keyword_lower = keyword.lower().strip()
                for item in keyword_list:
                    if item.get("keyword", "").lower() == keyword_lower:
                        matched = item
                        break

                # Fallback: partial match (e.g. "namelix" inside "namelix app")
                if not matched and keyword_list:
                    for item in keyword_list:
                        if keyword_lower in item.get("keyword", "").lower():
                            matched = item
                            break

                # Last resort: just use the first result if filtered list is small
                if not matched and len(keyword_list) <= 3:
                    matched = keyword_list[0]

                if matched:
                    # Invert score: ASOWorld score = opportunity rating (higher = better gap)
                    # We want KD to be low when it's easy to rank, so we invert.
                    opportunity_score = matched.get("score", 50)
                    kd = max(0, 100 - opportunity_score)

                    return {
                        "search_popularity": matched.get("pop", matched.get("hot", 0)),
                        "keyword_difficulty": kd,
                        "competitor_count": matched.get("num", 0),
                        "raw_asoworld": matched,
                    }

    except Exception:
        pass

    return {}



async def fetch_market_intel(
    keyword: str,
    top_app_id: Optional[str] = None,
    platform: int = 2,  # default to Play Store (Android) since package names are easier to use
) -> Dict:
    """
    Main entry point for market intelligence.

    Priority order:
    1. ASOWorld real data (if API key + top_app_id available)
    2. Heuristic fallbacks based on Google Suggest signals
    """
    # Always fetch suggestions (free, fast)
    suggestions_data = await fetch_suggestions(keyword)

    results = {
        "search_popularity": 0,
        "keyword_difficulty": 0,
        "market_suggestions": suggestions_data["market_suggestions"],
        "utility_intent_found": suggestions_data["utility_intent_found"],
        "data_source": "fallback",  # will be updated if real data is obtained
    }

    # Attempt real ASOWorld data if we have a competitor app_id
    if top_app_id and settings.asoworld_api_key:
        aso_data = await fetch_asoworld_intel(keyword, top_app_id, platform)
        if aso_data:
            results["search_popularity"] = aso_data.get("search_popularity", 0)
            results["keyword_difficulty"] = aso_data.get("keyword_difficulty", 0)
            results["data_source"] = "asoworld"

    # Fallback: derive from Google Suggest heuristics if real data unavailable
    if results["search_popularity"] == 0:
        results["search_popularity"] = 45 if results["utility_intent_found"] else 25

    if results["keyword_difficulty"] == 0:
        # Heuristic: if the keyword has many autocomplete suggestions, it's more competitive
        suggestion_count = len(results["market_suggestions"])
        results["keyword_difficulty"] = min(30 + (suggestion_count * 5), 60)

    return results

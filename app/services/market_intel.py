import httpx
from typing import Dict, List, Optional
import re
from app.core.config import settings

async def fetch_market_intel(keyword: str) -> Dict:
    """
    Fetches Search Volume (Popularity), Difficulty (KD), and Autocomplete 
    Suggestions for a keyword.
    
    Integrated with ASOWorld and Google Suggest.
    """
    results = {
        "search_popularity": 0,
        "keyword_difficulty": 0,
        "market_suggestions": []
    }

    # 1. Fetch Autocomplete Suggestions (Free)
    try:
        async with httpx.AsyncClient() as client:
            # Google Suggest API (unauthenticated)
            url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={keyword}"
            response = await client.get(url, timeout=5.0)
            if response.status_code == 200:
                data = response.json()
                suggestions = data[1] if len(data) > 1 else []
                results["market_suggestions"] = suggestions[:5]
                
                # Check for "Utility Intent" (Step 6)
                utility_words = ["generator", "editor", "tracker", "converter", "alerts", "maker", "tool"]
                found_utility = any(u in s.lower() for u in utility_words for s in suggestions)
                results["utility_intent_found"] = found_utility
    except Exception:
        pass

    # 2. Fetch from Official ASO Platforms (ASOWorld)
    if settings.asoworld_api_key:
        try:
            async with httpx.AsyncClient() as client:
                # ASOWorld Volume API
                aso_url = f"https://api.asoworld.com/keyword/v1/volume?keyword={keyword}&token={settings.asoworld_api_key}"
                aso_resp = await client.get(aso_url, timeout=8.0)
                
                if aso_resp.status_code == 200:
                    aso_data = aso_resp.json()
                    # Response format: {"code": 200, "data": {"volume": 45, ...}}
                    data = aso_data.get("data", {})
                    if isinstance(data, dict):
                        results["search_popularity"] = data.get("volume", data.get("hot", 0))
                        # Some endpoints might provide difficulty/score
                        results["keyword_difficulty"] = data.get("difficulty", data.get("score", 0))

        except Exception:
            pass

    # 3. Last Resort Fallbacks & Heuristics
    # POPULARITY: If 0, use utility intent boost
    if results["search_popularity"] == 0:
        results["search_popularity"] = 45 if results.get("utility_intent_found") else 25
    
    # DIFFICULTY: If 0, we can't accurately get it from free APIs, so we use a safe default
    # but we will likely refine this in scoring based on actual store results.
    if results["keyword_difficulty"] == 0:
        results["keyword_difficulty"] = 30 # Default "Medium-Low" competition

    return results

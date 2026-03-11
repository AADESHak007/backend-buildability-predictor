import asyncio
from datetime import datetime, timezone
from google_play_scraper import search
from app.models.schemas import CompetitorApp, Store, StoreSearchResult


async def search_play_store(keyword: str, max_results: int = 5) -> StoreSearchResult:
    """
    Search Google Play using google-play-scraper.
    Library: https://github.com/JoMingyu/google-play-scraper
    """
    try:
        loop = asyncio.get_event_loop()
        # The library's search() function is synchronous, wrap it in run_in_executor
        results = await loop.run_in_executor(
            None, 
            lambda: search(keyword, lang="en", country="us", n_hits=max_results)
        )
        
        competitors = []
        official_app_found = False
        keyword_lower = keyword.lower()
        
        for item in results:
            name = item.get("title", "Unknown")
            seller = item.get("developer", "Unknown")
            description = item.get("description") or item.get("descriptionSnippet", "")
            
            # appId can be None in some search results (e.g. ads or malformed entries)
            # We skip results without an appId as they aren't valid apps we can analyze
            app_id = item.get("appId")
            if not app_id:
                continue

            # Official app detection:
            # - title.lower() == keyword.lower() exactly
            # - developer contains the keyword and the title starts with the keyword
            is_exact_match = name.lower() == keyword_lower
            is_brand_seller = keyword_lower in seller.lower() and name.lower().startswith(keyword_lower)
            
            if is_exact_match or is_brand_seller:
                official_app_found = True
            
            # Date handling (Google Play search results often don't have 'updated')
            updated_raw = item.get("updated")
            last_updated = None
            if updated_raw:
                try:
                    if isinstance(updated_raw, (int, float)):
                        last_updated = datetime.fromtimestamp(updated_raw, tz=timezone.utc).isoformat()
                    else:
                        last_updated = str(updated_raw)
                except Exception:
                    last_updated = str(updated_raw)
                
            # Keyword density counting
            description_lower = description.lower()
            keyword_count = description_lower.count(keyword_lower)

            competitor = CompetitorApp(
                store=Store.PLAY_STORE,
                app_id=str(app_id),
                name=name,
                developer=seller,
                rating=float(item.get("score")) if item.get("score") is not None else None,
                review_count=item.get("ratings") or item.get("reviews") or 0,
                last_updated=last_updated,
                description=description,
                icon_url=item.get("icon"),
                keyword_in_title=keyword_lower in name.lower(),
                keyword_in_description=keyword_lower in description_lower if description else False,
                keyword_count=keyword_count
            )
            competitors.append(competitor)
            
        return StoreSearchResult(
            store=Store.PLAY_STORE,
            keyword=keyword,
            official_app_found=official_app_found,
            total_results=len(results), # Google Play scraper doesn't provide total count, using result count
            competitors=competitors,
        )
        
    except Exception as e:
        return StoreSearchResult(
            store=Store.PLAY_STORE,
            keyword=keyword,
            official_app_found=False,
            total_results=0, # In case of error, total_results is 0
            competitors=[],
            error=str(e)
        )
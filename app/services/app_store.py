import httpx
from app.models.schemas import CompetitorApp, Store, StoreSearchResult


async def search_app_store(keyword: str, max_results: int = 5) -> StoreSearchResult:
    """
    Search the iTunes Search API for a keyword.
    Endpoint: https://itunes.apple.com/search?term={keyword}&entity=software&limit={n}
    """
    url = f"https://itunes.apple.com/search?term={keyword}+app&entity=software&limit={max_results}&country=us"
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            response.raise_for_status()
            data = response.json()
            
        results = data.get("results", [])
        total_found = data.get("resultCount", 0)
        official_app_found = False
        competitors = []
        
        keyword_lower = keyword.lower()
        
        for item in results:
            # Stop at max_results
            if len(competitors) >= max_results:
                break
            name = item.get("trackName", "")
            seller = item.get("sellerName", "")
            description = item.get("description", "")
            
            # Official app detection:
            # - trackName.lower() == keyword.lower() exactly
            # - sellerName contains the keyword and the trackName starts with the keyword
            is_exact_match = name.lower() == keyword_lower
            is_brand_seller = keyword_lower in seller.lower() and name.lower().startswith(keyword_lower)
            
            if is_exact_match or is_brand_seller:
                official_app_found = True
                
            # 1. Search signals and mapping
            title_lower = name.lower()
            desc_lower = description.lower()
            
            # Count occurrences (Density)
            keyword_count = desc_lower.count(keyword_lower)

            competitor = CompetitorApp(
                store=Store.APP_STORE,
                app_id=str(item.get("trackId", "")),
                name=name,
                developer=seller,
                rating=item.get("averageUserRating"),
                review_count=item.get("userRatingCount"),
                last_updated=item.get("currentVersionReleaseDate"),
                description=description,
                icon_url=item.get("artworkUrl100"),
                keyword_in_title=keyword_lower in title_lower,
                keyword_in_description=keyword_lower in desc_lower,
                keyword_count=keyword_count
            )
            competitors.append(competitor)
            
        return StoreSearchResult(
            store=Store.APP_STORE,
            keyword=keyword,
            official_app_found=official_app_found,
            total_results=total_found,
            competitors=competitors,
        )
        
    except Exception as e:
        return StoreSearchResult(
            store=Store.APP_STORE,
            keyword=keyword,
            official_app_found=False,
            competitors=[],
            error=str(e)
        )
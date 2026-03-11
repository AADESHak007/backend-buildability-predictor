import sys
from google_play_scraper import search

keyword = "namelix"
try:
    results = search(keyword, lang="en", country="us", n_hits=5)
    print(f"Results found: {len(results)}")
    if results:
        print(f"Keys in result: {results[0].keys()}")
    for i, res in enumerate(results):
        print(f"Result {i+1}: {res.get('title')} (appId: {res.get('appId')})")
except Exception as e:
    print(f"Error: {e}")

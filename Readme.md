# ASO Keyword Analyzer

Automates the App Gap ASO Winnability SOP.  
Type a brand name → get a scored report telling you whether it's worth building the app.

---

## Setup

```bash
# 1. Clone / copy this folder, then:
cd aso-analyzer

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# 5. Run the server
uvicorn app.main:app --reload
```

Open **http://localhost:8000/docs** — you'll see the full interactive API.

---

## Endpoints

| Method | Endpoint | What it does |
|--------|----------|-------------|
| `POST` | `/analyze` | Analyze one keyword |
| `POST` | `/analyze/batch` | Analyze up to 25 keywords at once |
| `GET` | `/health` | Check server is running |
| `GET` | `/cache/stats` | See all cached keywords |
| `DELETE` | `/cache` | Clear entire cache |
| `DELETE` | `/cache/{keyword}` | Clear one cached keyword |

---

## Example Request

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"keyword": "namelix"}'
```

### Example Response
```json
{
  "keyword": "namelix",
  "verdict": "Instant Win",
  "score": 95,
  "scoring_breakdown": {
    "no_official_app": 25,
    "keyword_not_in_title": 20,
    "keyword_not_in_desc": 20,
    "low_review_count": 20,
    "low_rating_or_abandoned": 10,
    "total": 95
  },
  "official_app_found": false,
  "recommended_title": "Name Generator for Namelix Users",
  "insight": "Zero competitors target this keyword...",
  "cached": false
}
```

---

## Project Structure

```
aso-analyzer/
│
├── app/
│   ├── main.py                  ← FastAPI app, routers registered here
│   │
│   ├── core/
│   │   ├── config.py            ← Settings loaded from .env
│   │   └── cache.py             ← In-memory TTL cache
│   │
│   ├── models/
│   │   └── schemas.py           ← All Pydantic models (request + response)
│   │
│   ├── routers/
│   │   ├── analyze.py           ← POST /analyze and /analyze/batch
│   │   └── utils.py             ← GET /health, cache endpoints
│   │
│   └── services/
│       ├── app_store.py         ← iTunes Search API  [Part 2]
│       ├── play_store.py        ← google-play-scraper [Part 2]
│       ├── ai_analysis.py       ← Claude API          [Part 3]
│       └── scoring.py           ← SOP scorecard logic [✅ Done]
│
├── requirements.txt
├── .env.example
└── README.md
```

---

## Build Parts

| Part | What gets built | Status |
|------|----------------|--------|
| **Part 1** | FastAPI framework, models, routing, scoring engine | ✅ Done |
| **Part 2** | iTunes Search API + google-play-scraper integration | 🔜 Next |
| **Part 3** | Claude API — competitor description analysis | 🔜 |
| **Part 4** | Final report formatting + batch polish | 🔜 |
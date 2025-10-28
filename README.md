# mealapi

FastAPI server that scrapes UCSB dining hall menus from NetNutrition and serves them via a read-only API.

## Features

- Scrapes all UCSB dining hall menus (Portola, De La Guerra, Carrillo, Ortega)
- Fetches full nutrition data for each menu item
- PostgreSQL database for production-ready storage
- Auto-generated API docs (Swagger/ReDoc)
- CORS enabled for mobile apps
- Ready for deployment on Render with daily cron scraping

## Local Development

### Prerequisites

- Python 3.11+
- PostgreSQL 16
- Git

### Setup

1. **Install PostgreSQL** (if not already installed):
```bash
brew install postgresql@16
brew services start postgresql@16
```

2. **Clone and enter the repository**:
```bash
cd mealapi
```

3. **Create virtual environment and install dependencies**:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

4. **Create database and run migrations**:
```bash
# Add Postgres binaries to PATH
export PATH="/opt/homebrew/Cellar/postgresql@16/16.10/bin:$PATH"

# Create database
createdb mealapi

# Run schema
psql mealapi < migrations/init_schema.sql
```

5. **Set environment variable**:
```bash
export DATABASE_URL="postgresql://$(whoami)@localhost/mealapi"
```

6. **Run the API server**:
```bash
uvicorn app.main:app --reload --port 8000
```

7. **Test the scraper** (in another terminal):
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://$(whoami)@localhost/mealapi"
cd scraper
python scrape_daily.py --date 2025-10-27
```

## API Endpoints

### Base URL (local)
```
http://localhost:8000
```

### Endpoints

- `GET /` - Status check
- `GET /health` - Health check
- `GET /api/v1/menus` - Get all menus (supports filters)
  - Query params: `date` (YYYY-MM-DD), `dining_hall`, `meal_type`
- `GET /api/v1/menus/{menu_id}/items` - Get all items for a menu
- `GET /docs` - Swagger UI
- `GET /redoc` - ReDoc UI

### Example Requests

```bash
# Get all menus for today
curl "http://localhost:8000/api/v1/menus?date=2025-10-27"

# Get Portola menus for today
curl "http://localhost:8000/api/v1/menus?date=2025-10-27&dining_hall=Portola"

# Get items for menu ID 1
curl "http://localhost:8000/api/v1/menus/1/items"

# Interactive docs
open http://localhost:8000/docs
```

## Deployment (Render)

1. Push code to GitHub
2. Connect repository to Render Blueprint
3. Render will automatically create:
   - Web service (FastAPI app)
   - Cron job (daily scraper at 2 AM)
   - PostgreSQL database (free tier)
4. Run the schema migration in Render database:
   - Go to your database in Render dashboard
   - Connect via shell
   - Run: `psql $DATABASE_URL < migrations/init_schema.sql`

The `render.yaml` file contains all deployment configuration.

## Project Structure

```
mealapi/
├── app/
│   ├── main.py           # FastAPI application
│   ├── models.py         # Pydantic models
│   ├── database.py       # DB connection
│   └── routers/
│       └── menus.py      # API endpoints
├── scraper/
│   ├── menus_db.py       # Database operations
│   ├── scrape_daily.py   # Daily scraper script
│   └── scrape_nutrition.py  # NetNutrition scraper
├── migrations/
│   └── init_schema.sql   # PostgreSQL schema
├── requirements.txt
├── runtime.txt
└── render.yaml          # Render deployment config
```

## Scraper Usage

```bash
# Scrape today's menus
python scraper/scrape_daily.py

# Scrape all available menus (next ~7 days)
python scraper/scrape_daily.py --all

# Scrape specific date
python scraper/scrape_daily.py --date 2025-10-27

# Scrape specific halls
python scraper/scrape_daily.py --halls Portola "De La Guerra"

# Force re-scrape (deletes existing data)
python scraper/scrape_daily.py --force
```

## Tech Stack

- **FastAPI** - Modern Python web framework
- **PostgreSQL** - Production database
- **psycopg3** - PostgreSQL adapter
- **BeautifulSoup4** - HTML parsing for scraping
- **Pydantic** - Data validation
- **Uvicorn** - ASGI server

## Notes

- The scraper fetches data from UCSB's NetNutrition system
- Nutrition data is stored per serving size
- Static categories (Salad Bar, etc.) are scraped separately
- The API is read-only (no authentication required)

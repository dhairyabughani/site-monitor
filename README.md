# Site Monitor: Website Uptime Dashboard

A full-stack monitoring tool that checks websites on a schedule, stores every result in a database and
shows uptime and response-time charts on a live dashboard. I built it from my experience supporting
a college website, where finding out quickly that a page is down matters.

## Features
- REST API (Flask) to add, list and delete monitored sites
- Background thread checks all sites in parallel at a fixed interval
- SQLite storage with foreign keys, indexes and cascading deletes
- 24-hour uptime percentage and average response time per site
- Dashboard with status badges and a Chart.js response-time graph
- Input validation, duplicate detection and proper HTTP status codes (201, 400, 404, 409)
- Offline unit tests using a fake checker (no real network calls)

## Tech Stack
Python, Flask, SQLite, Requests, threading, JavaScript (fetch API), Chart.js, pytest

## API
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/sites` | List sites with uptime stats |
| POST | `/api/sites` | Add `{"name": "...", "url": "https://..."}` |
| DELETE | `/api/sites/<id>` | Remove a site and its history |
| GET | `/api/sites/<id>/history?limit=50` | Recent checks |
| POST | `/api/check-now` | Trigger an immediate check of all sites |

## Setup
```bash
git clone https://github.com/dhairyabughani/site-monitor.git
cd site-monitor
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. Optional settings: `CHECK_INTERVAL=30 DB_PATH=my.db python app.py`

## Tests
```bash
pytest
```

## Security Note
The server fetches any URL a user submits. Run it locally or on a trusted network, and add authentication
and private-IP blocking before exposing it to the internet.

## Future Improvements
- Email / Telegram alerts when a site goes down
- SSL certificate expiry check
- User login and per-user site lists

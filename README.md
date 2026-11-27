# 🧭 Raahi — Tourism Recommendation System

**Raahi** (राही, *"the traveller"*) is a full-stack web app that gives personalised travel suggestions across India using **content-based** and **collaborative filtering**.

**Stack:** Python · Flask · scikit-learn · pandas · SQLAlchemy · JavaScript · HTML · CSS · Leaflet

> 🔗 **Live demo:** https://raahi-aw7t.onrender.com  (free tier — first load may take ~50s to wake up)
> 🎟️ Demo login: `demo@raahi.app` / `raahi123`

## ✨ Features

- **Hybrid recommendations ("For You")** that blend:
  - **Content-based filtering**: TF-IDF vectors over each destination's category, tags, state and description. A user's taste profile (stated interests plus ratings weighted by how much they liked each place) is matched with cosine similarity.
  - **Collaborative filtering**: item-item similarity on the mean-centred user × destination rating matrix ("travellers who loved what you loved also loved…").
  - **Adaptive weighting**: new users lean on interests and popularity, and each rating shifts weight towards collaborative signals. Budget and travel-month adjustments, plus a category-diversity re-rank, finish the list.
  - Every pick comes with a human-readable reason ("Because you liked Manali").
- **"You'll also love…"** similar-place suggestions on every destination page.
- **Quick planner** on the homepage: choose interests, budget and month, and get instant results (works for guests too).
- **User authentication**: sign up, log in and log out, with hashed passwords, CSRF protection and safe redirects.
- **Feedback management**: star ratings and reviews (these feed the recommender), a wishlist, a site feedback form, and an admin dashboard for triaging feedback and booking statuses.
- **Dynamic tour-package browsing**: filter by theme, price and duration with live updates, view package detail pages, and send booking requests.
- **Explore**: live search and filters by category, state, month and budget, plus an interactive OpenStreetMap map on each destination.
- **JSON API**: `/api/destinations`, `/api/packages`, `/api/recommend`, `/api/similar/<id>`.
- Bright, responsive UI with custom SVG illustrations for every travel category.

## 📊 Data

- `data/destinations.csv`: 73 destinations across 28 states and UTs (category, tags, best season, cost, rating, coordinates, description).
- `data/packages.csv`: 24 multi-destination tour packages.
- `scraper/scrape_destinations.py`: a collection pipeline (requests + pandas) that scrapes public tourism tables (UNESCO sites, hill stations and national parks in India), cleans them, and outputs candidate destinations to review and merge into the catalogue.
- On first start, the app seeds a demo account and 64 persona-based **synthetic** travellers (flagged `is_seed`) so collaborative filtering has a rating history to learn from. These seed accounts cannot log in.

## 🚀 Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python wsgi.py            # http://localhost:5000
pytest -q                 # run the tests
```

Environment variables (all optional locally):

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Flask session secret (**set in production**) |
| `DATABASE_URL` | Postgres URL; defaults to SQLite in `instance/` |
| `ADMIN_EMAILS` | Comma-separated emails that can open `/admin` |

## ☁️ Deploy (Render, free)

1. Push this repo to GitHub.
2. On [render.com](https://render.com), choose **New → Blueprint** and select the repo. `render.yaml` configures everything.
3. Set `ADMIN_EMAILS` to your own account email, then deploy.

> On Render's free plan the SQLite file resets when the service restarts. Seed data is recreated automatically, but new users and ratings are lost. To keep them, attach a Postgres database and set `DATABASE_URL`.

## 🗂️ Structure

```
raahi/
  __init__.py        app factory, filters, error handlers
  recommender.py     TF-IDF content model + item-item CF + hybrid ranker
  catalog.py         pandas loading/cleaning/filtering of CSV data
  models.py          User, Rating, Wishlist, Feedback, Booking
  routes/            main, auth, api, admin blueprints
  templates/  static/
data/                destinations.csv, packages.csv
scraper/             data-collection pipeline
tests/               pytest suite
```

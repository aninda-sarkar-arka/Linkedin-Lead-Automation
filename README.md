
# LinkedIn Outreach AI Agent — Prime Pursuit Properties


An autonomous LinkedIn outreach system that behaves like an experienced human SDR.

## Setup

### 1. Install Python 3.11+

### 2. Create a virtual environment
```
python -m venv .venv
.venv\Scripts\activate    # Windows
```

### 3. Install dependencies
```
pip install -r requirements.txt
playwright install chromium
```

### 4. Configure credentials
```
copy .env.example .env
```
Open `.env` and fill in your LinkedIn email and password.

---

## Phase 1 — Running

### Run against a profile
```
python main.py https://www.linkedin.com/in/someone/
```

The extracted profile is saved as JSON in `data/profiles/`.

### Run unit tests only (no browser required)
```
pytest tests/phase1/ -m "not integration" -v
```

### Run integration tests (real browser + LinkedIn login required)
```
pytest tests/phase1/ -v
```

---

## Project Structure

See `docs/SYSTEM_ARCHITECTURE.md` for the full directory map.

## Development Rules

See `PROJECT_SPEC.md` — development is phased. Never skip a phase.

## Documentation

All documentation is in `/docs`. Start with `PROJECT_OVERVIEW.md` and `ACTIVITY_LOG.md`.

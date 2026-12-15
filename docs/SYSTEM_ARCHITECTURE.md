# System Architecture

## Directory Structure

```
linkedin-lead/
├── PROJECT_SPEC.md          ← Master requirements document
├── README.md                ← Setup and usage guide
├── main.py                  ← Entry point
├── .env                     ← Credentials (never committed)
├── .env.example             ← Template for credentials
├── requirements.txt         ← Python dependencies
│
├── docs/                    ← All project documentation
│   ├── PROJECT_OVERVIEW.md
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── ROADMAP.md
│   ├── ACTIVITY_LOG.md
│   ├── CHANGELOG.md
│   ├── KNOWN_ISSUES.md
│   ├── DECISIONS.md
│   └── NEXT_STEPS.md
│
├── src/
│   ├── browser/
│   │   ├── __init__.py
│   │   └── session.py       ← Browser launch, LinkedIn login, session management
│   ├── scraper/
│   │   ├── __init__.py
│   │   └── profile_scraper.py  ← Navigate + extract LinkedIn profile data
│   ├── models/
│   │   ├── __init__.py
│   │   └── profile.py       ← Pydantic models for profile data
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py      ← Config loader (env vars, constants)
│   ├── analysis/            ← Phase 2: Profile understanding
│   ├── common_ground/       ← Phase 3: Common ground discovery
│   ├── strategy/            ← Phase 4: Outreach strategy
│   ├── writer/              ← Phase 5: Message generation
│   └── quality/             ← Phase 6: Quality checker
│
├── prompts/                 ← Modular prompt templates (Phase 5+)
├── tests/
│   └── phase1/
│       ├── test_browser.py
│       └── test_scraper.py
├── data/
│   └── profiles/            ← Saved extracted profile JSON files
└── logs/                    ← Runtime logs
```

## Phase 1 Data Flow

```
main.py
  └── BrowserSession.launch()        → opens Playwright browser
  └── BrowserSession.login()         → logs into LinkedIn
  └── ProfileScraper.scrape(url)     → navigates to profile URL
       └── extracts: name, headline, about, experience,
                     education, certifications, recent posts
       └── returns: RawProfile (Pydantic model)
  └── save_profile(profile, path)    → writes JSON to data/profiles/
```

## Key Design Decisions

- **Playwright over Selenium**: Better handling of dynamic content, built-in auto-wait, more reliable selectors for SPA sites like LinkedIn.
- **Pydantic models**: Guarantees structured, validated data between phases.
- **Loguru**: Single-line structured logging with automatic file rotation.
- **dotenv**: Credentials never hardcoded; `.env` excluded from git.
- **Modular phases**: Each phase is an independent module; later phases import from earlier ones but earlier phases have no knowledge of later ones.

# System Architecture

## Directory Structure

```
linkedin-lead/
├── main.py                     ← Entry point — full Phase 0–7 pipeline
├── README.md
├── requirements.txt
├── pytest.ini
├── .env                        ← Credentials (never committed)
├── .env.example                ← Credential template
│
├── src/
│   ├── browser/
│   │   ├── session.py          ← Browser launch, LinkedIn login, session management
│   │   └── message_sender.py  ← Phase 7 — navigate to profile + send connection request
│   ├── scraper/
│   │   ├── profile_scraper.py ← Phase 1 — navigate LinkedIn, extract profile data
│   │   └── customer_scraper.py ← Phase 0 — scrape sender's own profile
│   ├── analysis/
│   │   ├── profile_analyser.py    ← Phase 2 — LLM profile analysis (25 fields)
│   │   ├── common_ground_finder.py ← Phase 3 — LLM common ground discovery + ranking
│   │   ├── strategy_builder.py    ← Phase 4 — LLM outreach strategy decisions
│   │   ├── style_analyser.py      ← Phase 0 — LLM writing style extraction
│   │   └── shabab_profile.py      ← Sender profile loader
│   ├── writer/
│   │   └── message_writer.py  ← Phase 5 — LLM message generation + rewrite loop
│   ├── quality/
│   │   └── quality_checker.py ← Phase 6 — LLM quality review + rewrite loop
│   ├── pipeline/
│   │   └── connection_discovery.py ← Phase 0 — "People You May Know" discovery
│   ├── models/
│   │   ├── profile.py          ← RawProfile (Phase 1 output)
│   │   ├── analysed_profile.py ← AnalysedProfile (Phase 2 output)
│   │   ├── common_ground.py    ← CommonGround (Phase 3 output)
│   │   ├── outreach_strategy.py ← OutreachStrategy (Phase 4 output)
│   │   ├── generated_message.py ← GeneratedMessage (Phase 5 output)
│   │   ├── quality_report.py   ← QualityReport (Phase 6 output)
│   │   ├── send_result.py      ← SendResult (Phase 7 output)
│   │   └── customer_profile.py ← CustomerProfile (Phase 0 output)
│   └── config/
│       └── settings.py         ← All config loaded from .env via pydantic-settings
│
├── prompts/                    ← Plain-text LLM prompt templates (one per phase)
│   ├── analysis_prompt.py
│   ├── common_ground_prompt.py
│   ├── strategy_prompt.py
│   ├── message_prompt.py
│   ├── quality_prompt.py
│   └── writing_style_prompt.py
│
├── tests/
│   ├── phase0/   ← Customer setup tests
│   ├── phase1/   ← Browser + scraper tests
│   ├── phase2/   ← Profile analyser tests
│   ├── phase3/   ← Common ground tests
│   ├── phase4/   ← Strategy builder tests
│   ├── phase5/   ← Message writer tests
│   ├── phase6/   ← Quality checker tests
│   └── phase7/   ← Message sender tests
│
├── data/
│   └── profiles/ ← Per-prospect JSON outputs from each phase (gitignored)
│
└── logs/         ← Runtime logs (gitignored)
```

---

## Full Pipeline Data Flow

```
main.py
  │
  ├── Phase 0 (--customer)
  │     CustomerScraper.scrape()       → scrapes sender's own LinkedIn profile
  │     StyleAnalyser.analyse()        → extracts sender's writing style + tone
  │     → data/customer_profile.json
  │
  ├── Phase 0 (--discover)
  │     ConnectionDiscovery.discover() → scrapes "People You May Know"
  │     → feeds each prospect into Phase 1–7 below
  │
  └── Phase 1–7 (per prospect URL)
        │
        ▼
      BrowserSession.launch() / login()
        │
        ▼
      ProfileScraper.scrape(url)
        └── main page: name, headline, location, about, mutual connections
        └── /details/experience/: title, company, duration
        └── /details/education/: institution, degree, years
        └── /recent-activity/shares/: posts (is_repost tagged)
        └── → RawProfile  →  data/profiles/{id}.json
        │
        ▼
      ProfileAnalyser.analyse(raw_profile)
        └── LLM call → 25-field structured analysis
        └── → AnalysedProfile  →  data/profiles/{id}_analysed.json
        │
        ▼
      CommonGroundFinder.find(analysed_profile, customer_profile)
        └── LLM call → ranked common ground points
        └── → CommonGround  →  data/profiles/{id}_common_ground.json
        │
        ▼
      StrategyBuilder.build(analysed_profile, common_ground)
        └── LLM call → outreach strategy (tone, hook, CTA, what to avoid)
        └── → OutreachStrategy  →  data/profiles/{id}_strategy.json
        │
        ▼
      MessageWriter.write(strategy, analysed_profile, customer_profile)
        └── LLM call → message draft
        └── Rewrite loop if over 300 chars (up to 3 attempts)
        └── → GeneratedMessage  →  data/profiles/{id}_message.json
        │
        ▼
      QualityChecker.check(message, analysed_profile)
        └── LLM judge call → scores on 6 dimensions
        └── On fail: triggers rewrite prompt → re-review (max 3 cycles)
        └── Hard fail if len(message_text) > char_limit (Python-enforced)
        └── → QualityReport  →  data/profiles/{id}_quality.json
        │
        ▼  (only if quality.passed == True)
      MessageSender.send(profile_url, message)
        └── Navigates to profile → Connect → Add a note → fills textarea
        └── Approval gate: interactive (human types Enter/s/n) or auto
        └── State detection: already-connected / pending → skipped
        └── → SendResult  →  data/profiles/{id}_send_result.json
```

---

## LLM Integration

All five LLM agents (Phases 2–6) share the same pattern:

1. **Prompt templates** in `/prompts/` are plain text — no provider-specific syntax
2. **Agent class** accepts `api_key` and `model` as constructor parameters
3. **Model** is configured via `GEMINI_MODEL` in `.env`, read through `settings.py`
4. **Retry logic** handles 503/429 (server busy / rate limit) with exponential back-off
5. **JSON extraction** strips markdown fences and parses the LLM response into the phase's Pydantic model
6. **Fallback** returns a minimal valid model with the error in `analyst_notes` rather than crashing the pipeline

Default provider: **Google Gemini** (`gemini-2.5-flash-lite`, free tier). Swapping providers requires updating the client SDK import and env vars only — prompts, models, and pipeline logic are unchanged.

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| Playwright over Selenium | Built-in auto-wait, better SPA support, stealth plugin available |
| Pydantic v2 models per phase | Validated, typed data contracts between phases; each phase is independently testable |
| Separate QualityChecker agent | Acts as an independent reviewer — same model, different prompt, adversarial framing |
| Rewrite loop (max 3 cycles) | Balances quality improvement against infinite loops and API cost |
| Hard char limit in Python | LLMs can ignore instructions; Python `len()` is the enforcement layer, not the prompt |
| Approval gate before send | Human-in-the-loop by default; `--auto-send` opt-in for automation |
| Phased development | Each phase tested and verified before the next begins — no regressions |
| Credentials in `.env` only | Never hardcoded; `.env` gitignored; `.env.example` documents required keys |

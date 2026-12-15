# LinkedIn Outreach AI Agent

An autonomous, multi-agent LinkedIn outreach system that behaves like a human SDR — not a spam bot.

## Why I Built This

Most LinkedIn outreach tools blast generic messages at scale. The result is noise that gets ignored. I wanted the opposite: a system that actually reads a profile, finds genuine common ground, thinks about the right angle, writes something personal, checks its own work, and only then sends.

The philosophy is relationship-first. Never pitch on the first message. Never sound like a template. Every connection request should feel like it was written by someone who actually looked at the profile.

This project is my answer to that problem — a fully automated outreach pipeline that maintains quality at scale.

---

## How It Works

The system runs a **7-phase multi-agent pipeline**. Each phase is an independent module with its own AI agent and responsibility. No phase is skipped. No message is sent unless it passes every gate.

```
Profile URL
    │
    ▼
┌─────────────────────────────────┐
│  Phase 1 — Browser Scraper      │  Playwright navigates LinkedIn, extracts
│  (Playwright agent)             │  profile, experience, education, posts
└─────────────────┬───────────────┘
                  │  RawProfile JSON
                  ▼
┌─────────────────────────────────┐
│  Phase 2 — Profile Analyser     │  AI reads the raw profile and produces
│  (LLM agent)                    │  25 structured fields about the person
└─────────────────┬───────────────┘
                  │  AnalysedProfile JSON
                  ▼
┌─────────────────────────────────┐
│  Phase 3 — Common Ground Finder │  AI compares sender + prospect profiles,
│  (LLM agent)                    │  ranks genuine points of connection
└─────────────────┬───────────────┘
                  │  CommonGround JSON
                  ▼
┌─────────────────────────────────┐
│  Phase 4 — Strategy Builder     │  AI decides WHAT to mention and HOW —
│  (LLM agent)                    │  tone, hook, CTA, what to avoid
└─────────────────┬───────────────┘
                  │  OutreachStrategy JSON
                  ▼
┌─────────────────────────────────┐
│  Phase 5 — Message Writer       │  AI writes the message following the
│  (LLM agent)                    │  strategy; enforces 300-char hard limit
└─────────────────┬───────────────┘
                  │  GeneratedMessage JSON
                  ▼
┌─────────────────────────────────┐
│  Phase 6 — Quality Checker      │  Separate LLM reviewer scores the message
│  (LLM judge agent)              │  on 6 dimensions; triggers rewrite loop
│                                 │  if it fails (max 3 attempts)
└─────────────────┬───────────────┘
                  │  QualityReport JSON  (must PASS to continue)
                  ▼
┌─────────────────────────────────┐
│  Phase 7 — Message Sender       │  Playwright navigates to profile, opens
│  (Playwright agent)             │  Connect → Add a note, fills message,
│                                 │  awaits human approval, then sends
└─────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Browser automation | Python + Playwright + playwright-stealth |
| AI agents | Any LLM API (see below) |
| Data models | Pydantic v2 |
| Configuration | pydantic-settings + python-dotenv |
| Logging | loguru |
| Testing | pytest + pytest-asyncio |

---

## LLM Configuration

The five AI agents (Phases 2–6) are **LLM-agnostic by design**:

- All prompts live in `/prompts/` as plain text templates — no provider-specific syntax
- Each agent class accepts `api_key` and `model` as constructor parameters
- The active model is set in `.env` via `GEMINI_MODEL` and read at runtime through `settings.py`

The default configuration uses **Google Gemini** (`gemini-2.5-flash-lite`) because it has a generous free tier and no credit card required. To swap providers, update the client SDK import in each agent module and point the env vars at your chosen API — the prompts, Pydantic models, and pipeline logic stay unchanged.

---

## Quality Gates

The Quality Checker (Phase 6) scores every message before it reaches LinkedIn:

| Dimension | Minimum to pass |
|---|---|
| Overall score | ≥ 7 / 10 |
| Spam score | ≥ 6 / 10 |
| No hard sell | Must be `true` |
| Character limit | ≤ 300 chars (Python-enforced) |

If a message fails, the system rewrites it and re-reviews — up to 3 attempts. If it still fails, the pipeline halts. Nothing substandard gets sent.

---

## Outreach Philosophy

- Research first, pitch never (on first contact)
- Find genuine common ground, not surface-level flattery
- Every message personalised to the individual
- Soft intro — "happy to connect", never "book a call"
- Relationship before opportunity

---

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/aninda-sarkar-arka/Linkedin-Lead-Automation.git
cd Linkedin-Lead-Automation
python -m venv .venv
.venv\Scripts\activate    # Windows
source .venv/bin/activate  # macOS/Linux
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure credentials

```bash
cp .env.example .env
```

Edit `.env` with your LinkedIn credentials and Gemini API key:

```
LINKEDIN_EMAIL=your@email.com
LINKEDIN_PASSWORD=yourpassword
GEMINI_API_KEY=your_gemini_key
```

> A free-tier Gemini API key works. Get one at [aistudio.google.com](https://aistudio.google.com).

---

## Usage

### Run the full pipeline against a profile

```bash
python main.py https://www.linkedin.com/in/someone/
```

### Run with auto-send (skips the approval prompt if QC passes)

```bash
python main.py https://www.linkedin.com/in/someone/ --auto-send
```

### Scrape and analyse your own profile (Phase 0 — run once)

```bash
python main.py --customer
```

### Discover and pipeline prospects from "People You May Know"

```bash
python main.py --discover
python main.py --discover --limit 10
```

---

## Project Structure

```
linkedin-lead/
├── main.py                     ← Entry point — full Phase 1→7 pipeline
├── requirements.txt
├── pytest.ini
│
├── src/
│   ├── browser/
│   │   ├── session.py          ← Browser launch, LinkedIn login
│   │   └── message_sender.py  ← Phase 7 — send connection request
│   ├── scraper/
│   │   └── profile_scraper.py ← Phase 1 — extract profile data
│   ├── analysis/
│   │   ├── profile_analyser.py    ← Phase 2 — Gemini profile analysis
│   │   ├── common_ground_finder.py ← Phase 3 — common ground
│   │   ├── strategy_builder.py    ← Phase 4 — outreach strategy
│   │   └── style_analyser.py      ← Phase 0 — sender writing style
│   ├── writer/
│   │   └── message_writer.py  ← Phase 5 — message generation
│   ├── quality/
│   │   └── quality_checker.py ← Phase 6 — AI quality review + rewrite loop
│   ├── models/                ← Pydantic models for each phase output
│   ├── pipeline/
│   │   └── connection_discovery.py
│   └── config/
│       └── settings.py
│
├── prompts/                   ← Modular Gemini prompt templates
├── tests/
│   ├── phase0/ … phase7/     ← ~165 unit tests, all passing
└── docs/
    ├── SYSTEM_ARCHITECTURE.md
    ├── ROADMAP.md
    └── CHANGELOG.md
```

---

## Tests

```bash
# All unit tests (no browser required)
pytest -m "not integration" -v

# Full test suite including integration (requires LinkedIn login)
pytest -v
```

All 7 phases have passing test suites (~165 unit tests total).

---

## Pipeline Outputs

Each phase writes a JSON file to `data/profiles/`:

| File | Contents |
|---|---|
| `{id}.json` | Raw scraped profile |
| `{id}_analysed.json` | 25-field structured analysis |
| `{id}_common_ground.json` | Ranked connection points |
| `{id}_strategy.json` | Outreach strategy decisions |
| `{id}_message.json` | Generated message |
| `{id}_quality.json` | Quality review scores + pass/fail |
| `{id}_send_result.json` | Send outcome (sent / skipped / failed) |

---

## Status

| Phase | Description | Status |
|---|---|---|
| 0 | Customer Account Setup | ✅ Complete |
| 1 | Browser Automation & Scraping | ✅ Complete |
| 2 | Profile Understanding | ✅ Complete |
| 3 | Common Ground Discovery | ✅ Complete |
| 4 | Outreach Strategy | ✅ Complete |
| 5 | Message Generation | ✅ Complete |
| 6 | Quality Checker | ✅ Complete |
| 7 | Browser Action (Send) | ✅ Complete |

---

## License

MIT

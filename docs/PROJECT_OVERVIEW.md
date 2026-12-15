# Project Overview — LinkedIn Outreach AI Agent

## Purpose

An autonomous LinkedIn outreach system that behaves like an experienced human SDR — not a spam bot. The system researches prospects, finds genuine common ground, crafts personalised connection requests, checks its own quality, and sends only what passes.

## Core Philosophy

- Research first, pitch never on first contact
- Find genuine common ground — not surface-level flattery
- Personalise every message to the individual
- Build relationships before opportunities
- Quality over quantity — one great message beats a hundred generic ones

## Target Audience

Corporate professionals, technology leaders, finance professionals, business owners, executives, senior managers, and high-income earners.

## Phase Summary

| Phase | Name                    | Status       |
|-------|-------------------------|--------------|
| 0     | Customer Account Setup  | Complete ✅  |
| 1     | Browser Automation      | Complete ✅  |
| 2     | Profile Understanding   | Complete ✅  |
| 3     | Common Ground Discovery | Complete ✅  |
| 4     | Outreach Strategy       | Complete ✅  |
| 5     | Message Generation      | Complete ✅  |
| 6     | Quality Checker         | Complete ✅  |
| 7     | Browser Action (Send)   | Complete ✅  |

## Technology Stack

- Python 3.12
- Playwright + playwright-stealth (browser automation)
- Google Gemini `gemini-2.5-flash-lite` (AI agents, free tier)
- Pydantic v2 (data models)
- pydantic-settings + python-dotenv (configuration)
- loguru (logging)
- pytest + pytest-asyncio (testing)

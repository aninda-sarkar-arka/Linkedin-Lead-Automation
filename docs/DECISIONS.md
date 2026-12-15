# Architecture & Design Decisions

---

## DECISION-001 — Playwright over Selenium
**Date:** 2026-06-26
**Context:** Choosing a browser automation library for LinkedIn.
**Decision:** Use Playwright (Python).
**Reasons:**
- LinkedIn is a heavy React SPA; Playwright's auto-wait handles dynamic content reliably.
- Built-in network interception useful for future phases.
- Stealth mode via `playwright-stealth` is better maintained.
- Async-native; easier to extend for concurrent scraping later.
**Trade-off:** Slightly larger install (Chromium binary); acceptable for this project.

---

## DECISION-002 — Pydantic for all data models
**Date:** 2026-06-26
**Context:** How to pass structured data between phases.
**Decision:** All inter-phase data uses Pydantic models.
**Reasons:**
- Enforces schema at runtime — catches missing fields early.
- Auto-generates JSON schema for documentation.
- Native `.model_dump()` / `.model_dump_json()` for saving to disk.
**Trade-off:** Adds a dependency; worth it for data integrity across 7 phases.

---

## DECISION-003 — Headful browser by default (configurable)
**Date:** 2026-06-26
**Context:** Whether to run browser headless or visible.
**Decision:** Default to headful (visible browser) during development; headless configurable via `.env`.
**Reasons:**
- LinkedIn aggressively detects headless browsers and triggers CAPTCHAs.
- Visible browser allows human intervention on CAPTCHA/2FA without code changes.
- Can switch to headless after stealth measures are validated.

---

## DECISION-004 — Save profiles as JSON, not a database
**Date:** 2026-06-26
**Context:** Where to persist extracted profile data.
**Decision:** Save each profile as a JSON file in `data/profiles/{linkedin_id}.json`.
**Reasons:**
- No database setup required for Phase 1.
- Files are human-readable and easy to inspect during testing.
- A database layer can be added in a future phase without changing the scraper.

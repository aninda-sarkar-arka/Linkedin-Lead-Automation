# Roadmap

## Phase 1 — Browser Automation ← CURRENT
**Goal:** Reliable browser session, LinkedIn login, profile navigation, data extraction, save to JSON.

Tasks:
- [x] Project scaffolding and documentation setup
- [ ] Browser session management (launch, login, close)
- [ ] Profile scraper (navigate, extract all visible sections)
- [ ] Raw profile Pydantic model
- [ ] Save extracted data as JSON
- [ ] Unit tests for scraper
- [ ] End-to-end integration test
- [ ] Phase 1 verification checklist passed

## Phase 2 — Profile Understanding
**Goal:** Analyze extracted JSON → structured understanding of who the person is.

Fields: name, role, company, career progression, about, experience, education, certifications, mutual background, recent activity, recent posts. Output: enriched structured JSON.

## Phase 3 — Common Ground Discovery
**Goal:** Identify and rank genuine points of connection between Shabab and the target.

Examples: shared employer, shared education, shared profession (CA), career transition patterns, industry overlap.

## Phase 4 — Outreach Strategy
**Goal:** Decide WHAT to mention and HOW before writing a single word.

Decisions: which common ground to lead with, tone, length, message type (connection request vs follow-up), how prominently to mention property.

## Phase 5 — Message Generation
**Goal:** Write personalized messages following Prime Pursuit Properties SOP.

Modular prompt templates per message type and target industry.

## Phase 6 — Quality Checker
**Goal:** AI reviewer scores each message before it is used.

Checks: spam score, personalization, length, grammar, tone, natural flow, common ground mention, soft intro, no hard sell. Pass/Fail with rewrite loop.

## Phase 7 — Browser Action
**Goal:** Paste message into LinkedIn, review, optionally await human approval, then send.

Never sends blindly.

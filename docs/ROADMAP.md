# Roadmap

## Phase 0 — Customer Account Setup ✅
Scrape and analyse the sender's own LinkedIn profile. Extract writing style, tone, and background — used to personalise outgoing messages.

## Phase 1 — Browser Automation ✅
Reliable browser session, LinkedIn login, profile navigation, data extraction, save to JSON.

## Phase 2 — Profile Understanding ✅
Analyse extracted JSON → 25 structured fields describing who the person is: role, company, career progression, education, recent activity, and more.

## Phase 3 — Common Ground Discovery ✅
Identify and rank genuine points of connection between sender and prospect. Examples: shared employer, shared education, shared profession, career transition patterns, industry overlap.

## Phase 4 — Outreach Strategy ✅
Decide WHAT to mention and HOW before writing a single word. Decisions: which common ground to lead with, tone, length, message type (connection request vs follow-up), how softly to introduce the business.

## Phase 5 — Message Generation ✅
Write personalised messages following the outreach strategy. Modular prompt templates. Hard 300-character enforcement for connection requests. Rewrite loop for over-limit messages.

## Phase 6 — Quality Checker ✅
Separate AI reviewer scores each message on 6 dimensions before it is used: spam score, personalisation, tone, natural flow, grammar, no hard sell. Pass/fail with automatic rewrite loop (max 3 attempts).

## Phase 7 — Browser Action (Send) ✅
Navigate to profile, open Connect → Add a note, fill the message, await human approval (or auto-send if QC passed), then send. Never sends blindly.

---

## Future Enhancements

- Follow-up message sequence (first reply, second reply, reconnect)
- Multi-platform support (email outreach)
- CRM integration (log sent messages, track replies)
- Dashboard for campaign analytics
- Prompt templates per industry (tech, finance, healthcare, government)

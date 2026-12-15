# Changelog

---

## v0.1.0 — 2026-06-26

**Project initialized.**

- Directory structure created
- Documentation scaffolded (all /docs files)
- Phase 1 implementation: browser session, LinkedIn login, profile scraper, data models, config, tests
- Requirements file created
- README written

## v0.2.0 — 2026-06-28

**Scraper overhaul — experience, education, and posts now working correctly.**

- Complete rewrite of `src/scraper/profile_scraper.py`
- Experience and education now scraped from dedicated LinkedIn sub-pages (`/details/experience/`, `/details/education/`) instead of the noisy main profile page
- Recent posts parser rewritten using "Feed post number X" markers — eliminates noise, correctly separates original posts from reposts
- Added `is_repost: bool` field to `RecentPost` model
- Fixed degree regex: `MA\b`, `BE\b`, `ME\b` etc. to prevent matching institution names like "Manipal"
- 4 new targeted unit tests using real debug data (Satya Nadella)
- All 26 tests pass: 21 unit + 5 integration

**Verified output (Satya Nadella):** 5 experience entries, 3 education entries, 5 posts (correctly tagged), 0 errors

Status: Phase 1 — GREEN ✅ COMPLETE

## v0.3.0 — 2026-06-28

**Phase 2 implemented — profile analysis via Claude API.**

- New: `src/models/analysed_profile.py` — `AnalysedProfile` Pydantic model (25 fields)
- New: `prompts/analysis_prompt.py` — system + user prompt templates
- New: `src/analysis/profile_analyser.py` — `ProfileAnalyser` class (async, graceful error handling)
- New: `tests/phase2/test_analyser.py` — 13 unit tests + 1 integration test
- Updated: `main.py` — Phase 2 runs automatically after Phase 1, skips gracefully if no API key
- Updated: `requirements.txt` — added `anthropic>=0.112.0`
- Updated: `src/config/settings.py` — added `anthropic_api_key` and `anthropic_model` settings
- Updated: `.env.example` — added `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` placeholders

All 13 Phase 2 unit tests pass. Integration test skips until `ANTHROPIC_API_KEY` is configured.
Phase 1 tests remain fully green (22 unit + 5 integration, no regressions).

Status: Phase 2 — GREEN ✅ COMPLETE (Gemini free tier)

## v0.4.0 — 2026-06-29

**Phase 3 implemented — common ground discovery.**

- New: `src/analysis/shabab_profile.py` — sender's background as structured constant
- New: `src/models/common_ground.py` — `TalkingPoint` + `CommonGroundReport` Pydantic models
- New: `prompts/common_ground_prompt.py` — system + user prompt (strict no-fabrication rules)
- New: `src/analysis/common_ground_finder.py` — `CommonGroundFinder` with retry logic
- New: `tests/phase3/test_common_ground.py` — 14 unit + 1 integration test
- Updated: `main.py` — Phase 3 runs automatically after Phase 2

15/15 tests pass. Output verified on Satya Nadella: honest 3/5 score, 4 specific talking points, useful avoidance list.

Status: Phase 3 — GREEN ✅ COMPLETE

## v0.5.0 — 2026-07-08

**Phase 4 implemented — outreach strategy builder.**

- New: `src/models/outreach_strategy.py` — `OutreachStrategy` Pydantic model (message_type, tone, opening_move, primary_hook, secondary_hook, personalisation_element, mention_property, call_to_action, guardrails, rationale)
- New: `prompts/strategy_prompt.py` — system + user prompt with full outreach principles
- New: `src/analysis/strategy_builder.py` — `StrategyBuilder` class (Gemini, retry logic, fallback)
- New: `tests/phase4/test_strategy_builder.py` — 22 unit tests + 1 integration test
- Updated: `main.py` — Phase 4 runs automatically after Phase 3 in all modes

22/22 Phase 4 unit tests pass. 97/97 total unit tests pass (no regressions). Integration test auto-skips if GEMINI_API_KEY not set or Phase 2+3 outputs missing.

Status: Phase 4 — GREEN ✅ COMPLETE

## v0.6.0 — 2026-11-14

**Phase 5 implemented — message generation.**

- New: `src/models/generated_message.py` — `GeneratedMessage` Pydantic model (message_text, char_count, char_limit, within_limit, confidence_note)
- New: `prompts/message_prompt.py` — system + user + rewrite prompt templates (strict anti-AI-tell rules, no-property guardrails)
- New: `src/writer/message_writer.py` — `MessageWriter` class with 300-char enforcement and automatic rewrite loop (up to 3 total attempts)
- New: `tests/phase5/test_message_writer.py` — 22 unit tests + 1 integration test
- Updated: `main.py` — Phase 5 runs automatically after Phase 4; loads writing style from customer_profile.json if available

22/22 Phase 5 unit tests pass. 119/119 total unit tests pass (no regressions). Integration test verified live on Satya Nadella: 162-char connection request, within limit.

Output: `data/profiles/{id}_message.json`

Status: Phase 5 — GREEN ✅ COMPLETE

## v0.7.0 — 2026-11-21

**Phase 0 implemented — customer account setup and prospect discovery.**

- New: `src/scraper/customer_scraper.py` — `CustomerScraper` scrapes sender's own LinkedIn profile
- New: `src/analysis/style_analyser.py` — `StyleAnalyser` extracts sender's writing style, tone, and vocabulary via LLM
- New: `src/models/customer_profile.py` — `CustomerProfile` Pydantic model
- New: `prompts/writing_style_prompt.py` — writing style extraction prompt
- New: `src/pipeline/connection_discovery.py` — `ConnectionDiscovery` scrapes "People You May Know", pre-filters by job keywords
- Updated: `main.py` — `--customer` flag runs Phase 0 scrape; `--discover [--limit N]` runs discovery + full pipeline

Run once: `python main.py --customer` to build sender profile used by Phases 3–5 for personalisation.

**Phase 6 implemented — quality checker.**

- New: `src/models/quality_report.py` — `QualityReport` Pydantic model (passed, overall_score, spam/personalisation/tone/natural_flow/grammar scores 1–10, boolean checks, issues, suggestions, rewrite_count)
- New: `prompts/quality_prompt.py` — SYSTEM_PROMPT, USER_PROMPT_TEMPLATE, REWRITE_PROMPT_TEMPLATE
- New: `src/quality/quality_checker.py` — `QualityChecker` class: LLM review → on fail triggers rewrite prompt + re-review (up to 3 total cycles)
- New: `tests/phase6/test_quality_checker.py` — 26 unit tests + 1 integration test
- Updated: `main.py` — Phase 6 runs automatically after Phase 5; pipeline halts if quality check fails all attempts

Pass threshold: overall_score ≥ 7 AND no_hard_sell = true AND spam_score ≥ 6. Hard char limit enforced at Python level regardless of LLM output.

27/27 Phase 6 tests pass. 146/146 total unit tests pass (no regressions). Live demo: Satya Nadella message scored 8/10, PASSED, 0 rewrites.

Output: `data/profiles/{id}_quality.json`

Status: Phase 0 — GREEN ✅ COMPLETE  
Status: Phase 6 — GREEN ✅ COMPLETE

## v0.8.0 — 2026-11-21

**Phase 7 implemented — browser send action. Pipeline complete.**

- New: `src/models/send_result.py` — `SendResult` Pydantic model (action: sent/skipped/cancelled/failed, reason, sent_at)
- New: `src/browser/message_sender.py` — `MessageSender` class: navigates to profile, finds Connect button (direct + More-actions dropdown fallback), clicks Add a note, fills textarea, approval gate, clicks Send invitation
- New: `tests/phase7/test_message_sender.py` — 20 unit tests + 1 integration test (live browser required)
- Updated: `main.py` — Phase 7 runs automatically after Phase 6 passes; `--auto-send` flag skips terminal prompt

Approval modes: `interactive` (human types Enter/s/n) | `auto` (sends if quality.passed, skips if failed). State detection: already-connected → skipped; pending invitation → skipped; not found → failed. Never sends blindly.

20/20 Phase 7 unit tests pass. ~165 total unit tests across all phases (no regressions).

Output: `data/profiles/{id}_send_result.json`

Status: Phase 7 — GREEN ✅ COMPLETE  
**All 7 phases complete. Full end-to-end pipeline operational.**

## v1.0.0 — 2026-12-15

**Public release — repository cleaned up and published.**

- Rewrote README with full pipeline diagram, multi-agent architecture, usage docs, and quality gate table
- Added `SYSTEM_ARCHITECTURE.md` covering full data flow, LLM integration pattern, and design decisions
- Removed internal planning docs from git tracking (kept locally)
- Added MIT LICENSE
- Added `.gitattributes` for LF line ending normalisation
- Initialised git repository and pushed to GitHub

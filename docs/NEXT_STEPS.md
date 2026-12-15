# Next Steps

---

## Phase 1 — COMPLETE ✅ (2026-06-28)

All checklist items verified:
- ✅ Browser opens
- ✅ Login works
- ✅ Navigation works
- ✅ Profile loads
- ✅ Information extracted correctly
- ✅ JSON file saved to data/profiles/
- ✅ 23/23 tests pass (18 unit + 5 integration)

---

## Phase 2 — Profile Understanding — BUILT ✅, pending live API key

Implementation is complete and all 13 unit tests pass. Integration test is skipped until API key is available.

**To fully activate Phase 2:**
1. Add `ANTHROPIC_API_KEY=sk-ant-...` to `.env` (sign up at console.anthropic.com)
2. Run: `pytest tests/phase2/ -v` — should be 14/14 including integration
3. Run: `python main.py https://www.linkedin.com/in/satyanadella/` — verify end-to-end
4. Check `data/profiles/satyanadella_analysed.json` — verify quality of analysis
5. Mark Phase 2 GREEN ✅

---

## Phase 3 — Common Ground Discovery — COMPLETE ✅ (2026-06-29)

- 14 unit tests + 1 integration test = 15/15 PASS
- Verified on Satya Nadella: score=3/5, 4 talking points (2 strong, 1 moderate, 1 weak), honest output
- Output: `data/profiles/{id}_common_ground.json`

---

## Phase 4 — Outreach Strategy — COMPLETE ✅ (2026-07-08)

- 22 unit tests pass (19 StrategyBuilder + 3 OutreachStrategy model)
- `OutreachStrategy` model: message_type, tone, opening_move, primary_hook, secondary_hook, personalisation_element, mention_property, call_to_action, things_to_include, things_to_exclude, strategy_rationale, char_limit, metadata
- `StrategyBuilder` class: same Gemini/retry pattern as Phase 3
- Integration test auto-skips if GEMINI_API_KEY not set or Phase 2+3 outputs missing
- Output: `data/profiles/{id}_strategy.json`
- Wired into `main.py` — runs automatically after Phase 3 in all modes

---

## Phase 5 — Message Generation — COMPLETE ✅ (2026-11-14)

- 22 unit tests + 1 integration test = 23/23 PASS
- `GeneratedMessage` model: message_text, char_count, char_limit, within_limit, confidence_note
- `MessageWriter` class: Gemini + API retry + automatic rewrite loop for over-limit messages
- Hard 300-char enforcement via Python len() — not trusted to AI alone
- Verified on Satya Nadella: 162-char connection request generated
- Output: `data/profiles/{id}_message.json`
- Wired into `main.py` — runs automatically after Phase 4 in all modes

---

## Phase 6 — Quality Checker (next)

AI reviewer scores each message before it is used.

Checks: spam score, personalisation, length, grammar, tone, natural flow, common ground mention, soft intro, no hard sell. Pass/Fail with rewrite loop.

Inputs: `GeneratedMessage` + `OutreachStrategy`
Output: `QualityReport` — score (0–100), pass/fail, issues list, suggested_rewrite if fail

Tasks:
1. Design `QualityReport` Pydantic model
2. Write `QualityChecker` using Gemini
3. Prompt scores on each dimension individually, then gives an overall pass/fail
4. Integrate rewrite loop: if fail, trigger MessageWriter with the quality feedback
5. Wire into `main.py`
6. Mark Phase 6 GREEN ✅

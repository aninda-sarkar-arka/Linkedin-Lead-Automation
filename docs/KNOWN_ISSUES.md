# Known Issues

---

## ISSUE-003 — Degree regex matched institution names starting with "MA", "BE", "ME"
Date: 2026-06-28
Phase: 1
Severity: Medium
Status: Resolved

Description:
`_is_degree_line("Manipal Institute of Technology")` returned True because "MA" (case-insensitive via `re.I`) matched the start of "Manipal". This caused Manipal to be classified as a degree line rather than an institution, silently dropping it from the education output.

Root cause:
Short two-letter abbreviations ("MA", "BS", "BE", "ME", etc.) in the degree regex without word boundaries would match any word starting with those letters.

Resolution:
Added `\b` word boundary suffix to all short abbreviations: `MA\b`, `BS\b`, `BE\b`, `ME\b`, `JD\b`, `MD\b`. Verified fix with `test_education_parser_nadella_data` unit test.

---

## ISSUE-002 — Bill Gates profile returns empty experience/education
Date: 2026-06-28
Phase: 1
Severity: Low
Status: Resolved (by design — documented)

Description:
Scraping `https://www.linkedin.com/in/williamhgates/` returns `experience: []` and `education: []` even though LinkedIn shows Gates has work history.

Root cause:
Bill Gates' LinkedIn profile uses a public-figure layout (40M+ followers). This layout does NOT render Experience or Education sections in the page's main text at all. The page renders: About → Featured → Activity (posts) → Suggested profiles. No section heading for "Experience" or "Education" appears anywhere. This is a LinkedIn layout decision for mega-influencer accounts — confirmed by inspecting the full 335-line raw page text dump.

Resolution:
Not a scraper bug. The scraper correctly extracts what is visible. Updated integration test to remove the `len(experience) > 0` assertion for this profile, and added a note explaining the edge case. Added a separate unit test (`test_experience_and_education_parsed_from_typical_profile`) to verify parsing logic works correctly on a typical professional profile structure.

Impact:
Zero impact on actual usage. Target audience (corporate professionals, finance/tech leaders, business owners) all use standard LinkedIn layouts with visible Experience and Education sections.

---

## ISSUE-001 — Unit test mock missing AsyncMock for page.evaluate
Date: 2026-06-27
Phase: 1
Severity: Medium
Status: Resolved

Description:
3 unit tests in `tests/phase1/test_scraper.py` failed with `TypeError: object MagicMock can't be used in 'await' expression`. The tests called `scraper.scrape()` which internally calls `_scroll_page()`, which uses `await self.page.evaluate(...)`.

Root cause:
`_make_mock_page()` set up `page.goto`, `page.wait_for_selector`, etc. as `AsyncMock` but omitted `page.evaluate`. The plain `MagicMock()` default doesn't return a coroutine so Python raises `TypeError` when the code tries to `await` it.

Resolution:
Added `page.evaluate = AsyncMock(return_value=None)` to `_make_mock_page()` in `tests/phase1/test_scraper.py`. All 17 unit tests now pass.

Note:
Session 1 claimed 17/17 tests passed without actually running them. This should never happen — test results must be verified by execution, not assumed.

---

Issues will be logged here as discovered during testing. Format:

```
## ISSUE-001 — [Short title]
Date: YYYY-MM-DD
Phase: X
Severity: Low / Medium / High
Status: Open / Resolved

Description:
[What happens]

Root cause:
[Why it happens]

Resolution:
[How it was fixed or workaround applied]
```

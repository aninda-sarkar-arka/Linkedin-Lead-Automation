"""
LinkedIn Outreach AI Agent — entry point.

Modes:
  python main.py                        → Phase 1-7 for the default demo profile (interactive send)
  python main.py "Name"                 → search by name → Phase 1-7
  python main.py https://...            → Phase 1-7 for a given LinkedIn URL
  python main.py --auto-send            → skip approval prompt; send if QC passed, skip if failed
  python main.py --customer             → Phase 0: scrape the logged-in customer's own profile
  python main.py --discover             → discover network connections, pre-filter, run Phase 1-7
  python main.py --discover --limit 20  → limit discovery to 20 cards
"""
import asyncio
import sys
from pathlib import Path
from loguru import logger

from src.config.settings import settings
from src.browser.session import BrowserSession
from src.scraper.profile_scraper import ProfileScraper
from src.analysis.profile_analyser import ProfileAnalyser
from src.analysis.common_ground_finder import CommonGroundFinder
from src.analysis.strategy_builder import StrategyBuilder
from src.writer.message_writer import MessageWriter
from src.quality.quality_checker import QualityChecker
from src.browser.message_sender import MessageSender

# ------------------------------------------------------------------ #
# Logging setup
# ------------------------------------------------------------------ #
logger.remove()
logger.add(
    sys.stderr,
    level=settings.log_level,
    format="{time:HH:mm:ss} | {level} | {message}",
)
logger.add(
    settings.log_file_path,
    level="DEBUG",
    rotation="10 MB",
    retention="7 days",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
)


# ------------------------------------------------------------------ #
# Phase 1+2+3 — single prospect pipeline
# ------------------------------------------------------------------ #

async def run_prospect_pipeline(session, target: str, auto_send: bool = False) -> None:
    """
    Run Phase 1 → 2 → 3 → 4 → 5 → 6 → 7 for a single target (name or URL).
    `session` must already be logged in.
    """
    # Build scraper with Gemini for image analysis (if key available)
    gemini_client = None
    if settings.gemini_api_key:
        from google import genai
        gemini_client = genai.Client(api_key=settings.gemini_api_key)

    scraper = ProfileScraper(
        page=session.page,
        gemini_client=gemini_client,
        gemini_model=settings.gemini_model,
    )

    # Resolve name → URL
    if target.startswith("http"):
        profile_url = target
    else:
        profile_url = await scraper.search_by_name(target)
        if not profile_url:
            logger.error("Could not find LinkedIn profile for: {}", target)
            print(f"\n[No LinkedIn profile found for '{target}']")
            return
        await asyncio.sleep(2)

    # Phase 1 — Scrape
    profile = await scraper.scrape(profile_url)

    settings.profiles_dir_path.mkdir(parents=True, exist_ok=True)
    raw_path = settings.profiles_dir_path / f"{profile.profile_id}.json"
    raw_path.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 1 complete → {}", raw_path)

    print("\n" + "=" * 60)
    print("PHASE 1 — RAW PROFILE")
    print(f"Name:       {profile.full_name}")
    print(f"Headline:   {profile.headline}")
    print(f"Location:   {profile.location}")
    print(f"Experience: {len(profile.experience)} entries")
    print(f"Education:  {len(profile.education)} entries")
    print(f"Posts:      {len(profile.recent_posts)}")
    for i, p in enumerate(profile.recent_posts):
        preview = p.text[:80].replace("\n", " ").encode("cp1252", errors="replace").decode("cp1252")
        img_note = f" [image: {p.image_description[:40]}...]" if p.image_description else ""
        print(f"  Post {i+1}: {preview}...{img_note}")

    if not settings.gemini_api_key:
        print("\n[Phase 2+3 skipped — GEMINI_API_KEY not set in .env]")
        return

    # Phase 2 — Analyse
    try:
        analyser = ProfileAnalyser(api_key=settings.gemini_api_key, model=settings.gemini_model)
        analysed = await analyser.analyse(profile)
    except Exception as exc:
        logger.error("Phase 2 failed: {}", exc)
        print(f"\n[Phase 2 failed — {exc}]")
        return

    analysed_path = settings.profiles_dir_path / f"{profile.profile_id}_analysed.json"
    analysed_path.write_text(analysed.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 2 complete → {}", analysed_path)

    print("\n" + "=" * 60)
    print("PHASE 2 — PROFILE ANALYSIS")
    print(f"Role:       {analysed.current_role} @ {analysed.current_company}")
    print(f"Seniority:  {analysed.seniority_level}")
    print(f"Industry:   {analysed.industry}")
    print(f"Trajectory: {analysed.career_trajectory}")
    print(f"Fit:        {analysed.target_audience_fit.upper()}")
    print(f"Rationale:  {analysed.fit_rationale[:100]}...")
    if analysed.career_highlights:
        print("Highlights:")
        for h in analysed.career_highlights[:4]:
            print(f"  • {h}")
    if analysed.post_themes:
        print(f"Post themes: {', '.join(analysed.post_themes)}")

    # Phase 3 — Common Ground
    try:
        finder = CommonGroundFinder(api_key=settings.gemini_api_key, model=settings.gemini_model)
        common_ground = await finder.find(analysed)
    except Exception as exc:
        logger.error("Phase 3 failed: {}", exc)
        print(f"\n[Phase 3 failed — {exc}]")
        return

    cg_path = settings.profiles_dir_path / f"{profile.profile_id}_common_ground.json"
    cg_path.write_text(common_ground.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 3 complete → {}", cg_path)

    print("\n" + "=" * 60)
    print("PHASE 3 — COMMON GROUND")
    print(f"Angle:  {common_ground.outreach_angle}")
    print(f"Score:  {common_ground.personalisation_score}/5")
    print(f"Hook:   {common_ground.strongest_hook}")
    if common_ground.talking_points:
        print("Talking points:")
        for tp in common_ground.talking_points:
            print(f"  [{tp.strength.upper()}] {tp.angle}")
            print(f"    {tp.detail[:120]}")
    if common_ground.things_to_avoid:
        print("Avoid:")
        for t in common_ground.things_to_avoid:
            print(f"  • {t}")

    # Phase 4 — Strategy
    try:
        strategy_builder = StrategyBuilder(api_key=settings.gemini_api_key, model=settings.gemini_model)
        strategy = await strategy_builder.build(analysed, common_ground)
    except Exception as exc:
        logger.error("Phase 4 failed: {}", exc)
        print(f"\n[Phase 4 failed — {exc}]")
        return

    strategy_path = settings.profiles_dir_path / f"{profile.profile_id}_strategy.json"
    strategy_path.write_text(strategy.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 4 complete → {}", strategy_path)

    print("\n" + "=" * 60)
    print("PHASE 4 — OUTREACH STRATEGY")
    print(f"Type:         {strategy.message_type} (<={strategy.char_limit} chars)" if strategy.char_limit else f"Type: {strategy.message_type}")
    print(f"Tone:         {strategy.tone}")
    print(f"Opening:      {strategy.opening_move}")
    print(f"Hook:         {strategy.primary_hook}")
    if strategy.secondary_hook:
        print(f"2nd hook:     {strategy.secondary_hook}")
    print(f"Personalise:  {strategy.personalisation_element}")
    print(f"CTA:          {strategy.call_to_action}")
    print(f"Mention prop: {strategy.mention_property}")
    if strategy.things_to_include:
        print("Include:")
        for t in strategy.things_to_include:
            print(f"  + {t}")
    if strategy.things_to_exclude:
        print("Exclude:")
        for t in strategy.things_to_exclude:
            print(f"  - {t}")
    print(f"Rationale:    {strategy.strategy_rationale}")

    # Phase 5 — Write Message
    try:
        # Load writing style if customer profile exists
        writing_style = None
        customer_path = settings.profiles_dir_path.parent / "customer_profile.json"
        if customer_path.exists():
            from src.models.customer_profile import CustomerProfile
            import json as _json
            customer = CustomerProfile(
                **_json.loads(customer_path.read_text(encoding="utf-8"))
            )
            writing_style = customer.writing_style

        writer = MessageWriter(api_key=settings.gemini_api_key, model=settings.gemini_model)
        message = await writer.write(strategy, writing_style=writing_style)
    except Exception as exc:
        logger.error("Phase 5 failed: {}", exc)
        print(f"\n[Phase 5 failed — {exc}]")
        return

    message_path = settings.profiles_dir_path / f"{profile.profile_id}_message.json"
    message_path.write_text(message.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 5 complete → {}", message_path)

    print("\n" + "=" * 60)
    print("PHASE 5 — GENERATED MESSAGE")
    limit_note = f" (<={message.char_limit} chars)" if message.char_limit else ""
    print(f"Type:         {message.message_type}{limit_note}")
    limit_display = str(message.char_limit) if message.char_limit else "~"
    limit_ok = "OK" if message.within_limit else "OVER LIMIT"
    print(f"Chars:        {message.char_count} / {limit_display} -- {limit_ok}")
    print(f"\n--- MESSAGE ---\n{message.message_text}\n--- END ---")
    print(f"\nNote:         {message.confidence_note}")
    print("=" * 60)

    # Phase 6 — Quality Check
    try:
        checker = QualityChecker(api_key=settings.gemini_api_key, model=settings.gemini_model)
        quality = await checker.check(message, strategy)
    except Exception as exc:
        logger.error("Phase 6 failed: {}", exc)
        print(f"\n[Phase 6 failed — {exc}]")
        return

    quality_path = settings.profiles_dir_path / f"{profile.profile_id}_quality.json"
    quality_path.write_text(quality.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 6 complete → {}", quality_path)

    print("\n" + "=" * 60)
    print("PHASE 6 — QUALITY CHECK")
    verdict = "PASSED" if quality.passed else "FAILED"
    print(f"Verdict:       {verdict} (score: {quality.overall_score}/10)")
    print(f"Rewrites:      {quality.rewrite_count}")
    print(f"Spam:          {quality.spam_score}/10")
    print(f"Personal:      {quality.personalisation_score}/10")
    print(f"Tone:          {quality.tone_score}/10")
    print(f"Flow:          {quality.natural_flow_score}/10")
    print(f"Grammar:       {quality.grammar_score}/10")
    print(f"Common ground: {'YES' if quality.has_common_ground_mention else 'NO'}")
    print(f"Soft intro:    {'YES' if quality.has_soft_intro else 'NO'}")
    print(f"No hard sell:  {'YES' if quality.no_hard_sell else 'NO'}")
    if quality.issues:
        print("Issues:")
        for issue in quality.issues:
            print(f"  x {issue}")
    if quality.suggestions:
        print("Suggestions:")
        for suggestion in quality.suggestions:
            print(f"  -> {suggestion}")
    print(f"Note:          {quality.reviewer_note}")
    if quality.rewrite_count > 0:
        limit_chars = quality.message_text and len(quality.message_text)
        print(f"\n--- FINAL MESSAGE (after {quality.rewrite_count} rewrite(s)) [{limit_chars} chars] ---")
        print(quality.message_text)
        print("--- END ---")
    print("=" * 60)

    # Phase 7 — Send
    try:
        sender = MessageSender(page=session.page)
        approval_mode = "auto" if auto_send else "interactive"
        send_result = await sender.send(quality, profile_url, approval_mode=approval_mode)
    except Exception as exc:
        logger.error("Phase 7 failed: {}", exc)
        print(f"\n[Phase 7 failed — {exc}]")
        return

    send_path = settings.profiles_dir_path / f"{profile.profile_id}_send_result.json"
    send_path.write_text(send_result.model_dump_json(indent=2), encoding="utf-8")
    logger.success("Phase 7 complete -> {}", send_path)

    print("\n" + "=" * 60)
    print("PHASE 7 -- SEND RESULT")
    print(f"Action:   {send_result.action.upper()}")
    print(f"Reason:   {send_result.reason}")
    if send_result.sent_at:
        print(f"Sent at:  {send_result.sent_at.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 60)


# ------------------------------------------------------------------ #
# Phase 0 — Customer account scraping
# ------------------------------------------------------------------ #

async def run_customer_setup() -> None:
    """
    Phase 0: Scrape the logged-in account's own LinkedIn profile
    and extract their writing style. Saves data/customer_profile.json.
    """
    if not settings.gemini_api_key:
        print("[Phase 0 error] GEMINI_API_KEY not set in .env — needed for writing style analysis")
        return

    from src.scraper.customer_scraper import CustomerScraper

    settings.profiles_dir_path.mkdir(parents=True, exist_ok=True)

    async with BrowserSession() as session:
        logged_in = await session.login()
        if not logged_in:
            logger.error("Login failed. Aborting Phase 0.")
            return
        await asyncio.sleep(3)

        scraper = CustomerScraper(
            page=session.page,
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.gemini_model,
        )
        customer = await scraper.scrape()

    if not customer.full_name:
        print("[Phase 0] Could not scrape customer profile — check login and try again.")
        return

    print("\n" + "=" * 60)
    print("PHASE 0 — CUSTOMER PROFILE")
    print(f"Name:       {customer.full_name}")
    print(f"Headline:   {customer.headline}")
    print(f"Location:   {customer.location}")
    print(f"Posts:      {len(customer.recent_posts)}")
    print(f"\nWriting Style:")
    print(f"  Tone:         {customer.writing_style.tone}")
    print(f"  Avg length:   {customer.writing_style.avg_post_length}")
    print(f"  Uses emojis:  {customer.writing_style.uses_emojis}")
    print(f"  Uses hashtags:{customer.writing_style.uses_hashtags}")
    print(f"  Vocabulary:   {customer.writing_style.vocabulary_level}")
    if customer.writing_style.example_phrases:
        print("  Example phrases:")
        for phrase in customer.writing_style.example_phrases[:3]:
            print(f'    "{phrase}"')
    print(f"\n  Summary: {customer.writing_style.style_summary}")
    print("=" * 60)
    print(f"Saved to: data/customer_profile.json")


# ------------------------------------------------------------------ #
# Connection Discovery — mynetwork/grow/
# ------------------------------------------------------------------ #

async def run_discovery(limit: int | None = None, auto_send: bool = False) -> None:
    """
    Navigate to LinkedIn's 'People You May Know' page, pre-filter by bio,
    then run Phase 1+2+3 for each qualifying prospect.
    """
    from src.pipeline.connection_discovery import ConnectionDiscovery

    async with BrowserSession() as session:
        logged_in = await session.login()
        if not logged_in:
            logger.error("Login failed. Aborting discovery.")
            return
        await asyncio.sleep(3)

        discovery = ConnectionDiscovery(page=session.page)
        prospects = await discovery.discover(scroll_rounds=5, limit=limit)

        if not prospects:
            print("[Discovery] No prospects found on network page.")
            return

        print("\n" + "=" * 60)
        print("DISCOVERY — PEOPLE YOU MAY KNOW")
        print(f"Total found: {len(prospects)}")
        qualified = [p for p in prospects if p.qualifies]
        skipped = [p for p in prospects if not p.qualifies]
        print(f"Qualifying:  {len(qualified)}")
        print(f"Skipped:     {len(skipped)}")

        print("\nQualifying prospects (will be processed):")
        for p in qualified:
            print(f"  [{p.rank+1}] {p.name}")
            print(f"       Bio: {p.bio[:80]}")
            print(f"       URL: {p.profile_url}")

        print("\nSkipped (bio did not qualify):")
        for p in skipped[:10]:
            print(f"  [-] {p.name} | {p.bio[:60]}")
        if len(skipped) > 10:
            print(f"  ... and {len(skipped) - 10} more")

        if not qualified:
            print("\n[Discovery] No qualifying prospects to process.")
            return

        print("\n" + "=" * 60)
        print(f"Processing {len(qualified)} qualifying prospect(s) through Phase 1+2+3...")

        for i, prospect in enumerate(qualified, 1):
            print(f"\n[{i}/{len(qualified)}] Processing: {prospect.name}")
            print(f"Bio: {prospect.bio}")
            try:
                await run_prospect_pipeline(session, prospect.profile_url, auto_send=auto_send)
            except Exception as exc:
                logger.error("Pipeline failed for {}: {}", prospect.name, exc)
                print(f"  [Error] {exc}")

            # Polite delay between profiles
            if i < len(qualified):
                await asyncio.sleep(5)


# ------------------------------------------------------------------ #
# Entry point
# ------------------------------------------------------------------ #

def _parse_args() -> tuple[str, bool, bool, bool, int | None]:
    """Returns (target, is_customer, is_discover, auto_send, limit)."""
    args = sys.argv[1:]
    is_customer = "--customer" in args
    is_discover = "--discover" in args
    auto_send = "--auto-send" in args

    limit: int | None = None
    skip_next = False
    remaining: list[str] = []
    for i, a in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if a == "--limit":
            try:
                limit = int(args[i + 1])
            except (IndexError, ValueError):
                pass
            skip_next = True
            continue
        if a.startswith("--"):
            continue
        remaining.append(a)

    target = " ".join(remaining).strip()
    return target, is_customer, is_discover, auto_send, limit


if __name__ == "__main__":
    target, is_customer, is_discover, auto_send, limit = _parse_args()

    if is_customer:
        asyncio.run(run_customer_setup())

    elif is_discover:
        asyncio.run(run_discovery(limit=limit, auto_send=auto_send))

    else:
        # Normal single-prospect mode
        if not target:
            target = "https://www.linkedin.com/in/satyanadella/"

        async def _run_single():
            settings.profiles_dir_path.mkdir(parents=True, exist_ok=True)
            async with BrowserSession() as session:
                logged_in = await session.login()
                if not logged_in:
                    logger.error("Login failed.")
                    return
                await asyncio.sleep(3)
                await run_prospect_pipeline(session, target, auto_send=auto_send)

        asyncio.run(_run_single())

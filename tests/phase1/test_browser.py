"""
Phase 1 — Browser session unit tests.
Tests that do NOT require a live LinkedIn connection are marked normally.
Tests requiring a real browser are marked with @pytest.mark.integration.
Run only unit tests: pytest tests/phase1/test_browser.py -m "not integration"
Run all:            pytest tests/phase1/test_browser.py
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from src.browser.session import BrowserSession


class TestBrowserSessionUnit:

    def test_session_initial_state(self):
        session = BrowserSession()
        assert session.page is None
        assert session._browser is None
        assert session._context is None
        assert session._playwright is None

    @pytest.mark.asyncio
    async def test_close_without_launch_does_not_raise(self):
        session = BrowserSession()
        # Should be a no-op, not an exception
        await session.close()

    @pytest.mark.asyncio
    async def test_is_logged_in_returns_false_when_no_page(self):
        session = BrowserSession()
        result = await session.is_logged_in()
        assert result is False

    @pytest.mark.asyncio
    async def test_login_raises_if_not_launched(self):
        session = BrowserSession()
        with pytest.raises(RuntimeError, match="Browser not launched"):
            await session.login()

    @pytest.mark.asyncio
    async def test_context_manager_calls_launch_and_close(self):
        session = BrowserSession()
        session.launch = AsyncMock()
        session.close = AsyncMock()

        async with session:
            session.launch.assert_awaited_once()

        session.close.assert_awaited_once()


@pytest.mark.integration
class TestBrowserSessionIntegration:
    """These tests open a real browser and connect to LinkedIn."""

    @pytest.mark.asyncio
    async def test_browser_launches(self):
        session = BrowserSession()
        await session.launch()
        assert session.page is not None
        assert session._browser is not None
        await session.close()

    @pytest.mark.asyncio
    async def test_full_login_flow(self):
        """Requires valid credentials in .env"""
        async with BrowserSession() as session:
            result = await session.login()
            assert result is True, "Login should succeed with valid credentials"

    @pytest.mark.asyncio
    async def test_is_logged_in_after_login(self):
        async with BrowserSession() as session:
            await session.login()
            result = await session.is_logged_in()
            assert result is True

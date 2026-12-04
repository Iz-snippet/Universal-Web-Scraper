"""Optional Playwright renderer. Website scripts run only in a sandboxed browser context without downloads."""
from urllib.parse import urlparse
from utils.validators import validate_public_url

def render_page(url: str, timeout: int = 20) -> str:
    validate_public_url(url)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Browser rendering needs Playwright. Install the optional browser extra and Chromium, or use static HTML/API extraction.") from exc
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(java_script_enabled=True, accept_downloads=False, service_workers="block")
        page = context.new_page()
        # Every top-level destination is checked before navigation.
        def guard(route):
            try:
                validate_public_url(route.request.url)
                route.continue_()
            except Exception:
                route.abort()
        page.route("**/*", guard)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
            page.wait_for_timeout(1200)
            return page.content()
        finally:
            context.close(); browser.close()

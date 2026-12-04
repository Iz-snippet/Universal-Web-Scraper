"""Bounded, robots-aware static HTML fetching."""
import logging
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests

from config.settings import MAX_RESPONSE_BYTES, USER_AGENT
from utils.validators import validate_public_url

log = logging.getLogger(__name__)

class StaticFetcher:
    def __init__(self, timeout=20, delay=2.0, obey_robots=True):
        self.timeout, self.delay, self.obey_robots = timeout, max(.5, delay), obey_robots
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.5"})
        self._robots = {}

    def can_fetch(self, url):
        if not self.obey_robots: return True
        p = urlparse(url); origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._robots:
            rp = RobotFileParser()
            robots_url = urljoin(origin, "/robots.txt")
            try:
                # Fetch robots rules with the same SSRF and redirect checks as page requests.
                current = robots_url
                for _ in range(4):
                    validate_public_url(current)
                    response = self.session.get(current, timeout=self.timeout, allow_redirects=False)
                    if response.is_redirect:
                        target = response.headers.get("Location")
                        if not target: break
                        current = urljoin(current, target)
                        continue
                    if response.status_code < 400:
                        rp.parse(response.text[:256_000].splitlines())
                    break
            except Exception:
                log.info("robots.txt unavailable for %s", origin)
            self._robots[origin] = rp
        return self._robots[origin].can_fetch(USER_AGENT, url)

    def get(self, url):
        validate_public_url(url)
        if not self.can_fetch(url): raise PermissionError("robots.txt disallows access to this URL.")
        time.sleep(self.delay)
        current = url
        for _ in range(6):
            validate_public_url(current)
            response = self.session.get(current, timeout=self.timeout, allow_redirects=False, stream=True)
            if response.is_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location: raise requests.RequestException("Redirect response had no destination.")
                current = urljoin(current, location)
                continue
            if response.status_code in (401, 403, 429):
                response.close()
                raise PermissionError(f"The website denied automated access (HTTP {response.status_code}). No access controls were bypassed.")
            response.raise_for_status()
            size = int(response.headers.get("Content-Length") or 0)
            if size > MAX_RESPONSE_BYTES:
                response.close(); raise ValueError("Page exceeds the 8 MB response limit.")
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                if len(content) > MAX_RESPONSE_BYTES:
                    response.close(); raise ValueError("Page exceeds the 8 MB response limit.")
            response._content = bytes(content)
            response._content_consumed = True
            response.url = current
            return response
        raise requests.RequestException("Too many redirects.")

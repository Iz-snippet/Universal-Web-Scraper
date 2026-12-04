"""URL validation and DNS-level SSRF protection."""
import ipaddress
import socket
from urllib.parse import urlparse

class URLValidationError(ValueError):
    pass

def validate_public_url(url: str) -> str:
    url = (url or "").strip()
    try:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise URLValidationError("Enter a complete public http:// or https:// website address.")
        if parsed.username or parsed.password:
            raise URLValidationError("Website addresses containing embedded usernames or passwords are not allowed.")
        if parsed.port not in (None, 80, 443):
            raise URLValidationError("Only standard public web ports (80 and 443) are allowed.")
        host = parsed.hostname.rstrip(".").lower()
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise URLValidationError("Local and internal network addresses are blocked.")
        try:
            answers = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise URLValidationError("The website address could not be resolved.") from exc
        for answer in answers:
            ip = ipaddress.ip_address(answer[4][0].split("%", 1)[0])
            if not ip.is_global:
                raise URLValidationError("This address resolves to a private, reserved, or internal network and is blocked.")
        return url
    except URLValidationError:
        raise
    except Exception as exc:
        raise URLValidationError("Enter a valid public website URL.") from exc

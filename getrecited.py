"""Official dependency-free GetRecited read client; never follows redirects."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

# A readiness check reads a whole site before it answers.
RUN_TIMEOUT_SECONDS = 100
# The site refuses urllib's own name.
USER_AGENT = "getrecited-python"


class GetRecitedError(Exception):
    def __init__(self, status: int, code: str, request_id=None, retry_after=None):
        super().__init__(f"GetRecited request failed ({status}, {code}). See https://getrecited.com/auth.md.")
        self.status, self.code = status, code
        self.request_id, self.retry_after = request_id, retry_after


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GetRecited:
    def __init__(self, api_key: str, base_url="https://getrecited.com"):
        if not isinstance(api_key, str) or not api_key or any(c.isspace() for c in api_key):
            raise ValueError("Provide a Bearer API key or access token.")
        url = urlparse(base_url)
        if url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("Use HTTPS for remote origins; HTTP is only for loopback development.")
        if not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in {"", "/"}:
            raise ValueError("base_url must be an origin without credentials, path or query.")
        self._api_key, self._base_url = api_key, base_url.rstrip("/")

    def _get(self, path, payload=None, timeout=10):
        headers = {"Authorization": f"Bearer {self._api_key}", "Accept": "application/json", "User-Agent": USER_AGENT}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode()
        request = Request(f"{self._base_url}/api/v1{path}", data=data, headers=headers, method="POST" if data is not None else "GET")
        try:
            with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
                return json.loads(response.read())
        except HTTPError as exc:
            try:
                payload = json.loads(exc.read())
            except (ValueError, OSError):
                payload = {}
            code = payload.get("code", "invalid_response") if isinstance(payload, dict) else "invalid_response"
            if not isinstance(code, str) or not re.fullmatch("[a-z_]{1,64}", code):
                code = "invalid_response"
            retry = exc.headers.get("Retry-After", "")
            request_id = payload.get("request_id") if isinstance(payload, dict) else None
            if not isinstance(request_id, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,100}", request_id):
                request_id = None
            raise GetRecitedError(exc.code, code, request_id, int(retry) if retry.isdigit() else None) from None
        except (OSError, ValueError):
            raise GetRecitedError(0, "connection_failed") from None

    def describe(self):
        return self._get("")

    def brands(self):
        return self._get("/brands")

    def visibility(self, workspace_brand_id: str, days: int = 30):
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/visibility?days={_int(days, 'days', 1, 90)}")

    def scans(self, limit: int = 20, cursor: str | None = None):
        query = f"limit={_int(limit, 'limit', 1, 100)}"
        if cursor is not None:
            if not isinstance(cursor, str) or not re.fullmatch("[A-Za-z0-9_=-]{1,200}", cursor):
                raise ValueError("cursor must be the next_cursor of an earlier answer.")
            query += f"&cursor={cursor}"
        return self._get(f"/scans?{query}")

    def sources(self, workspace_brand_id: str, days: int = 30, limit: int = 20):
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/sources?days={_int(days, 'days', 1, 90)}&limit={_int(limit, 'limit', 1, 100)}")

    def reports(self, limit: int = 20):
        return self._get(f"/reports?limit={_int(limit, 'limit', 1, 100)}")

    def report(self, report_id: str):
        return self._get(f"/reports/{_uuid(report_id)}")

    def ai_crawlers(self, workspace_brand_id: str, days: int = 30, purpose=None, bot=None, vendor=None, source=None):
        """AI crawlers from the brand's connected logs; ``connected`` is False and nothing else is set until a source sends data."""
        query = {"days": str(_int(days, "days", 1, 90))}
        for name, value in (("purpose", purpose), ("bot", bot), ("vendor", vendor), ("source", source)):
            if value is None:
                continue
            if not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9_.-]{1,64}", value):
                raise ValueError(f"{name} must be a short identifier.")
            query[name] = value
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/agents/crawlers?{urlencode(query)}")

    def crawler_trends(self, workspace_brand_id: str, weeks: int = 8):
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/agents/trends?weeks={_int(weeks, 'weeks', 2, 26)}")

    def robots_audit(self, workspace_brand_id: str):
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/agents/robots")

    def agent_readiness(self, workspace_brand_id: str):
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/agents/readiness")

    def run_agent_readiness(self, workspace_brand_id: str):
        """Checks the brand's site again now and saves the result: up to a minute, no credits. Needs the run:readiness scope."""
        return self._get(f"/brands/{_uuid(workspace_brand_id)}/agents/readiness", {}, timeout=RUN_TIMEOUT_SECONDS)

    def verify_signature(self, url: str, headers: dict, method: str = "GET"):
        """Whether a request's Web Bot Auth (RFC 9421) signature verifies. Reads only."""
        if not isinstance(url, str) or not re.match("https?://", url):
            raise ValueError("url must be the request's absolute URL.")
        if not isinstance(headers, dict):
            raise ValueError("headers must map header names to values.")
        return self._get("/agents/verify", {"method": str(method).upper(), "url": url, "headers": headers})


def _uuid(value):
    return str(UUID(value))


def _int(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}.")
    return value

def main():
    parser = argparse.ArgumentParser(description="GetRecited read API JSON CLI")
    parser.add_argument("--base-url", default=os.getenv("GETRECITED_BASE_URL", "https://getrecited.com"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("brands")
    commands.add_parser("describe")
    for name in ("visibility", "sources", "crawlers", "crawler-trends", "robots", "readiness", "readiness-check"):
        commands.add_parser(name).add_argument("workspace_brand_id")
    commands.choices["visibility"].add_argument("--days", type=int, default=30)
    commands.choices["sources"].add_argument("--days", type=int, default=30)
    commands.choices["sources"].add_argument("--limit", type=int, default=20)
    crawlers = commands.choices["crawlers"]
    crawlers.add_argument("--days", type=int, default=30)
    for flag in ("--purpose", "--bot", "--vendor", "--source"):
        crawlers.add_argument(flag)
    commands.choices["crawler-trends"].add_argument("--weeks", type=int, default=8)
    scans = commands.add_parser("scans")
    scans.add_argument("--limit", type=int, default=20)
    scans.add_argument("--cursor")
    commands.add_parser("reports").add_argument("--limit", type=int, default=20)
    commands.add_parser("report").add_argument("report_id")
    args = parser.parse_args()
    try:
        client = GetRecited(os.getenv("GETRECITED_API_KEY", ""), args.base_url)
        calls = {
            "describe": lambda: client.describe(),
            "brands": lambda: client.brands(),
            "visibility": lambda: client.visibility(args.workspace_brand_id, args.days),
            "scans": lambda: client.scans(args.limit, args.cursor),
            "sources": lambda: client.sources(args.workspace_brand_id, args.days, args.limit),
            "reports": lambda: client.reports(args.limit),
            "report": lambda: client.report(args.report_id),
            "crawlers": lambda: client.ai_crawlers(args.workspace_brand_id, args.days, args.purpose, args.bot, args.vendor, args.source),
            "crawler-trends": lambda: client.crawler_trends(args.workspace_brand_id, args.weeks),
            "robots": lambda: client.robots_audit(args.workspace_brand_id),
            "readiness": lambda: client.agent_readiness(args.workspace_brand_id),
            "readiness-check": lambda: client.run_agent_readiness(args.workspace_brand_id),
        }
        data = calls[args.command]()
        print(json.dumps(data))
    except (GetRecitedError, ValueError) as exc:
        print(json.dumps({"code": getattr(exc, "code", "invalid_command"), "message": str(exc), "status": getattr(exc, "status", None), "retry_after": getattr(exc, "retry_after", None)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

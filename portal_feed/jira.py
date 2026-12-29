"""Read-only Jira Cloud client (REST v3). Basic auth with account email and API token.

One issue per Sugar Build: the issue key is taken from the Build's buildtask_c URL,
so no JQL search is needed. Only public-facing fields are requested.
"""
import base64
import re

from .http_json import request_json

ISSUE_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*-\d+$")
BROWSE_RE = re.compile(r"/browse/([A-Za-z][A-Za-z0-9_]*-\d+)")
FIELDS = "summary,status,fixVersions,updated"


def issue_key_from_url(url):
    """Return the Jira key from a .../browse/KEY-123 URL, or None."""
    if not url:
        return None
    m = BROWSE_RE.search(str(url))
    return m.group(1).upper() if m else None


class JiraClient:
    def __init__(self, base_url, email, api_token):
        self.base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{email}:{api_token}".encode()).decode()
        self._headers = {"Authorization": f"Basic {token}"}

    def issue(self, key):
        key = key.upper()
        if not ISSUE_KEY_RE.match(key):
            raise ValueError("invalid Jira issue key")
        data = request_json(
            "GET",
            f"{self.base_url}/rest/api/3/issue/{key}?fields={FIELDS}",
            headers=self._headers,
        )
        f = data.get("fields") or {}
        return {
            "key": data.get("key", key),
            "summary": f.get("summary") or "",
            "status": (f.get("status") or {}).get("name"),
            "fix_versions": [v.get("name") for v in (f.get("fixVersions") or []) if v.get("name")],
            "updated": f.get("updated"),
            "url": f"{self.base_url}/browse/{key}",
        }

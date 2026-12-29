"""Read-only Freshdesk client (API v2). Authenticates with the API key as the Basic username."""
import base64

from .http_json import request_json


class FreshdeskClient:
    def __init__(self, base_url, api_key):
        self.base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{api_key}:X".encode()).decode()
        self._headers = {"Authorization": f"Basic {token}"}

    def company(self, company_id):
        data = request_json("GET", f"{self.base_url}/api/v2/companies/{int(company_id)}", headers=self._headers)
        return {
            "id": data.get("id"),
            "name": data.get("name"),
            "domains": data.get("domains") or [],
            "description": data.get("description"),
        }

    def tickets(self, company_id, per_page=30):
        """Public-safe ticket summaries for one company. No bodies or requester details."""
        data = request_json(
            "GET",
            f"{self.base_url}/api/v2/tickets?company_id={int(company_id)}&per_page={int(per_page)}",
            headers=self._headers,
        ) or []
        return [
            {"id": t.get("id"), "subject": t.get("subject"), "status": t.get("status"),
             "updated_at": t.get("updated_at")}
            for t in data
        ]

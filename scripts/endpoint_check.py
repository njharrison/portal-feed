#!/usr/bin/env python3
"""Black-box checks of the running feed service, the same requests you would make with curl.

Reads FEED_API_TOKEN from the environment or a local .env file. Never prints the token.
Exit code is 0 if every check passes, 1 otherwise.

Usage:
  python3 scripts/endpoint_check.py --base-url http://localhost:8080 --uid 15
  python3 scripts/endpoint_check.py --base-url https://portal-feed-production.up.railway.app --uid 15 --customer 11000002768
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from portal_feed.envfile import load_env_file  # noqa: E402


def call(base, path, token=None):
    req = urllib.request.Request(base.rstrip("/") + path)
    if token is not None:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, None


def run_checks(base, token, uid, customer=None):
    """Return a list of (name, passed, detail). Pure HTTP, so it can be pointed at any base URL."""
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    status, body = call(base, "/healthz")
    check("healthz returns 200 ok", status == 200 and body == {"status": "ok"}, f"HTTP {status}")

    status, _ = call(base, f"/feed/{uid}")
    check("feed without token is 401", status == 401, f"HTTP {status}")

    status, _ = call(base, f"/feed/{uid}", token="wrong-token")
    check("feed with wrong token is 401", status == 401, f"HTTP {status}")

    status, users = call(base, "/users", token=token)
    check("users with token returns 200 list", status == 200 and isinstance(users, list), f"HTTP {status}")

    status, feed = call(base, f"/feed/{uid}", token=token)
    ok = status == 200 and isinstance(feed, dict) and "assigned" in feed and "available_to_request" in feed
    detail = f"HTTP {status}"
    if ok:
        detail += f", assigned={len(feed['assigned'])}, available={len(feed['available_to_request'])}"
        # Private content is category 25 (categoryid in CDS responses). Never advertised.
        private_leak = any(str(item.get("categoryid")) == "25" or "private" in str(item.get("category", "")).lower()
                           for item in feed["available_to_request"])
        check("available_to_request has no Private items", not private_leak, detail)
    check("feed with token returns assigned and available lists", ok, detail)

    status, feed2 = call(base, f"/feed/{uid}", token=token)
    check("second feed call is served and stable", status == 200 and feed2 == feed, f"HTTP {status}")

    status, _ = call(base, "/feed/999999999", token=token)
    check("unknown uid is 404", status == 404, f"HTTP {status}")

    if customer:
        status, body = call(base, f"/customer/{customer}", token=token)
        check("customer lookup returns 200", status == 200 and isinstance(body, dict), f"HTTP {status}")

    return results


def main():
    load_env_file()
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8080")
    ap.add_argument("--uid", required=True, help="CDS uid to test, e.g. 15 for BMW Motorsport")
    ap.add_argument("--customer", help="Freshdesk company ID to test /customer (optional)")
    args = ap.parse_args()

    token = os.environ.get("FEED_API_TOKEN", "")
    if not token:
        sys.exit("FEED_API_TOKEN is not set (environment or .env)")

    results = run_checks(args.base_url, token, args.uid, args.customer)
    for name, passed, detail in results:
        print(f"[{'PASS' if passed else 'FAIL'}] {name}  ({detail})")
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

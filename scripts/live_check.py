#!/usr/bin/env python3
"""Read-only live check of Sugar, Jira and Freshdesk. Run on a machine that can reach them.

Credentials come from environment variables, or from a local .env file (git-ignored).
Never pass them as arguments.
Prints counts and short field previews, never tokens or passwords.

Usage (example):
  python3 scripts/live_check.py --build <sugar_build_id> [--company <freshdesk_id>]

Needs: SUGAR_BASE_URL, SUGAR_CLIENT_ID, SUGAR_CLIENT_SECRET, SUGAR_USERNAME, SUGAR_PASSWORD,
       SUGAR_PLATFORM (optional), JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN,
       FRESHDESK_BASE_URL, FRESHDESK_API_KEY (only if --company is given).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from portal_feed import freshdesk, jira, release_notes, sugar  # noqa: E402
from portal_feed.envfile import load_env_file  # noqa: E402
from portal_feed.http_json import UpstreamError  # noqa: E402


def env(name, required=True):
    value = os.environ.get(name, "")
    if required and not value:
        sys.exit(f"Missing environment variable: {name}")
    return value


def step(label, fn):
    try:
        result = fn()
        print(f"[ok]   {label}")
        return result
    except (UpstreamError, ValueError, KeyError) as exc:
        print(f"[fail] {label}: {exc}")
        return None


def main():
    load_env_file()
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, help="Sugar Build record ID")
    ap.add_argument("--company", help="Freshdesk company ID (optional)")
    args = ap.parse_args()

    s = sugar.SugarClient(
        env("SUGAR_BASE_URL"), env("SUGAR_CLIENT_ID"), os.environ.get("SUGAR_CLIENT_SECRET", ""),
        env("SUGAR_USERNAME"), env("SUGAR_PASSWORD"), os.environ.get("SUGAR_PLATFORM", "portal-feed"),
    )
    build = step("Sugar: fetch Build", lambda: s.get_record("Builds", args.build, fields=["name", "buildtask_c"]))
    if build:
        print(f"       build name: {build.get('name')!r}")
        key = jira.issue_key_from_url(build.get("buildtask_c"))
        print(f"       Jira key from buildtask_c: {key or 'NONE'}")

        notes = step("Sugar: Product Info notes for Build", lambda: release_notes.notes_for_builds(s, [args.build]))
        if notes is not None:
            items = notes.get(args.build, [])
            print(f"       notes found: {len(items)}")
            for n in items[:3]:
                print(f"       - {n[:80]!r}")

        if key:
            j = jira.JiraClient(env("JIRA_BASE_URL"), env("JIRA_EMAIL"), env("JIRA_API_TOKEN"))
            issue = step(f"Jira: fetch {key}", lambda: j.issue(key))
            if issue:
                print(f"       status={issue['status']} fix_versions={issue['fix_versions']}")

    if args.company:
        f = freshdesk.FreshdeskClient(env("FRESHDESK_BASE_URL"), env("FRESHDESK_API_KEY"))
        company = step(f"Freshdesk: company {args.company}", lambda: f.company(args.company))
        if company:
            print(f"       name={company['name']!r}")
        tickets = step("Freshdesk: tickets", lambda: f.tickets(args.company))
        if tickets is not None:
            print(f"       tickets returned: {len(tickets)}")


if __name__ == "__main__":
    main()

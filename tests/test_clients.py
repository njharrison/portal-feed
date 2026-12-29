import os
import unittest
from unittest import mock

from portal_feed import freshdesk, sugar
from portal_feed.http_json import UpstreamError
from portal_feed.mapping import load_customer_map
from portal_feed.service import FeedService, FeedCache

MAP = os.path.join(os.path.dirname(__file__), "..", "data", "freshdesk_map.csv")


class MappingTests(unittest.TestCase):
    def test_counts_match_reviewed_map(self):
        f2s, s2f = load_customer_map(MAP)
        self.assertEqual(len(f2s), 233)
        self.assertEqual(len(s2f), 236)

    def test_one_to_many_both_directions(self):
        f2s, s2f = load_customer_map(MAP)
        self.assertEqual(len(f2s["11000002768"]), 2)
        self.assertEqual(sorted(s2f["14b6c964-8752-c0ca-71d5-534bb19ddd7d"]), ["11000024943", "11000061737"])


class FreshdeskTests(unittest.TestCase):
    def test_company_parsed_and_auth_header_sent(self):
        client = freshdesk.FreshdeskClient("https://example.freshdesk.com/", "KEY")
        with mock.patch.object(freshdesk, "request_json", return_value={"id": 5, "name": "Acme", "domains": ["acme.com"]}) as rj:
            c = client.company(5)
        self.assertEqual(c["name"], "Acme")
        url = rj.call_args.args[1]
        self.assertEqual(url, "https://example.freshdesk.com/api/v2/companies/5")
        self.assertTrue(rj.call_args.kwargs["headers"]["Authorization"].startswith("Basic "))


class SugarTests(unittest.TestCase):
    def test_token_fetched_once_then_reused(self):
        client = sugar.SugarClient("https://x.sugaropencloud.eu", "id", "secret", "u", "p")
        responses = [
            {"access_token": "T1", "expires_in": 3600},
            {"id": "a1", "name": "Acme"},
            {"id": "a2", "name": "Acme 2"},
        ]
        with mock.patch.object(sugar, "request_json", side_effect=responses) as rj:
            client.get_record("Accounts", "a1", fields=["name"])
            client.get_record("Accounts", "a2", fields=["name"])
        self.assertEqual(rj.call_count, 3)  # one token call, two record calls
        self.assertEqual(rj.call_args_list[0].args[1], "https://x.sugaropencloud.eu/rest/v11_8/oauth2/token")


class CustomerTests(unittest.TestCase):
    def test_customer_lookup_returns_company_and_accounts(self):
        f2s, s2f = load_customer_map(MAP)
        fd = mock.Mock()
        fd.company.return_value = {"id": 11000002768, "name": "Acme"}
        sg = mock.Mock()
        sg.get_record.side_effect = lambda module, rid, fields=None: {"name": f"Account {rid[:4]}"}
        svc = FeedService(cds=None, cache=FeedCache(60), freshdesk=fd, sugar=sg, customer_map=(f2s, s2f))
        out = svc.customer_for("11000002768")
        self.assertEqual(out["company"]["name"], "Acme")
        self.assertEqual(len(out["sugar_accounts"]), 2)

    def test_upstream_errors_do_not_leak_headers(self):
        err = UpstreamError("GET https://x failed: HTTP 401")
        self.assertNotIn("Authorization", str(err))


if __name__ == "__main__":
    unittest.main()


from portal_feed import jira  # noqa: E402


class JiraTests(unittest.TestCase):
    def test_key_from_build_url(self):
        self.assertEqual(jira.issue_key_from_url("https://rfpro.atlassian.net/browse/rfp-42"), "RFP-42")
        self.assertIsNone(jira.issue_key_from_url("https://example.com/nothing"))
        self.assertIsNone(jira.issue_key_from_url(None))

    def test_issue_parsed_and_auth_sent(self):
        client = jira.JiraClient("https://rfpro.atlassian.net/", "a@b.c", "TOK")
        payload = {"key": "RFP-42", "fields": {
            "summary": "Build 2027.1", "status": {"name": "Done"},
            "fixVersions": [{"name": "2027.1"}], "updated": "2026-12-01T10:00:00.000+0000"}}
        with mock.patch.object(jira, "request_json", return_value=payload) as rj:
            i = client.issue("rfp-42")
        self.assertEqual(i["status"], "Done")
        self.assertEqual(i["fix_versions"], ["2027.1"])
        self.assertEqual(i["url"], "https://rfpro.atlassian.net/browse/RFP-42")
        self.assertIn("/rest/api/3/issue/RFP-42?fields=", rj.call_args.args[1])
        self.assertTrue(rj.call_args.kwargs["headers"]["Authorization"].startswith("Basic "))

    def test_rejects_bad_key_without_calling_jira(self):
        client = jira.JiraClient("https://x.atlassian.net", "a", "b")
        with mock.patch.object(jira, "request_json") as rj:
            with self.assertRaises(ValueError):
                client.issue("x; drop")
        rj.assert_not_called()


class FreshdeskTicketTests(unittest.TestCase):
    def test_tickets_strip_bodies_and_requesters(self):
        client = freshdesk.FreshdeskClient("https://example.freshdesk.com", "KEY")
        raw = [{"id": 1, "subject": "Help", "status": 2, "updated_at": "t", "description": "secret", "requester_id": 9}]
        with mock.patch.object(freshdesk, "request_json", return_value=raw) as rj:
            out = client.tickets(7)
        self.assertEqual(out, [{"id": 1, "subject": "Help", "status": 2, "updated_at": "t"}])
        self.assertIn("company_id=7", rj.call_args.args[1])


class SugarRelatedTests(unittest.TestCase):
    def test_related_uses_link_path_and_returns_records(self):
        client = sugar.SugarClient("https://x.sugaropencloud.eu", "id", "secret", "u", "p")
        with mock.patch.object(sugar, "request_json", side_effect=[
            {"access_token": "T", "expires_in": 3600},
            {"records": [{"id": "pi1"}]},
        ]) as rj:
            out = client.related("Builds", "b1", "scans_build_pinfo_product_information", fields=["name"])
        self.assertEqual(out, [{"id": "pi1"}])
        url = rj.call_args_list[1].args[1]
        self.assertIn("/Builds/b1/link/scans_build_pinfo_product_information", url)
        self.assertIn("fields=name", url)


from portal_feed import release_notes  # noqa: E402


class ReleaseNotesTests(unittest.TestCase):
    def test_notes_fetched_per_build_and_blanks_dropped(self):
        client = mock.Mock()
        client.related.side_effect = [
            [{"release_latest_notes_c": " Fixed X "}, {"release_latest_notes_c": "  "}],
            [],
        ]
        out = release_notes.notes_for_builds(client, ["b1", "b2"])
        self.assertEqual(out, {"b1": ["Fixed X"], "b2": []})
        first = client.related.call_args_list[0]
        self.assertEqual(first.args, ("Builds", "b1", release_notes.LINK))
        self.assertIn(release_notes.NOTES_FIELD, first.kwargs["fields"])

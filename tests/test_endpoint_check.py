import importlib.util
import os
import threading
import unittest
from http.server import ThreadingHTTPServer

from portal_feed.service import make_handler

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("endpoint_check", os.path.join(HERE, "..", "scripts", "endpoint_check.py"))
endpoint_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(endpoint_check)

TOKEN = "test-token"


class FakeService:
    def user_directory(self):
        return {15: "bmw", 3: "gm"}

    def feed_for(self, uid, refresh=False):
        return {"uid": str(uid), "assigned": [{"id": "a1", "name": "DCM 1", "category": "DCMs - Current"}],
                "available_to_request": [{"id": "b1", "name": "DCM 2", "category": "DCMs - Current"}]}

    def customer_for(self, freshdesk_id):
        return {"freshdesk": {"id": int(freshdesk_id), "name": "Acme"}, "sugar_accounts": []}


class EndpointCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(FakeService(), TOKEN))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_all_checks_pass_against_service(self):
        results = endpoint_check.run_checks(self.base, TOKEN, 15, customer="1")
        failures = [r for r in results if not r[1]]
        self.assertEqual(failures, [], failures)

    def test_wrong_token_is_reported_as_failure(self):
        results = endpoint_check.run_checks(self.base, "not-the-token", 15)
        names = {r[0]: r[1] for r in results}
        self.assertFalse(names["users with token returns 200 list"])

    def test_private_item_in_available_list_is_flagged(self):
        class Leaky(FakeService):
            def feed_for(self, uid, refresh=False):
                return {"assigned": [], "available_to_request": [{"id": "p", "categoryid": 25}]}
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Leaky(), TOKEN))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            results = endpoint_check.run_checks(f"http://127.0.0.1:{server.server_address[1]}", TOKEN, 15)
        finally:
            server.shutdown()
            server.server_close()
        names = {r[0]: r[1] for r in results}
        self.assertFalse(names["available_to_request has no Private items"])


if __name__ == "__main__":
    unittest.main()

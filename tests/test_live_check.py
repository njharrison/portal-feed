import importlib.util
import os
import unittest
from unittest import mock

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("live_check", os.path.join(HERE, "..", "scripts", "live_check.py"))
live_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live_check)


class LiveCheckTests(unittest.TestCase):
    def test_missing_env_var_exits_with_name_only(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(SystemExit) as cm:
                live_check.env("SUGAR_PASSWORD")
        self.assertIn("SUGAR_PASSWORD", str(cm.exception))
        self.assertNotIn("secret", str(cm.exception).lower())

    def test_step_reports_failure_without_raising(self):
        def boom():
            raise live_check.UpstreamError("GET x failed: HTTP 403")
        with mock.patch("builtins.print") as p:
            self.assertIsNone(live_check.step("thing", boom))
        self.assertIn("[fail]", p.call_args.args[0])


if __name__ == "__main__":
    unittest.main()

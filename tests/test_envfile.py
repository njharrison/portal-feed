import os
import tempfile
import unittest
from unittest import mock

from portal_feed.envfile import load_env_file


class EnvFileTests(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile("w", delete=False, suffix=".env", encoding="utf-8")
        fh.write(text)
        fh.close()
        self.addCleanup(os.unlink, fh.name)
        return fh.name

    def test_parses_quotes_comments_and_export(self):
        path = self._write("# c\n\nA_ONE=plain\nB_TWO=\"with spaces\"\nexport C_THREE='x=y'\nBAD LINE\n")
        with mock.patch.dict(os.environ, {}, clear=True):
            n = load_env_file(path)
            self.assertEqual(n, 3)
            self.assertEqual(os.environ["A_ONE"], "plain")
            self.assertEqual(os.environ["B_TWO"], "with spaces")
            self.assertEqual(os.environ["C_THREE"], "x=y")

    def test_existing_environment_wins(self):
        path = self._write("PORT=9999\n")
        with mock.patch.dict(os.environ, {"PORT": "8080"}, clear=True):
            load_env_file(path)
            self.assertEqual(os.environ["PORT"], "8080")

    def test_missing_file_is_noop(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(load_env_file("/nonexistent/.env"), 0)


if __name__ == "__main__":
    unittest.main()

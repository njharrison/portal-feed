import unittest

from portal_feed.name_match import candidates, normalise


class NameMatchTests(unittest.TestCase):
    def test_normalise_ignores_case_spaces_and_punctuation(self):
        self.assertEqual(normalise("BMW Motorsport"), normalise("BMWMotorsport"))
        self.assertEqual(normalise("Honda HGT (HEV/PHEV)"), "hondahgthevphev")

    def test_exact_normalised_match_only(self):
        accounts = [{"id": "a1", "name": "BMW Motorsport"},
                    {"id": "a2", "name": "BMW Motorsport Europe"},
                    {"id": "a3", "name": "Ferrari"}]
        self.assertEqual(candidates(["BMWMotorsport", "BMW Motorsport"], accounts), [("a1", "BMW Motorsport")])

    def test_no_match_returns_empty(self):
        self.assertEqual(candidates(["Nobody"], [{"id": "a1", "name": "BMW Motorsport"}]), [])

    def test_blank_names_never_match(self):
        self.assertEqual(candidates(["", None], [{"id": "a1", "name": ""}]), [])


if __name__ == "__main__":
    unittest.main()

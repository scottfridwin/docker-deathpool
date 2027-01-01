import tempfile
import unittest
from pathlib import Path

import app


class DeathPoolTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        years_dir = Path(self.temp_dir.name) / "years"
        years_dir.mkdir()
        (years_dir / "2026.json").write_text(
            """{
              "year": 2026,
              "title": "Test Year",
              "players": ["Test Player", "Other Player"],
              "picks": [{
                "position": 1,
                "player": "Test Player",
                "selection": "Dead Person",
                "series": "Show",
                "dead": true
              }]
            }""",
            encoding="utf-8",
        )
        app.DATA_DIR = Path(self.temp_dir.name)
        app.app.config.update(TESTING=True)
        self.client = app.app.test_client()

    def tearDown(self):
        app.DATA_DIR = Path("/app/data")
        self.temp_dir.cleanup()

    def test_home_lists_year(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"2026", response.data)

    def test_year_renders_and_scores_pick(self):
        response = self.client.get("/year/2026")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Player", response.data)
        self.assertIn(b"1 point", response.data)
        self.assertIn(b"DEAD", response.data)
        self.assertIn(b"Draft order", response.data)
        self.assertIn(b"Dead Person", response.data)

    def test_unknown_year_is_404(self):
        response = self.client.get("/year/1999")
        self.assertEqual(response.status_code, 404)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()

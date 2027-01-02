import json
import tempfile
import unittest
from pathlib import Path

import app


class DeathPoolTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.years_dir = Path(self.temp_dir.name) / "years"
        self.years_dir.mkdir()
        (self.years_dir / "2026.json").write_text(
            """{
              "year": 2026,
              "title": "Test Year",
              "picks": [
                {
                  "position": 1,
                  "player": "Test Player",
                  "selection": "Dead Person",
                  "dead": true
                },
                {
                  "position": 2,
                  "player": "Other Player",
                  "selection": "Living Person"
                }
              ]
            }""",
            encoding="utf-8",
        )
        self.original_data_dir = app.DATA_DIR
        self.original_work_dir = app.WORK_DIR
        app.DATA_DIR = Path(self.temp_dir.name)
        app.WORK_DIR = Path(self.temp_dir.name) / "work"
        app.WORK_DIR.mkdir()
        self.write_research(
            {
                "Dead Person": {
                    "status": "dead",
                    "birth_date": "1966-12-31",
                    "death_date": "2026-01-01",
                    "death_year": 2026,
                },
                "Living Person": {"status": "alive"},
            }
        )
        app.app.config.update(TESTING=True)
        self.client = app.app.test_client()

    def tearDown(self):
        app.DATA_DIR = self.original_data_dir
        app.WORK_DIR = self.original_work_dir
        self.temp_dir.cleanup()

    def write_research(self, people):
        (app.WORK_DIR / app.STATUS_FILE).write_text(
            json.dumps({"version": 1, "updated_at": "test", "people": people}),
            encoding="utf-8",
        )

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
        self.assertIn(b"DEAD 2026", response.data)
        self.assertIn(b"ALIVE", response.data)
        self.assertIn(b'<td class="score">41</td>', response.data)

    def test_unknown_year_is_404(self):
        response = self.client.get("/year/1999")
        self.assertEqual(response.status_code, 404)

    def test_social_picks_award_values_to_drafted_players(self):
        data = {
            "year": 2027,
            "players": ["Not Drafted"],
            "picks": [
                {"position": 1, "player": "Zed", "selection": "One"},
                {"position": 2, "player": "Amy", "selection": "Two"},
                {"position": 3, "player": "Lee", "selection": "Three"},
            ],
            "socials": [
                {"selection": "Social A", "value": "2"},
                {"selection": "Social B", "value": 3},
                {"selection": "Still Alive", "value": 10},
            ],
        }
        (self.years_dir / "2027.json").write_text(json.dumps(data), encoding="utf-8")
        self.write_research(
            {
                "One": {"status": "dead", "death_year": 2027},
                "Two": {"status": "dead", "death_year": 2027},
                "Three": {"status": "alive"},
                "Social A": {"status": "dead", "death_year": 2027},
                "Social B": {"status": "dead", "death_year": 2027},
                "Still Alive": {"status": "alive"},
            }
        )

        response = self.client.get("/year/2027")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Not Drafted", page)
        self.assertIn("Social picks", page)
        self.assertIn("Social A", page)
        self.assertIn("Still Alive", page)
        self.assertRegex(
            page,
            r"<td>1</td>\s*<td><b>Amy</b></td>\s*"
            r'<td class="score">6</td>\s*'
            r'<td class="score">0</td>',
        )
        self.assertRegex(
            page, r"<td>1</td>\s*<td><b>Zed</b></td>\s*<td class=\"score\">6</td>"
        )
        self.assertRegex(
            page, r"<td>3</td>\s*<td><b>Lee</b></td>\s*<td class=\"score\">5</td>"
        )

    def test_invalid_social_value_is_reported(self):
        for value in (True, -1, 1.5, "invalid", None):
            with self.subTest(value=value):
                data = {
                    "year": 2027,
                    "picks": [],
                    "socials": [{"selection": "Social", "value": value}],
                }
                (self.years_dir / "2027.json").write_text(
                    json.dumps(data), encoding="utf-8"
                )

                with self.assertRaisesRegex(ValueError, "Social pick value"):
                    self.client.get("/year/2027")

    def test_social_score_in_legacy_participant_format(self):
        data = {
            "year": 2027,
            "participants": [
                {"name": "Player", "picks": [{"character": "Pick", "dead": True}]}
            ],
            "socials": [{"selection": "Social", "value": 2, "dead": True}],
        }
        (self.years_dir / "2027.json").write_text(json.dumps(data), encoding="utf-8")
        self.write_research(
            {
                "Pick": {"status": "dead", "death_year": 2027},
                "Social": {"status": "dead", "death_year": 2027},
            }
        )

        page = self.client.get("/year/2027").get_data(as_text=True)
        self.assertIn("Player -- 3 points", page)

    def test_scoring_uses_pool_year_yuc_and_wikipedia_title_override(self):
        data = {
            "year": 2027,
            "picks": [
                {"position": 1, "player": "Zed", "selection": "Recent"},
                {"position": 2, "player": "Amy", "selection": "Before birthday"},
                {
                    "position": 3,
                    "player": "Lee",
                    "selection": "Wrong name",
                    "wikipedia_title": "Right Person",
                },
                {"position": 4, "player": "Lee", "selection": "Old death"},
                {"position": 5, "player": "Lee", "selection": "Unknown", "dead": True},
            ],
            "socials": [{"selection": "Old death", "value": 10}],
        }
        (self.years_dir / "2027.json").write_text(json.dumps(data), encoding="utf-8")
        self.write_research(
            {
                "Recent": {
                    "status": "dead",
                    "death_year": 2027,
                    "birth_date": "1957-01-01",
                    "death_date": "2027-01-01",
                },
                "Before birthday": {
                    "status": "dead",
                    "death_year": 2027,
                    "birth_date": "1957-01-02",
                    "death_date": "2027-01-01",
                },
                "Right Person": {"status": "dead", "death_year": 2027},
                "Old death": {
                    "status": "dead",
                    "death_year": 2026,
                    "birth_date": "2000-01-01",
                    "death_date": "2026-01-01",
                },
                "Unknown": {"status": "unknown"},
            }
        )

        page = self.client.get("/year/2027").get_data(as_text=True)
        self.assertRegex(
            page,
            r"<td>1</td>\s*<td><b>Amy</b></td>\s*"
            r'<td class="score">1</td>\s*<td class="score">31</td>',
        )
        self.assertRegex(
            page,
            r"<td>2</td>\s*<td><b>Zed</b></td>\s*"
            r'<td class="score">1</td>\s*<td class="score">30</td>',
        )
        self.assertRegex(
            page,
            r"<td>3</td>\s*<td><b>Lee</b></td>\s*"
            r'<td class="score">1</td>\s*<td class="score">0</td>',
        )
        self.assertIn("(UNKNOWN)", page)

    def test_missing_research_is_unknown_and_does_not_use_manual_flags(self):
        (app.WORK_DIR / app.STATUS_FILE).unlink()
        page = self.client.get("/year/2026").get_data(as_text=True)
        self.assertIn("Not yet available", page)
        self.assertIn("(UNKNOWN)", page)
        self.assertIn("Test Player -- 0 points", page)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import researcher


def statement(value, rank="normal"):
    return {
        "rank": rank,
        "mainsnak": {"snaktype": "value", "datavalue": {"value": value}},
    }


def date_statement(value, precision=11, rank="normal"):
    return statement(
        {"time": value, "precision": precision, "calendarmodel": researcher.GREGORIAN},
        rank,
    )


class ResearcherTests(unittest.TestCase):
    def test_extracts_human_dates_and_resolves_redirect(self):
        wiki = {
            "query": {
                "pages": [
                    {"title": "Resolved Name", "pageprops": {"wikibase_item": "Q42"}}
                ]
            }
        }
        wikidata = {
            "entities": {
                "Q42": {
                    "claims": {
                        "P31": [statement({"id": "Q5"})],
                        "P569": [date_statement("+1950-06-03T00:00:00Z")],
                        "P570": [date_statement("+2027-01-02T00:00:00Z")],
                    }
                }
            }
        }
        with patch("researcher.api_get", side_effect=[wiki, wikidata]):
            result = researcher.research_title("Redirect")
        self.assertEqual(result["status"], "dead")
        self.assertEqual(result["birth_date"], "1950-06-03")
        self.assertEqual(result["death_date"], "2027-01-02")
        self.assertEqual(result["death_year"], 2027)
        self.assertEqual(result["wikipedia_title"], "Resolved Name")

    def test_living_category_and_unresolved_or_nonhuman_pages(self):
        wiki = {
            "query": {
                "pages": [
                    {
                        "title": "Person",
                        "pageprops": {"wikibase_item": "Q42"},
                        "categories": [{"title": "Category:Living people"}],
                    }
                ]
            }
        }
        claims = {"P31": [statement({"id": "Q5"})]}
        wikidata = {"entities": {"Q42": {"claims": claims}}}
        with patch("researcher.api_get", side_effect=[wiki, wikidata]):
            self.assertEqual(researcher.research_title("Person")["status"], "alive")
        wiki["query"]["pages"][0]["categories"] = []
        with patch("researcher.api_get", side_effect=[wiki, wikidata]):
            self.assertEqual(researcher.research_title("Person")["status"], "unknown")
        claims["P31"] = [statement({"id": "Q1"})]
        with (
            patch("researcher.api_get", side_effect=[wiki, wikidata]),
            self.assertRaisesRegex(ValueError, "not identified as a human"),
        ):
            researcher.research_title("Person")
        with (
            patch(
                "researcher.api_get",
                return_value={
                    "query": {"pages": [{"title": "Missing", "missing": True}]}
                },
            ),
            self.assertRaisesRegex(ValueError, "not found"),
        ):
            researcher.research_title("Missing")

    def test_partial_conflicting_and_preferred_dates(self):
        self.assertEqual(
            researcher.claim_date([date_statement("+2027-00-00T00:00:00Z", 9)]),
            (2027, None),
        )
        self.assertEqual(
            researcher.claim_date(
                [
                    date_statement("+2026-01-01T00:00:00Z"),
                    date_statement("+2027-01-01T00:00:00Z"),
                ]
            ),
            (None, None),
        )
        self.assertEqual(
            researcher.claim_date(
                [
                    date_statement("+2026-01-01T00:00:00Z"),
                    date_statement("+2027-01-01T00:00:00Z", rank="preferred"),
                ]
            ),
            (2027, "2027-01-01"),
        )

    def test_research_cycle_deduplicates_and_records_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            years = root / "data" / "years"
            years.mkdir(parents=True)
            (years / "2027.json").write_text(
                json.dumps(
                    {
                        "picks": [
                            {"selection": "Name", "wikipedia_title": "Person"},
                            {"selection": "Person"},
                        ],
                        "socials": [{"selection": "Missing", "value": 2}],
                    }
                ),
                encoding="utf-8",
            )
            (years / "2026.json").write_text(
                json.dumps({"participants": [{"picks": [{"character": "Person"}]}]}),
                encoding="utf-8",
            )
            with (
                patch(
                    "researcher.research_title",
                    side_effect=[URLError("offline"), {"status": "alive"}],
                ) as lookup,
                patch("researcher.time.sleep"),
                self.assertLogs("researcher", level="WARNING"),
            ):
                researcher.research_once(root / "data", root / "work")
            self.assertEqual(lookup.call_count, 2)
            status = json.loads((root / "work" / researcher.STATUS_FILE).read_text())
            self.assertEqual(status["people"]["Missing"]["status"], "unknown")
            self.assertIn("offline", status["people"]["Missing"]["error"])
            self.assertEqual(status["people"]["Person"]["status"], "alive")
            self.assertEqual(status["version"], 1)

    def test_bad_year_data_invalidates_previous_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            years = root / "data" / "years"
            years.mkdir(parents=True)
            (years / "2027.json").write_text("{", encoding="utf-8")
            researcher.write_status(root / "work", {"Old result": {"status": "dead"}})

            with self.assertRaises(json.JSONDecodeError):
                researcher.research_once(root / "data", root / "work")

            status = json.loads((root / "work" / researcher.STATUS_FILE).read_text())
            self.assertEqual(status["people"], {})
            self.assertIn("Could not read year data", status["error"])


if __name__ == "__main__":
    unittest.main()

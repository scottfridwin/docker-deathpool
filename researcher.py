import argparse
import json
import logging
import os
import re
import tempfile
import time
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from research_common import STATUS_FILE, STATUS_VERSION, wikipedia_title

LOGGER = logging.getLogger("researcher")
USER_AGENT = (
    "DeathPoolResearcher/1.0 (https://github.com/scottfridwin/docker-deathpool)"
)
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
GREGORIAN = "http://www.wikidata.org/entity/Q1985727"


def api_get(url, params):
    query = urlencode({**params, "format": "json", "maxlag": 5})
    request = Request(f"{url}?{query}", headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=20) as response:
        result = json.load(response)
    if "error" in result:
        raise ValueError(f"Wikimedia API error: {result['error']}")
    return result


def selected_values(statements):
    active = [
        statement for statement in statements if statement.get("rank") != "deprecated"
    ]
    preferred = [
        statement for statement in active if statement.get("rank") == "preferred"
    ]
    return [
        statement.get("mainsnak", {}).get("datavalue", {}).get("value")
        for statement in (preferred or active)
        if statement.get("mainsnak", {}).get("snaktype") == "value"
    ]


def claim_date(statements):
    dates = []
    for value in selected_values(statements):
        if not isinstance(value, dict) or value.get("calendarmodel") != GREGORIAN:
            continue
        match = re.fullmatch(
            r"\+(\d{4})-(\d{2})-(\d{2})T00:00:00Z", value.get("time", "")
        )
        if not match or value.get("precision", 0) < 9:
            continue
        year, month, day = map(int, match.groups())
        if not 1 <= year <= 9999:
            continue
        exact = None
        if value["precision"] >= 11:
            try:
                exact = date(year, month, day).isoformat()
            except ValueError:
                continue
        dates.append((year, exact))
    years = {year for year, _ in dates}
    if len(years) != 1:
        return None, None
    exact_dates = {exact for _, exact in dates}
    return years.pop(), exact_dates.pop() if len(exact_dates) == 1 else None


def research_title(title):
    wiki = api_get(
        WIKIPEDIA_API,
        {
            "action": "query",
            "titles": title,
            "redirects": 1,
            "prop": "pageprops|categories",
            "clcategories": "Category:Living people",
            "formatversion": 2,
        },
    )
    pages = wiki["query"]["pages"]
    if len(pages) != 1 or "missing" in pages[0]:
        raise ValueError("Wikipedia page not found")
    page = pages[0]
    item_id = page.get("pageprops", {}).get("wikibase_item")
    if not isinstance(item_id, str) or not re.fullmatch(r"Q[1-9]\d*", item_id):
        raise ValueError("Wikipedia page has no Wikidata item")
    wikidata = api_get(
        WIKIDATA_API,
        {"action": "wbgetentities", "ids": item_id, "props": "claims"},
    )
    claims = wikidata["entities"][item_id]["claims"]
    if not any(
        isinstance(value, dict) and value.get("id") == "Q5"
        for value in selected_values(claims.get("P31", []))
    ):
        raise ValueError("Wikidata item is not identified as a human")

    _, birth_date = claim_date(claims.get("P569", []))
    death_claims = claims.get("P570", [])
    death_year, death_date = claim_date(death_claims)
    living = any(
        category.get("title") == "Category:Living people"
        for category in page.get("categories", [])
    )
    if death_year is not None:
        status = "dead"
    elif not death_claims and living:
        status = "alive"
    else:
        status = "unknown"
    return {
        "status": status,
        "birth_date": birth_date,
        "death_date": death_date,
        "death_year": death_year,
        "wikipedia_title": page["title"],
        "wikipedia_url": "https://en.wikipedia.org/wiki/"
        + quote(page["title"].replace(" ", "_"), safe="()_"),
        "wikidata_id": item_id,
    }


def selected_titles(data_dir):
    years_dir = data_dir / "years"
    if not years_dir.is_dir():
        raise ValueError(f"Year directory does not exist: {years_dir}")
    titles = set()
    for year_file in sorted(years_dir.glob("*.json")):
        with year_file.open(encoding="utf-8") as handle:
            data = json.load(handle)
        picks = data.get("picks")
        if picks is None:
            picks = [
                pick
                for participant in data.get("participants", [])
                for pick in participant.get("picks", [])
            ]
        for pick in [*picks, *data.get("socials", [])]:
            titles.add(wikipedia_title(pick))
    return sorted(titles)


def write_status(work_dir, people, error=None):
    work_dir.mkdir(parents=True, exist_ok=True)
    status = {
        "version": STATUS_VERSION,
        "updated_at": datetime.now(UTC).isoformat(),
        "people": people,
    }
    if error is not None:
        status["error"] = error
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=work_dir, delete=False
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(status, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary_path, work_dir / STATUS_FILE)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def research_once(data_dir, work_dir):
    try:
        titles = selected_titles(data_dir)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        write_status(work_dir, {}, error=f"Could not read year data: {exc}")
        raise
    people = {}
    for index, title in enumerate(titles):
        if index:
            time.sleep(1)
        try:
            people[title] = research_title(title)
        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:
            LOGGER.warning("Could not research %r: %s", title, exc)
            people[title] = {"status": "unknown", "error": str(exc)}
    write_status(work_dir, people)
    LOGGER.info("Updated status for %d Wikipedia titles", len(people))


def main():
    parser = argparse.ArgumentParser(description="Research death-pool picks")
    parser.add_argument("--once", action="store_true", help="Run one update and exit")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    interval = int(os.environ.get("RESEARCH_INTERVAL_SECONDS", "3600"))
    if interval <= 0:
        raise ValueError("RESEARCH_INTERVAL_SECONDS must be a positive integer")
    data_dir = Path(os.environ.get("DATA_DIR", "/app/data"))
    work_dir = Path(os.environ.get("WORK_DIR", "/work"))
    while True:
        try:
            research_once(data_dir, work_dir)
        except (OSError, ValueError, KeyError, TypeError):
            LOGGER.exception("Research update failed")
            if args.once:
                raise
        if args.once:
            return
        time.sleep(interval)


if __name__ == "__main__":
    main()

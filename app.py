import json
import os
from datetime import date
from pathlib import Path

from flask import Flask, abort, render_template

from research_common import STATUS_FILE, STATUS_VERSION, wikipedia_title

app = Flask(__name__)
DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))
WORK_DIR = Path(os.environ.get("WORK_DIR", "/work"))


def load_year(year):
    year_file = DATA_DIR / "years" / f"{year}.json"
    if not year_file.is_file():
        abort(404)

    with year_file.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if str(data.get("year")) != str(year):
        abort(404)
    return data


def available_years():
    years_dir = DATA_DIR / "years"
    if not years_dir.is_dir():
        return []
    years = []
    for year_file in years_dir.glob("*.json"):
        try:
            years.append(int(year_file.stem))
        except ValueError:
            continue
    return sorted(years, reverse=True)


def load_research():
    status_file = WORK_DIR / STATUS_FILE
    try:
        with status_file.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return {}, None, None
    if data.get("version") != STATUS_VERSION or not isinstance(
        data.get("people"), dict
    ):
        raise ValueError(f"Invalid research status file: {status_file}")
    return data["people"], data.get("updated_at"), data.get("error")


def researched_pick(pick, people, year):
    record = people.get(wikipedia_title(pick))
    if record is None:
        record = {"status": "unknown"}
    if not isinstance(record, dict) or record.get("status") not in (
        "alive",
        "dead",
        "unknown",
    ):
        raise ValueError(f"Invalid research status for {wikipedia_title(pick)!r}")
    status = record["status"]
    death_year = record.get("death_year")
    if status == "dead" and (
        isinstance(death_year, bool) or not isinstance(death_year, int)
    ):
        raise ValueError(f"Missing death year for {wikipedia_title(pick)!r}")
    scored = status == "dead" and death_year == year
    yuc = 0
    if scored and record.get("birth_date") and record.get("death_date"):
        born = date.fromisoformat(record["birth_date"])
        died = date.fromisoformat(record["death_date"])
        if died.year != death_year or born > died:
            raise ValueError(f"Invalid research dates for {wikipedia_title(pick)!r}")
        age = died.year - born.year - ((died.month, died.day) < (born.month, born.day))
        yuc = 100 - age
    return {
        **pick,
        "character": pick.get("selection", pick.get("character", "")),
        "status": status,
        "death_year": death_year,
        "scored": scored,
        "yuc": yuc,
    }


@app.route("/")
def index():
    return render_template("index.html", years=available_years())


@app.route("/year/<int:year>")
def year_page(year):
    data = load_year(year)
    people, researched_at, research_error = load_research()
    draft_picks = data.get("picks")
    if draft_picks is not None:
        draft_picks = [researched_pick(pick, people, year) for pick in draft_picks]
    social_picks = []
    for pick in data.get("socials", []):
        value = pick.get("value")
        if isinstance(value, bool) or not (
            isinstance(value, int) or isinstance(value, str) and value.isdecimal()
        ):
            raise ValueError("Social pick value must be a non-negative integer")
        value = int(value)
        if value < 0:
            raise ValueError("Social pick value must be a non-negative integer")
        social_picks.append({**researched_pick(pick, people, year), "value": value})
    social_score = sum(pick["value"] for pick in social_picks if pick["scored"])
    participants = []
    if draft_picks is not None:
        known_players = []
        for pick in draft_picks:
            player = pick.get("player")
            if player not in known_players:
                known_players.append(player)
        for player in known_players:
            player_picks = [
                pick for pick in draft_picks if pick.get("player") == player
            ]
            player_picks.sort(key=lambda pick: pick["position"] or 0)
            participants.append(
                {
                    "name": player,
                    "score": social_score
                    + sum(1 for pick in player_picks if pick["scored"]),
                    "yuc": sum(pick["yuc"] for pick in player_picks),
                    "picks": player_picks,
                }
            )
    else:
        for participant in data.get("participants", []):
            picks = [
                researched_pick(pick, people, year)
                for pick in participant.get("picks", [])
            ]
            participants.append(
                {
                    **participant,
                    "score": social_score + sum(1 for pick in picks if pick["scored"]),
                    "yuc": sum(pick["yuc"] for pick in picks),
                    "picks": picks,
                }
            )
    participants.sort(
        key=lambda participant: (
            -participant["score"],
            -participant["yuc"],
            participant["name"].lower(),
        )
    )
    for index, participant in enumerate(participants):
        if index == 0 or (participant["score"], participant["yuc"]) != (
            participants[index - 1]["score"],
            participants[index - 1]["yuc"],
        ):
            rank = index + 1
        participant["rank"] = rank
    return render_template(
        "year.html",
        data=data,
        draft_picks=draft_picks,
        participants=participants,
        social_picks=social_picks,
        researched_at=researched_at,
        research_error=research_error,
        years=available_years(),
    )


@app.route("/about")
def about():
    return render_template("about.html", years=available_years())


@app.route("/health")
def health():
    return {"status": "ok"}

import json
import os
from pathlib import Path

from flask import Flask, abort, render_template

app = Flask(__name__)
DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))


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


@app.route("/")
def index():
    return render_template("index.html", years=available_years())


@app.route("/year/<int:year>")
def year_page(year):
    data = load_year(year)
    draft_picks = data.get("picks")
    participants = []
    if draft_picks is not None:
        player_names = data.get("players", [])
        known_players = list(dict.fromkeys(player_names))
        for pick in draft_picks:
            player = pick.get("player")
            if player not in known_players:
                known_players.append(player)
        for player in known_players:
            player_picks = [
                {
                    "character": pick.get("selection", ""),
                    "series": pick.get("series"),
                    "dead": pick.get("dead") is True,
                    "notes": pick.get("notes"),
                    "position": pick.get("position"),
                }
                for pick in draft_picks
                if pick.get("player") == player
            ]
            player_picks.sort(key=lambda pick: pick["position"] or 0)
            participants.append(
                {
                    "name": player,
                    "score": sum(1 for pick in player_picks if pick["dead"]),
                    "picks": player_picks,
                }
            )
    else:
        for participant in data.get("participants", []):
            picks = participant.get("picks", [])
            participants.append(
                {
                    **participant,
                    "score": sum(1 for pick in picks if pick.get("dead") is True),
                    "picks": picks,
                }
            )
    participants.sort(
        key=lambda participant: (-participant["score"], participant["name"].lower())
    )
    return render_template(
        "year.html",
        data=data,
        participants=participants,
        years=available_years(),
    )


@app.route("/about")
def about():
    return render_template("about.html", years=available_years())


@app.route("/health")
def health():
    return {"status": "ok"}

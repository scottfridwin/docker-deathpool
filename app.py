import json
from pathlib import Path

from flask import Flask, abort, render_template

app = Flask(__name__)
DATA_DIR = Path(app.config.setdefault("DATA_DIR", "/app/data"))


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
    participants = []
    for participant in data.get("participants", []):
        picks = participant.get("picks", [])
        score = sum(1 for pick in picks if pick.get("dead") is True)
        participants.append(
            {
                **participant,
                "score": score,
                "picks": sorted(
                    picks,
                    key=lambda pick: (
                        0 if pick.get("dead") is True else 1,
                        str(pick.get("character", "")).lower(),
                    ),
                ),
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

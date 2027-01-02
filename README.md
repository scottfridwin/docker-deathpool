# Docker Death Pool

[![Build](https://img.shields.io/github/actions/workflow/status/scottfridwin/docker-deathpool/build.yml?branch=main&label=build)](https://github.com/scottfridwin/docker-deathpool/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/scottfridwin/docker-deathpool/releases/latest)](https://github.com/scottfridwin/docker-deathpool/releases/latest)
[![Image](https://img.shields.io/badge/image-ghcr.io-blue?logo=docker)](https://github.com/scottfridwin/docker-deathpool/pkgs/container/deathpool)
[![License](https://img.shields.io/github/license/scottfridwin/docker-deathpool)](LICENSE)

A containerized results site for an annual death pool. An HTML/CSS Flask app
reads yearly drafts, while a separate researcher checks Wikipedia and Wikidata
and writes regenerable status data.

> [!NOTE]
> **AI disclosure:** This project is built and maintained with substantial help from AI coding assistants (GitHub Copilot). Review the code and test it in your own environment before relying on it.

## Features

- One sub-page per year under `/year/<year>`
- JSON-controlled data
- Automatic Wikipedia research, per-player scores, and YUC-ranked leaderboard
- Tacky early-internet styling
- No login or user database; run behind Authentik or another authenticating proxy
- Multi-architecture `amd64`/`arm64` images, health check, and non-root execution

## Quick start

```sh
docker compose -f docker-compose.example.yml up -d
```

Open `http://localhost:8080`. The example runs the app and researcher, mounts
`./data` read-only in both, and shares a named work volume. Both images run as
UID/GID 1000. If using a bind-mounted work directory, make it writable by
UID/GID 1000; the app only needs read access. The researcher needs outbound HTTPS.

## Add a year

Create `data/years/2027.json` using the example below:

```json
{
  "year": 2027,
  "title": "The 2027 Death Pool",
  "status": "In progress",
  "summary": "Optional page summary.",
  "draft_date": "2026-12-31",
  "picks": [
    {
      "position": 1,
      "player": "P1",
      "selection": "John Doe",
      "wikipedia_title": "John Doe (actor)"
    },
    {
      "position": 2,
      "player": "P2",
      "selection": "Jane Doe"
    }
  ],
  "socials": [
    {
      "selection": "Social Pick",
      "value": 2
    }
  ]
}
```

Players are derived from `picks`. The researcher uses each selection as an exact
English Wikipedia page title; `wikipedia_title` is optional and disambiguates a
name or points to a different title. Redirects are followed. Choose titles
carefully: the researcher cannot determine whether a valid page is the intended
person. It also checks `socials`. Social values must be non-negative integers
(numbers or digit strings).

The researcher looks up the page's human Wikidata item and its birth and death
dates. A death scores only in the pool's calendar year: one point for an
individual pick, or the social pick's value for every player. Individual YUC
is `100 - age at death`, summed per player; higher YUC wins a score tie.
Social picks do not contribute YUC. If either exact date is unavailable, the
death still scores when its year is known, but contributes zero YUC. Equal
score and YUC share a rank.

Missing pages, ambiguous or non-human items, incomplete death information, and
lookup errors are shown as unknown and do not score. A person is shown as alive
only when their page is in Wikipedia's Living people category and there is no
death claim. Existing manual `dead` fields are ignored. Review results against
their sources before relying on them.

The researcher writes `/work/celebrity-status.json` atomically, on startup and
then after waiting `RESEARCH_INTERVAL_SECONDS` (default `3600`) between runs.
The app reads it on each request. A failed individual lookup is recorded as
unknown. If the year files cannot be read, the researcher records an update
error and clears the results so selections become unknown. If it cannot write
the work file, the previous file remains; check the displayed update time and
researcher logs for stale results or errors.
The work file can be deleted and regenerated on the next run. Changes to year
files appear immediately, but new or changed selections remain unknown until
the next research run. For a one-off refresh, run
`docker compose -f docker-compose.example.yml run --rm researcher python researcher.py --once`
when the scheduled researcher is stopped; do not run two researchers against
the same work directory.

Both `DATA_DIR` (default `/app/data`) and `WORK_DIR` (default `/work`) can be
overridden in either container. Ensure both containers point to the same year
data and work volume.

## Endpoints

| Method and path    | Purpose                      |
| ------------------ | ---------------------------- |
| `GET /`            | Year list                    |
| `GET /year/<year>` | Draft and results for a year |
| `GET /about`       | Rules and JSON format        |
| `GET /health`      | Health check                 |

## Security

See [SECURITY.md](SECURITY.md).

## Development

See [docs/development.md](docs/development.md).

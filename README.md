# Docker Death Pool

[![Build](https://img.shields.io/github/actions/workflow/status/scottfridwin/docker-deathpool/build.yml?branch=main&label=build)](https://github.com/scottfridwin/docker-deathpool/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/scottfridwin/docker-deathpool/releases/latest)](https://github.com/scottfridwin/docker-deathpool/releases/latest)
[![Image](https://img.shields.io/badge/image-ghcr.io-blue?logo=docker)](https://github.com/scottfridwin/docker-deathpool/pkgs/container/deathpool)
[![License](https://img.shields.io/github/license/scottfridwin/docker-deathpool)](LICENSE)

A static, containerized results site for an annual fictional-character death pool. The intentionally low-effort 1999-style interface is supplied by an HTML/CSS Flask app, with yearly drafts and outcomes stored in JSON files.

> [!NOTE]
> **AI disclosure:** This project is built and maintained with substantial help from AI coding assistants (GitHub Copilot). Review the code and test it in your own environment before relying on it.

## Features

- One sub-page per year under `/year/<year>`
- JSON-controlled players, character picks, outcomes, notes, and summaries
- Automatic per-player scores and ranked leaderboard
- Tacky early-internet styling
- No login or user database; run behind Authentik or another authenticating proxy
- Multi-architecture `amd64`/`arm64` images, health check, and non-root execution

## Quick start

```yaml
services:
  deathpool:
    image: ghcr.io/scottfridwin/deathpool:1
    container_name: deathpool
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "8080:8080"
    restart: unless-stopped
```

Open `http://localhost:8080`.

## Add a year

Create `data/years/2027.json` using the example below:

```json
{
  "year": 2027,
  "title": "The 2027 Fictional Character Death Pool",
  "status": "In progress",
  "summary": "Optional page summary.",
  "participants": [
    {
      "name": "Player Name",
      "picks": [
        {
          "character": "Character Name",
          "series": "Series Name",
          "dead": false,
          "notes": "Optional note"
        }
      ]
    }
  ]
}
```

Set `dead` to `true` when a character dies. The app automatically gives that player one point. Refresh the site to see the update; no build or restart is required for source-tree JSON changes.

To keep custom data when deploying the container, mount the data directory:

```yaml
volumes:
  - /path/to/deathpool-data:/app/data:ro
```

## Endpoints

| Method and path | Purpose |
| --- | --- |
| `GET /` | Year list |
| `GET /year/<year>` | Draft and results for a year |
| `GET /about` | Rules and JSON format |
| `GET /health` | Health check |

## Security

See [SECURITY.md](SECURITY.md).

## Development

See [docs/development.md](docs/development.md).

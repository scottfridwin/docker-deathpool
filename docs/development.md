# Development

Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
make test
make lint
make run
```

The app reads JSON files from `DATA_DIR/years/` and
`WORK_DIR/celebrity-status.json` on every request. To run the researcher once
locally, with outbound HTTPS:

```bash
DATA_DIR="$PWD/data" WORK_DIR="$PWD/work" .venv/bin/python researcher.py --once
```

Set the same `DATA_DIR` and `WORK_DIR` for the web app. Without a status file,
selections are unknown and do not score. The work directory is regenerable and
ignored by git. Do not run multiple researchers against the same directory.

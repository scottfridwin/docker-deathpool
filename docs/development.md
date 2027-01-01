# Development

Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
make test
make lint
make run
```

The app reads JSON files from `data/years/` on every request. There is no build or database setup.

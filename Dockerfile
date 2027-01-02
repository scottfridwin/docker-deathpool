FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall --yes pip

COPY app.py wsgi.py research_common.py ./
COPY data/ data/
COPY static/ static/
COPY templates/ templates/

RUN addgroup -S -g 1000 deathpool && adduser -S -D -H -u 1000 -G deathpool deathpool \
    && mkdir /work && chown 1000:1000 /work
USER 1000:1000

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4)"]

CMD ["waitress-serve", "--port=8080", "wsgi:app"]

FROM runtime AS test
COPY researcher.py ./
COPY tests/ tests/
RUN python -m unittest discover -s tests -v

FROM runtime

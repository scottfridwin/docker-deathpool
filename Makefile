.PHONY: build test lint run clean

build:
	docker build -t deathpool:dev .

test:
	python3 -m unittest discover -s tests -v

lint:
	python3 -m ruff check .
	python3 -m ruff format --check .

run:
	docker compose -f docker-compose.example.yml up --build

clean:
	docker compose -f docker-compose.example.yml down

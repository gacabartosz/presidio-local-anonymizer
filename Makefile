.PHONY: build run stop dev test lint logs shell update-check install

build:
	docker compose build

run:
	docker compose up -d

stop:
	docker compose down

dev:
	cd backend && python -m flask --app app:create_app run --host 127.0.0.1 --port 4222 --reload

test:
	pytest tests/ -v --cov=backend

lint:
	ruff check backend/ tests/

logs:
	docker compose logs -f anonymizer

shell:
	docker compose exec anonymizer /bin/bash

update-check:
	python backend/scripts/check_updates.py

install:
	pip install -e ".[all]"
	python -m spacy download pl_core_news_md
	python -m spacy download en_core_web_lg

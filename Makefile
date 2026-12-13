.PHONY: setup test lint eval docker-up
setup:
	python -m pip install -r requirements-dev.txt
	python -m pip install -e .
	cd frontend && npm ci
test:
	python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q
	cd frontend && npm test
lint:
	python -m ruff check .
	python -m mypy backend/app
eval:
	python eval.py
docker-up:
	docker compose up -d --build --wait

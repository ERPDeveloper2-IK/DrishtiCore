.PHONY: install run test schema lint

install:
	pip install -r requirements.txt

run:
	uvicorn app.main:app --reload --port 8000

test:
	pytest -q

schema:
	python -m scripts.introspect_schema

lint:
	ruff check app tests scripts
	black --check app tests scripts

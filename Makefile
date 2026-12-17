.PHONY: test eval build docker-up

test:
	cd backend && pytest -v

eval:
	python scripts/eval_rag.py

build:
	cd frontend && npm run build

docker-up:
	docker compose up --build

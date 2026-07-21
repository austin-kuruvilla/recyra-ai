.PHONY: backend frontend test eval

backend:
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && ../.venv311/bin/pytest -q

eval:
	cd backend && PYTHONPATH=. ../.venv311/bin/python -m evals.run

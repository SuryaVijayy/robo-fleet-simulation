.PHONY: setup verify api ui browser
setup:
	cd backend && python3.12 -m venv .venv && .venv/bin/python -m pip install -r requirements.lock -e '.[test]'
	cd frontend && npm ci
verify:
	cd backend && .venv/bin/python -m pip check && .venv/bin/python -m pytest -q
	cd frontend && npm run build && node --experimental-strip-types --test tests/*.mjs
api:
	cd backend && .venv/bin/python -m uvicorn warehouse.api:app --host 127.0.0.1 --port 8000
ui:
	cd frontend && npm run dev -- --host 127.0.0.1 --strictPort
browser:
	cd frontend && node tests/browser.cjs

.PHONY: install run test cov lint audit deploy-check up down logs

install:        ## install dependencies + dev tools
	pip install -r requirements.txt ruff coverage bandit pip-audit

run:            ## development server
	python manage.py runserver

test:           ## run the API test suite
	python manage.py test

cov:            ## tests + coverage report (fails under 90%)
	coverage run manage.py test && coverage report --fail-under=90

lint:           ## ruff
	ruff check .

audit:          ## static security scan + dependency vulnerabilities
	bandit -q -r accounts properties inquiries favorites core -x "*/tests.py,*/migrations/*,core/testing.py"
	pip-audit -r requirements.txt

deploy-check:   ## Django production checklist
	DEBUG=False SECRET_KEY=$$(python -c "import secrets;print(secrets.token_urlsafe(60))") ALLOWED_HOSTS=example.com BEHIND_PROXY=True python manage.py check --deploy --fail-level WARNING

up:             ## API + PostgreSQL + Redis + Prometheus + Grafana (needs .env)
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f web

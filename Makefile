# Raccourcis (Linux, macOS, Git Bash). Sous PowerShell, voir docs/05-aide-memoire.md.
IMAGE ?= meetroom
VERSION ?= dev

.PHONY: install lint test check build run up down swarm-init stack-deploy stack-rm

install:
	pip install -r requirements-dev.txt

lint:
	ruff check .
	ruff format --check .

test:
	pytest --cov=app

check: lint test

build:
	docker build -t $(IMAGE):$(VERSION) --build-arg APP_VERSION=$(VERSION) .

run: build
	docker run --rm -p 8000:8000 $(IMAGE):$(VERSION)

up:
	docker compose up -d --build

down:
	docker compose down

swarm-init:
	docker swarm init
	docker secret create db_password secrets/db_password.txt

stack-deploy:
	docker stack deploy -c docker-stack.yml meetroom

stack-rm:
	docker stack rm meetroom

install:
	pip install -r requirements.txt && pip install -e .
test:
	pytest -q
run:
	python -m aep_orchestrator.main
docker:
	docker build -t aep-agent-orchestrator:dev .

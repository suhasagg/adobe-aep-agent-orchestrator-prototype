FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -r requirements.txt && pip install -e .
EXPOSE 8080
USER 65532:65532
CMD ["python","-m","aep_orchestrator.main"]

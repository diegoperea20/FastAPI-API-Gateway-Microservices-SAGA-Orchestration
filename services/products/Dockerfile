FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install uv && uv sync --no-dev

COPY . .

EXPOSE 8002

CMD ["uv", "run", "uvicorn", "services.products.app.main:app", "--host", "0.0.0.0", "--port", "8002"]

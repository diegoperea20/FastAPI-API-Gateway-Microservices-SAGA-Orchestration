FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install uv && uv sync --no-dev

COPY . .

EXPOSE 8003

CMD ["uv", "run", "uvicorn", "services.orders.app.main:app", "--host", "0.0.0.0", "--port", "8003"]

FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/ ./data/
COPY tests/ ./tests/
COPY scripts/ ./scripts/
COPY app.py ./
COPY .streamlit/ ./.streamlit/

CMD ["python", "-m", "voxguard.cli", "--input", "data/samples/sample_calls.json", "--output-dir", "reports"]

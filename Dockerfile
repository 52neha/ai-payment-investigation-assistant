FROM python:3.13-slim

WORKDIR /app

RUN pip install --no-cache-dir "pandas>=2.2,<3" "fastapi[standard]" sentence-transformers "psycopg[binary]" pgvector python-dotenv "langgraph>=0.2,<2"

COPY src/ /app/src/
COPY data/synthetic/ /app/data/synthetic/
COPY data/procedures/ /app/data/procedures/

ENV PYTHONPATH=/app/src
EXPOSE 8000
CMD ["uvicorn", "payment_investigator.api:app", "--host", "0.0.0.0", "--port", "8000"]

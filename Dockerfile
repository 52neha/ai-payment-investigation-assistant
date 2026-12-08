FROM python:3.13-slim

WORKDIR /app

RUN pip install --no-cache-dir "pandas>=2.2,<3"

COPY src/ /app/src/
COPY data/synthetic/ /app/data/synthetic/

ENV PYTHONPATH=/app/src
CMD ["python", "-m", "payment_investigator.analyze_data"]

# AI Payment Investigation Assistant

A local portfolio project that analyzes **synthetic** payment transactions, detects failure patterns, retrieves operational procedures, and drafts evidence-based investigation summaries for analyst review.

## Project goals

- Explain transaction failures using traceable transaction evidence.
- Identify patterns such as repeated declines, timeouts, duplicate attempts, and processor outages.
- Retrieve relevant operational procedures and cite the source passages.
- Clearly state uncertainty and missing evidence; never invent transaction facts.
- Keep a human analyst in control. This prototype does not initiate, reverse, or modify payments.

## Planned stack

Python, FastAPI, PostgreSQL with pgvector, LangGraph, Azure OpenAI, Docker Compose, and MLflow. Add components incrementally as the project milestones introduce them.

## Day 1 scope

The first version will accept synthetic records, investigate a selected case, and return a structured report containing observed facts, detected patterns, relevant procedure citations, a likely explanation with confidence/uncertainty, and suggested next steps. No real payment credentials, card data, or customer data will be used.

## Initial milestones

1. Define schemas and generate synthetic data.
2. Query transactions and detect patterns.
3. Index and retrieve operational procedures.
4. Build an evidence-grounded investigation workflow and API.
5. Add access controls, evaluation, tracing, and a reproducible local demo.

## Local setup

Python 3.11 or newer is recommended. On Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Dependencies will be added as each project milestone needs them.

## Data and safety

All example transactions and procedures are synthetic. Treat model output as an analyst aid, not a payment decision or financial instruction. Do not add secrets to Git; use environment variables for service credentials when integrations are introduced.

## Start the local database

Copy `.env.example` to `.env`, then start PostgreSQL with Docker Compose:

```powershell
Copy-Item .env.example .env
 docker compose up -d postgres
```

The first startup runs `migrations/001_initial_schema.sql` and creates the tables. The local port defaults to `5433` to avoid colliding with another PostgreSQL service. The password in `.env.example` is only for local development; do not use it for a deployed database.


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


## Analyze transaction failures with SQL

Once the database is running and the synthetic CSV has been generated, import the CSV once:

```powershell
docker compose up -d postgres
docker compose exec -T postgres psql -U payment_app -d payment_investigator -c "\copy transactions FROM '/seed/transactions.csv' WITH (FORMAT csv, HEADER true)"
docker compose exec postgres psql -U payment_app -d payment_investigator -f /scripts/day6_failure_analysis.sql
```

The first query returns overall failure rates by processor. The remaining queries group failures by error code and payment method and inspect retries. Import the same CSV only once; repeated imports hit the transaction primary key.

## Run the analysis app in Docker

The current app container runs the Day 4 CSV analysis command. FastAPI will replace this command when the API is added later.

```powershell
docker compose build app
docker compose run --rm app
```

`docker compose run` starts the healthy PostgreSQL dependency and runs the analysis container for this command. The CSV is copied into the image during build, so regenerate it and rebuild the image if the source data changes.

## Explore transactions through the API

Install the API dependencies in the active virtual environment, then start the development server:

```powershell
python -m pip install "fastapi[standard]"
$env:PYTHONPATH = "$PWD\src"
python -m uvicorn payment_investigator.api:app --reload
```

Open <http://127.0.0.1:8000/docs> for interactive API documentation. The API provides `/health`, `GET /transactions` (optional `status`, `processor`, and `limit` filters), `GET /transactions/{transaction_id}`, and `POST /transactions/reload`. The first version loads the synthetic CSV into memory at startup.

To run it in Docker instead, rebuild and start the app and database services:

```powershell
docker compose up --build
```

## Draft an investigation through the API

`POST /investigations` accepts one to 50 transaction IDs and creates an in-memory draft with facts read directly from those transaction records. Duplicate IDs and malformed requests return validation errors; unknown transaction IDs return 404. `GET /investigations/{investigation_id}` retrieves a draft while the API process is running. These drafts are not persisted yet, and no root cause is inferred at this stage.

Example request in PowerShell:

```powershell
$body = @{ transaction_ids = @("txn_synth_001", "txn_synth_007") } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/investigations" -ContentType "application/json" -Body $body
```

Use `/docs` to inspect request schemas and try invalid or missing IDs to see the API errors.


## Detect payment failure patterns

Day 10 adds deterministic checks for repeated attempts sharing a synthetic payment reference, possible duplicate successes, and processor/error bursts within a 15-minute window. Findings are review candidates, not confirmed duplicate charges or root causes. The generator now creates 43 rows, including one retry sequence, one possible duplicate-success pair, and a timeout burst.

Regenerate the CSV, then restart the local API so it reloads the records:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m payment_investigator.generate_data
```

The database migration adds the optional payment reference. For a new Docker volume it runs at initialization; if your PostgreSQL volume already exists, apply it once with:

```powershell
docker compose exec -T postgres psql -U payment_app -d payment_investigator -f /docker-entrypoint-initdb.d/002_payment_reference.sql
```


## Search synthetic operational procedures

Day 11 adds four synthetic runbooks and an in-memory TF-IDF vector search. This local baseline uses sparse word vectors and cosine similarity; it is useful for learning ranking but is not a semantic embedding model.

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m payment_investigator.retrieval processor timeout spike
python -m payment_investigator.retrieval duplicate successful payment --top-k 2
```

Each result includes a procedure ID, title, source file, similarity score, and text to support later citations. Azure OpenAI embeddings can replace this lexical baseline after you have credentials configured.

## Store local embeddings in pgvector

Day 12 uses the `sentence-transformers/all-MiniLM-L6-v2` model locally to embed synthetic procedure chunks and store them in PostgreSQL with pgvector. The model produces 384-dimensional vectors; the database orders matches by cosine distance. The model files download from Hugging Face on first use and run on CPU. No Azure credentials or API charges are needed.

1. Start the pgvector-enabled database. If this project already has a `.env`, keep it and add `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`; do not overwrite it. Otherwise copy the example:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d postgres
```

2. For an existing database, apply the migrations if they have not run. Migration 004 resets only derived embedding vectors so they can be rebuilt at 384 dimensions:

```powershell
docker compose exec -T postgres psql -U payment_app -d payment_investigator -f /docker-entrypoint-initdb.d/003_procedure_embeddings.sql
docker compose exec -T postgres psql -U payment_app -d payment_investigator -f /docker-entrypoint-initdb.d/004_local_embedding_dimensions.sql
```

A fresh volume runs migrations 001–004 on first initialization.

3. Install dependencies, create the embeddings, and search:

```powershell
python -m pip install -e .
$env:PYTHONPATH = "$PWD\src"
python -m payment_investigator.vector_store ingest
python -m payment_investigator.vector_store search processor timeout spike
```

The first run downloads the local model. Later runs use the cached model. Keep `.env` out of Git.


## Generate a cited investigation summary

After the local procedure chunks have been embedded in pgvector, create an investigation with `POST /investigations`, then request a retrieval-augmented evidence summary with `POST /investigations/{investigation_id}/answer`.

Example request body:

```json
{
  "question": "What should we check for this processor timeout burst?",
  "top_k": 3
}
```

The response cites transaction IDs as `[T:transaction_id]` and retrieved runbook chunks as `[P:procedure_id/chunk_id; source: file]`. This version composes the answer deterministically from source records and procedure text. It does not claim a confirmed root cause or call an LLM; the structure is ready for a model-backed generator later.

## Compare procedure retrieval strategies

Day 14 compares the local TF-IDF lexical baseline, pgvector semantic search, and hybrid search using reciprocal rank fusion (RRF). RRF combines rankings without comparing the raw score scales from the two retrieval methods.

After PostgreSQL is running, dependencies are installed, and procedures have been embedded, run:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m payment_investigator.compare_search processor timeout spike
python -m payment_investigator.compare_search duplicate successful payment --top-k 2
```

Compare which procedure appears near the top for each method. Lexical TF-IDF tends to favor shared terms; semantic search uses local sentence embeddings; RRF can prioritize procedures that rank well in both lists. Scores are relative to each method and are not calibrated confidence values.

## Orchestrate an investigation with LangGraph

Day 15 adds a deterministic LangGraph workflow with four steps: validate and load the requested transactions, detect configured patterns, retrieve runbooks with hybrid search, then compose a cited evidence summary. It uses no LLM and needs no Azure credentials. The hybrid retrieval stage still needs PostgreSQL/pgvector populated with local procedure embeddings.

Install the new dependency and start the API:

```powershell
python -m pip install -e .
$env:PYTHONPATH = "$PWD\src"
uvicorn payment_investigator.api:app --reload
```

Send a workflow request from another PowerShell window:

```powershell
$body = @{
  transaction_ids = @("txn_synth_timeout_01", "txn_synth_timeout_02", "txn_synth_timeout_03")
  question = "What should we check for this processor timeout burst?"
  top_k = 3
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/investigations/workflow `
  -ContentType "application/json" `
  -Body $body
```

The response includes an investigation ID, transaction citations (`[T:...]`), and runbook citations (`[P:...]`). Fetch the saved investigation through `GET /investigations/{investigation_id}`. Workflow `retrieval_score` is an RRF ranking score, not a probability or confidence estimate. Missing transaction IDs return 404; unavailable procedure retrieval returns 503 with setup guidance.


## Day 16: Retrieval Evaluation

Evaluate lexical, semantic, and hybrid procedure retrieval
using labeled synthetic queries.

Run:

    python -m payment_investigator.evaluate_search

Metrics:
- Precision@k
- Recall@k
- Average retrieval latency

The initial dataset contains three example queries.

## Day 18: Investigation Dashboard

The Streamlit investigation dashboard lets users select synthetic
payment failures and run the LangGraph investigation workflow.

It displays:
- Failed transactions
- Investigation summaries
- Transaction citations
- Retrieved procedure guidance

Run FastAPI and then launch:

    python -m streamlit run investigation_dashboard.py


## Investigation review metrics

The review metrics dashboard shows saved investigations by status, average time
from creation to closure, and daily creation counts for the last 30 days in UTC.

With PostgreSQL and FastAPI running, launch it in another terminal.

    python -m streamlit run review_metrics_dashboard.py


## Processor performance dashboard

This dashboard summarizes the synthetic transaction dataset by processor.
It displays transaction status counts, failure rates, daily failures, and
failure codes.

With FastAPI running, launch it with:

    python -m streamlit run processor_performance_dashboard.py


## Export an investigation report

Open a saved investigation in the dashboard and use Download JSON or
Download CSV to save the report, answer, citations, and review details.


## Filter transactions before investigating

The investigation dashboard can filter failed transactions by processor,
error code, and date range. Choose from the matching records before starting
an investigation. Only selected matching transaction IDs are sent to the
investigation workflow.


## Filter investigation history

The history view can filter saved reports by review status and creation date.
The table shows matching investigation IDs, timestamps, and summaries.


## Replay a saved investigation

Open a saved investigation and enter a new question under Replay with a new
question. The app reuses its transaction IDs and saves the replay as a new
investigation.


## Run the API and dashboard with Docker Compose

Build and start PostgreSQL, FastAPI, and the Streamlit investigation dashboard:

    docker compose up --build -d

Open the dashboard at http://localhost:8501 and the FastAPI docs at
http://localhost:8000/docs. The dashboard reaches the API through the
Compose service network.


## Check container health

After starting Compose, inspect service readiness:

    docker compose ps

Follow recent API, dashboard, and database logs:

    docker compose logs --tail 50 app dashboard postgres

Compose waits for PostgreSQL before starting FastAPI, and for FastAPI
before starting the dashboard. Each service has a health check.


## Run a timeout investigation demo

Start FastAPI with PostgreSQL available and procedure embeddings ingested.
Then run the PowerShell demo script:

    .\scripts\run_timeout_demo.ps1

It submits the eight synthetic processor timeout transactions, prints the
cited investigation summary, and saves the investigation in PostgreSQL.
Override the question or top-k value with PowerShell parameters when needed.

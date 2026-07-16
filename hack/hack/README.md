# Incident Courtroom

> Incident Courtroom does not ask AI to explain an outage. It forces AI to **prove** its explanation.

An evidence-constrained adversarial root-cause investigation. Agent roles run on a
**single OpenAI model** and every root-cause claim must survive prosecution,
defence and evidence-based judgment.

- **Investigator** builds the shared, machine-verifiable evidence ledger and proposes three competing hypotheses (no premature convergence).
- **Prosecutor** builds the strongest evidence-backed causal case for one hypothesis.
- **Defence** actively tries to *falsify* it and issues falsifiable **evidence subpoenas**.
- **Judge** rules using an explicit rubric (CONFIRMED / PROBABLE / INCONCLUSIVE / REJECTED) with a confidence *band*, not a fake precise percentage.

Evidence can come from the bundled synthetic case **or** live application logs
ingested into **Splunk Cloud** (free trial works; no Docker required).

## Architecture

```
log_generator.py  ->  logs/application.log
                  ->  Splunk HEC
                         |
                         v
              Splunk search REST API
                         |
                         v
Incident telemetry (synthetic OR Splunk)
      -> Investigator (evidence ledger + 3 hypotheses)
      -> for each hypothesis:
            Prosecutor -> deterministic validators -> Defence
            -> subpoena (sealed store OR Splunk re-query) -> rebuttal -> Judge
      -> compare verdicts -> remediation report
```

## Prerequisites

- Python 3.11+
- Node 18+
- An OpenAI API key (no offline fallback)
- Optional: Splunk Cloud free trial (for live log RCA)

## Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env and set OPENAI_API_KEY=...
# keep EVIDENCE_SOURCE=synthetic for the bundled demo

uvicorn app.main:app --reload --port 8000
```

Endpoints:

- `GET /api/health` — status + model + evidence source
- `GET /api/case` — incident metadata, topology, evidence counts
- `GET /api/run` — Server-Sent Events stream of the full courtroom run

Optional: `OPENAI_MODEL` (default `gpt-4o-mini`).

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and click **Run Demonstration Case**. Vite proxies
`/api` to the backend on port 8000.

## Demo (synthetic)

The bundled case is the "database connection-pool" incident. Traffic increased at
the same time a pool-size config change (100 -> 20) rolled out, so the traffic
hypothesis looks plausible at first. The Defence subpoenas the historical capacity
baseline and DB connection wait-time series; that sealed evidence flips the verdict.

## Splunk live integration

No Docker. Three pieces: generate logs → ship via HEC → backend searches Splunk.

### 1. One-time Splunk Cloud setup

1. Sign up for a [Splunk Cloud free trial](https://www.splunk.com/en_us/download/splunk-cloud.html).
2. In Splunk Web:
   - **Settings → Indexes → New Index** → name it `app_logs`.
   - **Settings → Data Inputs → HTTP Event Collector → New Token**
     - Enable the token, allow index `app_logs`
     - Copy the **HEC token**
   - Note your **HEC endpoint**. On many Cloud trials use the stack host on port **8088**:
     `https://prd-p-<stack>.splunkcloud.com:8088/services/collector/event`
     (`http-inputs-...` may not resolve; set `SPLUNK_VERIFY_SSL=false` if you hit a self-signed chain).
   - **Settings → Tokens** → create an **authentication token** for REST search on **:8089** (this is *not* the HEC token). Copy it for the backend.
   - Note your Splunk Cloud host, e.g. `https://prd-p-xxxxx.splunkcloud.com`

### 2. Log generator (App 1)

```bash
cd log_generator
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# set SPLUNK_HEC_URL, SPLUNK_HEC_TOKEN, SPLUNK_INDEX=app_logs

python -u log_generator.py
```

Writes one line every 2 seconds to `logs/application.log` and POSTs the same
event to Splunk HEC. Without HEC env vars it still writes the local file.

Confirm in Splunk Search:

```
index=app_logs sourcetype=app:application
```

### 3. Point the backend at Splunk

In `backend/.env`:

```
EVIDENCE_SOURCE=splunk
SPLUNK_HOST=https://YOUR_INSTANCE.splunkcloud.com
SPLUNK_TOKEN=your_splunk_auth_token_here
SPLUNK_INDEX=app_logs
SPLUNK_VERIFY_SSL=false
SPLUNK_EARLIEST=-15m
SPLUNK_LATEST=now
```

If management port **8089** is blocked from your network (common), keep HEC shipping
to Splunk for display, and set:

```
SPLUNK_SKIP_SEARCH=true
SPLUNK_FALLBACK_LOG=../log_generator/logs/application.log
```

The courtroom then analyzes the same events that were HEC-shipped (local mirror).
When you have a working auth token and open :8089, clear `SPLUNK_SKIP_SEARCH` to pull via REST.

Restart the backend, open the UI, and run the case. The courtroom loads recent
Splunk events as evidence; Defence subpoenas re-query Splunk for ERROR/WARN logs.

Set `EVIDENCE_SOURCE=synthetic` to switch back to the bundled demo.

### Tokens reminder

| Token | Where it goes | Purpose |
|-------|---------------|---------|
| HEC token | `log_generator/.env` → `SPLUNK_HEC_TOKEN` | Ingest logs |
| Auth token | `backend/.env` → `SPLUNK_TOKEN` | Search / pull for RCA |

## Project layout

```
backend/
  app/
    main.py                  FastAPI + SSE endpoints
    orchestrator.py          state machine, synthetic or Splunk evidence
    splunk_client.py         Splunk search REST client
    evidence_from_splunk.py  map Splunk rows → Evidence
    llm.py                   OpenAI client (structured outputs)
    schemas.py               Pydantic contracts
    validators.py            timeline / topology / counterfactual score
    agents/                  investigator, prosecutor, defence, judge, reporter
  data/incident.py           synthetic telemetry store (sealed evidence)
log_generator/
  log_generator.py           file + HEC log producer
  logs/application.log       local append-only log
frontend/
  src/
    useCourtroom.ts          SSE hook + reducer
    components/              evidence board, courtroom, charts, verdict, report
```

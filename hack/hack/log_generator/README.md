# Log generator

Produces realistic multi-service application logs every 2 seconds.

- Appends to `logs/application.log`
- Optionally ships each event to Splunk Cloud via HTTP Event Collector (HEC)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# fill SPLUNK_HEC_URL, SPLUNK_HEC_TOKEN, SPLUNK_INDEX
python log_generator.py
```

Without HEC env vars, only the local file is written. Full Splunk RCA setup is in the repo root README.

# Backend — Personal WhatsApp Stock Trading Assistant

Python backend for the personal WhatsApp stock trading assistant. See `../docs/main-design.md` for the full design and `../docs/deployment.md` for how to run it in production.

## Project layout

- `config/` — typed application settings loaded from environment variables / `.env`
- `db/` — SQLite persistence layer: ORM models, session management, and repositories
- `providers/` — market data: Finnhub -> Alpha Vantage -> Yahoo Finance fallback chain, with caching and macro symbol translation
- `news/` — RSS feed ingestion and relevance filtering
- `llm/` — the trader-persona prompt builders and the Claude client wrapper
- `whatsapp/` — the WhatsApp Cloud API webhook, outbound client, console (dry-run) client, and sender allowlist
- `commands/` — on-demand command parsing, routing, and handler implementations
- `scheduler/` — APScheduler jobs for scheduled briefs and intraday price alerts
- `main.py` — FastAPI application entrypoint wiring everything together
- `tests/` — pytest unit tests (no live network calls)

## Local development

1. Create a virtual environment and install dependencies:
   ```
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in the required values.
3. Run the API:
   ```
   uvicorn main:app --reload
   ```
4. Run the tests:
   ```
   pytest
   ```

## Local testing without a live WhatsApp connection

If you don't have working WhatsApp Cloud API credentials yet (e.g. while sorting out Meta Developer account access), set `WHATSAPP_DRY_RUN=true` in `.env`. Outbound messages are then printed to the console/logs instead of sent via the real API, so you can exercise the whole command pipeline locally.

You still need to fill in `WHATSAPP_CLOUD_API_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and `WHATSAPP_VERIFY_TOKEN` with *some* non-empty placeholder values (they're required fields but are never actually used in dry-run mode), and set `ALLOWED_PHONE_NUMBER` to any number you'll use as the simulated sender below.

With the app running (`uvicorn main:app --reload`), simulate an inbound WhatsApp message with `curl`:

```
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "object": "whatsapp_business_account",
    "entry": [{
      "id": "1",
      "changes": [{
        "value": {
          "messaging_product": "whatsapp",
          "messages": [{
            "from": "31612345678",
            "id": "wamid.TEST123",
            "type": "text",
            "text": {"body": "/help"}
          }]
        },
        "field": "messages"
      }]
    }]
  }'
```

Replace `31612345678` with your `ALLOWED_PHONE_NUMBER` in digits-only form (no `+`, no spaces), and the `"body"` value with any command (`/watchlist`, `/price AAPL`, `/ask what's moving gold today`, etc.). The generated reply is printed to the terminal running `uvicorn`.

Note: `/watch`, `/unwatch`, `/watchlist`, `/profile`, and `/help` work fully offline (database only). `/price`, `/news`, `/brief`, `/deepdive`, and `/ask` need real `FINNHUB_API_KEY`/`ALPHAVANTAGE_API_KEY` and `ANTHROPIC_API_KEY` for live data - the market data fallback chain still works via Yahoo Finance alone even with placeholder Finnhub/Alpha Vantage keys, but the LLM-backed commands need a real Anthropic key.

## Production deployment

See `../docs/deployment.md` for running this on the Oracle Cloud VM via Docker Compose (app + Caddy reverse proxy for HTTPS) managed by systemd.

## Status

All core workstreams are implemented: configuration, SQLite persistence, the market data provider layer, news ingestion, the LLM brief/analysis engine, WhatsApp Cloud API integration, on-demand commands and watchlist management, and the scheduled brief/intraday alert jobs. See `../docs/main-design.md` for the full design and any remaining hardening items (e.g. webhook signature verification).

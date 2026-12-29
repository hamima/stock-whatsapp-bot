# Stock WhatsApp Bot

A personal, single-user WhatsApp bot that acts as a professional stock trader with broad market knowledge. It proactively sends a concise pre-market brief and end-of-day wrap-up on weekdays, answers on-demand questions about stocks/commodities/indices, generates trend-based investment ideas tailored to a configurable personal risk profile, and pushes real-time alerts on sharp price moves.

For personal use only — not distributed to others. All investment ideas are presented as research starting points, not directives, with a disclaimer footer.

## Features

- **Scheduled briefs**: pre-market and end-of-day summaries on weekdays (Europe/Amsterdam timezone)
- **On-demand commands**: `/brief`, `/price <ticker>`, `/news <ticker>`, `/deepdive <ticker>`, `/ask <free text>`, `/help`, `/watch <ticker>`, `/unwatch <ticker>`, `/watchlist`, `/profile`
- **Intraday alerts**: ±3% price moves on watchlisted symbols, checked every 15 minutes during US market hours, with a per-symbol cooldown
- **Market data**: Finnhub → Alpha Vantage → Yahoo Finance fallback chain
- **News**: RSS ingestion from major financial outlets
- **LLM**: Anthropic Claude for trader-persona responses and prompt building

## Repository layout

- `backend/` — the Python/FastAPI application (see [`backend/README.md`](backend/README.md) for local development)
- `docs/main-design.md` — full design and architecture decisions
- `docs/deployment.md` — production deployment guide (Oracle Cloud VM, Docker Compose, Caddy, systemd)

## Quick start

See [`backend/README.md`](backend/README.md) for local setup and testing instructions, and [`docs/deployment.md`](docs/deployment.md) for how the bot is deployed to production.

## Tech stack

Python, FastAPI, APScheduler, SQLite, Docker Compose, Caddy, WhatsApp Cloud API, Anthropic Claude.

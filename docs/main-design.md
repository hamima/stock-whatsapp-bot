# Personal WhatsApp Stock Trading Assistant

A personal, single-user bot reachable via WhatsApp that acts as a professional stock trader with broad market knowledge. It proactively sends a concise pre-market brief and end-of-day wrap-up on weekdays, answers on-demand questions about stocks/commodities/indices, generates trend-based investment ideas tailored to a configurable personal risk profile, and pushes real-time alerts on sharp price moves. It is for personal use only (not distributed to others) and all investment ideas are presented as research starting points, not directives, with a disclaimer footer.

**Key decisions made:**
- **Channel**: Official WhatsApp Cloud API (Meta) — avoids ToS risk of unofficial libraries, free tier sufficient for single-user volume.
- **Interaction model**: Both proactive scheduled briefs (morning pre-market + end-of-day wrap-up, weekdays only, Europe/Amsterdam timezone) and on-demand commands/Q&A.
- **Market data**: Finnhub (primary) + Alpha Vantage (commodities/forex gaps) + Yahoo Finance (free fallback), combined via a primary-then-fallback chain, not cross-checked in parallel.
- **News**: RSS feeds from major financial outlets (Reuters Business, Bloomberg Markets, CNBC, MarketWatch, Investing.com, Yahoo Finance News, Seeking Alpha) — free, legal, structured.
- **LLM**: Anthropic Claude API (use the currently available model for initial development/testing; the user will later swap in their own personal API token/account).
- **Investment idea style**: Trend/thesis commentary that names specific tickers plus a lightweight suggested action (e.g. "worth researching as a buy candidate"), stopping short of concrete buy/sell/sizing directives. Always paired with a short disclaimer footer ("Not financial advice — do your own research").
- **Personalization**: Manual watchlist (no brokerage/portfolio integration in v1) plus a configurable risk profile (risk tolerance, time horizon, sectors of interest) set via a `/profile` command and injected into every LLM prompt.
- **Default macro coverage** (always included regardless of watchlist): Gold, Crude Oil (WTI), S&P 500, Nasdaq 100, Dow Jones, VIX.
- **Intraday alerts**: Threshold-based, ±3% move, checked every 15 minutes during US market hours (15:30–22:00 CET), with a 2-hour per-symbol cooldown to avoid spam.
- **Hosting**: User's existing Oracle Cloud VM, always-on, written in Python.
- **Storage**: SQLite (single file) for watchlist, risk profile, conversation history, and alert cooldown state.
- **Web framework**: FastAPI for the webhook + admin endpoints.
- **Scheduler**: APScheduler running in-process alongside the FastAPI app (one deployable unit).
- **Deployment**: Docker container managed by systemd on the VM (auto-restart on crash/reboot).
- **Secrets**: `.env` file + python-dotenv, gitignored.
- **Webhook security**: HTTPS termination only for v1 (no strict Meta signature verification initially — acceptable short-term risk for a personal project, flagged as a fast-follow hardening item).
- **Access control**: Allowlist of a single phone number (the user's own) — messages from any other number are ignored.
- **Error handling**: Best-effort — briefs are still sent with whatever data is available, missing sections are noted inline, full errors go to local logs.
- **Conversation memory**: Rolling window of the last ~10 messages per conversation for `/ask`, reset after ~2 hours of inactivity.
- **Testing**: Pragmatic pytest unit tests for core logic (data-provider fallback, alert threshold logic, prompt/formatting functions); manual end-to-end testing for the live WhatsApp flow and LLM output quality.
- **Project location**: `~/Personal/stock-whatsapp-bot`.

Commands supported: `/brief` (regenerate now), `/price <ticker>`, `/news <ticker>`, `/deepdive <ticker>`, `/ask <free text>`, `/help`, `/watch <ticker>`, `/unwatch <ticker>`, `/watchlist`, `/profile`.

## Set up project scaffolding and infrastructure

Establish the base repository structure, dependency management, and VM-level infrastructure so every later workstream has a place to land.

### Initialize the Python project

Create the repo at `~/Personal/stock-whatsapp-bot` with a standard layout: `app/` (FastAPI application package), `app/providers/` (market data clients), `app/news/` (RSS ingestion), `app/llm/` (prompt building + Claude client), `app/scheduler/` (APScheduler jobs), `app/storage/` (SQLite models/access), `tests/`, `docs/`. Use a `pyproject.toml` (or `requirements.txt`) pinning FastAPI, uvicorn, APScheduler, httpx, feedparser, anthropic, python-dotenv, and pytest.

### Configure secrets and settings

Add a `.env.example` documenting required variables: `WHATSAPP_CLOUD_API_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `ALLOWED_PHONE_NUMBER`, `FINNHUB_API_KEY`, `ALPHAVANTAGE_API_KEY`, `ANTHROPIC_API_KEY`. Load via `pydantic-settings` or `python-dotenv` into a single typed `Settings` object used throughout the app. Add `.env` to `.gitignore`.

### Provision the Oracle Cloud VM

Document (in `docs/deployment.md`) the steps to: install Docker and Docker Compose on the VM, open only the necessary inbound port (443/80) in the Oracle Cloud security list and the OS firewall, and set up HTTPS termination (e.g. Caddy or Nginx + Let's Encrypt) in front of the FastAPI container so Meta's webhook requirements (HTTPS, valid cert) are met.

#### Acceptance criteria
- A fresh clone of the repo can install dependencies and run `uvicorn` locally against a mocked `.env`.
- The VM has Docker installed and a working HTTPS reverse proxy reachable from the public internet on the bot's domain/subdomain.

## Integrate with the WhatsApp Cloud API

Build the inbound/outbound WhatsApp messaging layer.

### Implement the webhook endpoint

Add a FastAPI route handling Meta's webhook verification handshake (`GET` with `hub.challenge`) and the message-receiving `POST` endpoint. Parse incoming text messages into a normalized internal message object (sender number, text, timestamp).

### Implement outbound message sending

Add a thin WhatsApp client wrapping the Cloud API's `POST /messages` endpoint to send text messages back to the allowlisted number, with basic retry-on-failure.

### Enforce the sender allowlist

Reject (silently ignore, with a log line) any incoming message whose sender number does not match `ALLOWED_PHONE_NUMBER` from settings.

#### Acceptance criteria
- Sending "hello" from the allowlisted WhatsApp number triggers a visible log entry and a reply; messages from any other number produce no reply.

## Build the market data provider layer

Create a unified interface for fetching quotes/price history for stocks, commodities, and indices, abstracting over the three underlying providers.

### Define a common data provider interface

Specify a `MarketDataProvider` protocol with methods like `get_quote(symbol) -> Quote` and `get_daily_change(symbol) -> float`, so callers never deal with provider-specific response shapes.

### Implement Finnhub, Alpha Vantage, and Yahoo Finance clients

Each client implements the common interface against its respective API/library. Map the default macro symbols (Gold, WTI, S&P 500, Nasdaq 100, Dow Jones, VIX) to each provider's symbol conventions.

### Implement the fallback chain

Wrap the three clients in a `FallbackMarketDataProvider` that tries Finnhub first, then Alpha Vantage, then Yahoo Finance, returning the first successful result and logging which provider ultimately served the request (useful for later reliability review).

### Add a short-lived cache

Cache quote lookups in SQLite (or in-memory with TTL) for ~60 seconds to avoid redundant calls across a single brief generation, intraday alert poll, and concurrent `/price` commands hitting the same symbol.

#### Acceptance criteria
- Requesting a quote for a symbol Finnhub doesn't support transparently falls through to Alpha Vantage/Yahoo Finance without the caller needing to know.
- Unit tests simulate a primary-provider failure and assert the fallback is used.

## Build the news ingestion layer

Pull and normalize daily financial news from RSS feeds.

### Implement the RSS feed fetcher

Use `feedparser` to poll the configured list of financial RSS feeds (Reuters Business, Bloomberg Markets, CNBC, MarketWatch, Investing.com, Yahoo Finance News, Seeking Alpha) on a schedule, deduplicating already-seen article links.

### Implement relevance filtering

Filter/rank fetched articles by relevance to the user's watchlist tickers, the default macro symbols, and general market-moving keywords (e.g. "Fed", "rate cut", "CPI", "oil", "jobs report"), so the LLM prompt isn't flooded with irrelevant stories.

#### Acceptance criteria
- A test run against a sample feed fixture produces a deduplicated, relevance-ranked list of headlines with source and link.

## Build the LLM-powered brief and analysis engine

Turn raw market data + news into the "professional trader" voice output.

### Design the trader persona system prompt

Write a system prompt establishing Claude as a professional trader persona with broad market knowledge, instructed to: synthesize data concisely, name specific tickers when proposing ideas, frame ideas as research starting points with a lightweight suggested action (not directives), and always respect the user's configured risk profile.

### Implement prompt assembly for each output type

Build prompt-building functions for: the concise scheduled brief, the end-of-day wrap-up, `/price` and `/news` quick replies, `/deepdive` (fuller thesis with more news context and reasoning), and `/ask` free-text Q&A (including the rolling conversation history).

### Implement the disclaimer footer

Append a short fixed disclaimer ("Not financial advice — do your own research") to any bot message that names a specific ticker idea.

### Wire up the Anthropic client

Add a thin Claude API client used by all prompt-building functions, configured via `ANTHROPIC_API_KEY`, using the currently available model for initial development and designed so swapping in the user's personal API key/account later requires no code changes.

#### Acceptance criteria
- Given a fixed set of mocked quotes and headlines, the brief-generation function produces a concise, well-structured message under roughly 250 words with the disclaimer present whenever a ticker idea is named.

## Implement scheduled briefs

Deliver the twice-daily proactive messages.

### Configure APScheduler jobs

Register two cron-style jobs in APScheduler, timezone-aware (Europe/Amsterdam), weekdays only: a pre-market brief (~07:30 CET) and an end-of-day wrap-up (~22:30 CET, after US market close).

### Implement best-effort generation and delivery

Each job gathers default macro data, watchlist data, and news; if any data source fails, the brief is still sent with the available data and a short inline note on what's missing, while the full error is logged locally.

#### Acceptance criteria
- Manually triggering the job function (bypassing the schedule) during testing sends a correctly formatted WhatsApp message to the allowlisted number.
- Simulated failure of one data source still results in a sent brief, not a dropped job.

## Implement on-demand commands and watchlist management

Handle all interactive WhatsApp commands.

### Implement command parsing and routing

Parse incoming message text for the supported commands (`/brief`, `/price`, `/news`, `/deepdive`, `/ask`, `/help`, `/watch`, `/unwatch`, `/watchlist`, `/profile`) and route to the appropriate handler; unrecognized text falls back to `/ask` behavior.

### Implement watchlist commands

`/watch <ticker>` and `/unwatch <ticker>` add/remove symbols from the SQLite-backed watchlist; `/watchlist` lists current entries.

### Implement the risk profile command

`/profile` lets the user set/view risk tolerance, time horizon, and sectors of interest, persisted in SQLite and injected into every relevant LLM prompt.

### Implement `/help`

Return a static message listing all supported commands with a one-line description each.

#### Acceptance criteria
- Each command produces the expected reply against a running local instance with a mocked WhatsApp client; `/watch AAPL` followed by `/watchlist` shows AAPL in the list.

## Implement intraday price alerts

Proactively notify on sharp moves outside the scheduled briefs.

### Implement the polling job

An APScheduler job running every 15 minutes during US market hours (15:30–22:00 CET, weekdays) that checks the current watchlist symbols plus the default macro symbols for a move of ±3% or more versus the previous close.

### Implement per-symbol cooldown

Track the last alert time per symbol in SQLite; suppress repeat alerts for the same symbol within a 2-hour window even if the threshold continues to be exceeded.

#### Acceptance criteria
- A simulated ±3%+ move triggers exactly one alert message; a second simulated breach of the same symbol within 2 hours does not trigger a duplicate.

## Implement persistence and conversation memory

Provide the SQLite-backed storage underpinning watchlist, profile, history, and alert state.

### Design the SQLite schema

Tables for: `watchlist` (symbol, added_at), `risk_profile` (single-row: risk_tolerance, time_horizon, sectors), `conversation_messages` (role, content, created_at, for the rolling `/ask` context window), `alert_state` (symbol, last_alerted_at).

### Implement the rolling conversation window

For `/ask`, load the last ~10 messages from `conversation_messages` newer than 2 hours old to build the LLM context; prune older rows periodically.

#### Acceptance criteria
- Restarting the app process preserves the watchlist, profile, and recent conversation history (data survives process restarts, confirming it's actually persisted and not in-memory only).

## Set up testing and deployment

Ensure the project ships safely onto the Oracle VM.

### Write pragmatic unit tests

Cover the data-provider fallback chain, intraday alert threshold/cooldown logic, and prompt/formatting functions with pytest, using mocked HTTP responses (no live API calls in CI).

### Containerize the application

Write a `Dockerfile` and `docker-compose.yml` that run the FastAPI app (via uvicorn) alongside the reverse proxy, mounting the SQLite file and `.env` as volumes/host files.

### Configure the systemd service

Add a systemd unit file that runs `docker compose up` for the project and restarts it automatically on crash or VM reboot.

#### Acceptance criteria
- `pytest` passes locally without any network access.
- `docker compose up` on the VM brings up a working bot reachable via the configured HTTPS domain, and `systemctl restart` on the unit correctly recovers the running containers.

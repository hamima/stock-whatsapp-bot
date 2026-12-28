# Deployment: Oracle Cloud VM

This document describes how to run the backend in production on the Oracle Cloud VM, using Docker Compose (the app plus a Caddy reverse proxy for automatic HTTPS) managed by systemd.

The bot is served at **`stockbot.videolife.app`**.

## Prerequisites

- DNS: in Cloudflare, add an `A` record for `stockbot.videolife.app` pointing at the Oracle VM's public IP, with the proxy status set to **DNS only (grey cloud, not orange)**. Caddy provisions its own Let's Encrypt certificate via an HTTP-01 challenge on port 80, which needs a direct path to the VM; Cloudflare's proxy would intercept that and can break certificate issuance or create SSL mode conflicts. There's no real benefit to the proxy for a single personal webhook endpoint, so DNS-only keeps TLS entirely managed by Caddy end-to-end.
- Docker and the Docker Compose plugin installed on the VM:
  ```
  curl -fsSL https://get.docker.com | sh
  sudo apt-get install -y docker-compose-plugin
  ```
- Inbound firewall/security list rules on the VM open for ports 80 and 443 only (Oracle Cloud security list plus `iptables`/`ufw` on the instance itself). No other inbound ports should be open.

## One-time setup

1. Clone the repository onto the VM, e.g. to `/opt/stock-whatsapp-bot`.
2. Copy `backend/.env.example` to `backend/.env` and fill in all required values (WhatsApp Cloud API credentials, Finnhub/Alpha Vantage/Anthropic API keys, your allowlisted phone number).
3. `backend/Caddyfile` is already configured for `stockbot.videolife.app` - no edits needed unless the domain changes.
4. Copy the systemd unit file into place and enable it:
   ```
   sudo cp backend/deploy/stock-whatsapp-bot.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now stock-whatsapp-bot
   ```
5. Verify the app is reachable: `curl https://stockbot.videolife.app/health` should return `{"status": "ok"}`, and Caddy should have automatically provisioned a Let's Encrypt certificate.
6. In the Meta developer dashboard, set the webhook URL to `https://stockbot.videolife.app/webhook` and the verify token to the same value as `WHATSAPP_VERIFY_TOKEN` in `.env`.

## Day-to-day operations

- View logs: `docker compose -f backend/docker-compose.yml logs -f app`
- Restart after a config change: `sudo systemctl restart stock-whatsapp-bot`
- Deploy a new version: pull the latest code, then `sudo systemctl restart stock-whatsapp-bot` (Compose rebuilds the `app` image if the Dockerfile/requirements changed - run `docker compose build` first if needed).
- The SQLite database file lives at `backend/db/stock_bot.sqlite3` on the host (bind-mounted into the container), so back it up by simply copying that file.

## Known limitation (tracked, not yet addressed)

The webhook currently relies on HTTPS termination alone for security, without verifying Meta's `X-Hub-Signature-256` header on inbound webhook requests. This was a deliberate simplification for v1; verifying the signature is a recommended fast-follow hardening item.

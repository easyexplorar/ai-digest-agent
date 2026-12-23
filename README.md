# AI Digest Agent

Fetches AI/agentic-systems news from arXiv, TMLR (peer-reviewed), lab blogs, and community sources, ranks it with Grok (xAI) for novelty and relevance, and emails a daily markdown/PDF digest — plus a Friday weekly strategic rollup.

## Requirements

- Python 3.12+ (uses the `py` launcher on Windows)
- An [xAI API key](https://console.x.ai)
- (Optional) SMTP credentials for email delivery — e.g. a local Proton Mail Bridge instance, or Gmail

## Setup

1. Install dependencies:
   ```
   py -3 -m pip install -r requirements.txt
   ```
   For running tests too:
   ```
   py -3 -m pip install -r requirements-dev.txt
   ```

2. Copy `.env.example` to `.env` and fill in your values:
   ```
   copy .env.example .env
   ```

   | Variable | Required | Purpose |
   |---|---|---|
   | `XAI_API_KEY` | Yes | Grok API key used for ranking and digest/rollup generation |
   | `SMTP_HOST`, `SMTP_PORT` | No | SMTP server for emailing digests. Defaults assume a local Proton Mail Bridge (`127.0.0.1`, port `1025` is Bridge's common default) — `1025` is configurable, so check your own Bridge app's SMTP/IMAP settings for the actual port |
   | `SMTP_USER`, `SMTP_PASS` | No | SMTP credentials. If unset, email delivery is skipped and the digest is only saved locally |
   | `EMAIL_TO` | No | Recipient address for the daily digest and weekly rollup |
   | `ALERT_EMAIL` | No | Where crash alerts go (default: the first `EMAIL_TO` address). Alerts never go to the full recipient list |
   | `LOGO_PATH` | No | Path to a logo image for the PDF header (falls back to a text wordmark) |
   | `BRAND_NAME` | No | Wordmark text shown when no `LOGO_PATH` is set (default `AI Digest`) |
   | `REPORT_DISCLAIMER` | No | Footer disclaimer text on the PDF report |
   | `OUTPUT_RETENTION_DAYS` | No | Days to keep files in `output/` before auto-pruning (default 30) |

   `.env` is gitignored — never commit it.

## Running

Run a single digest cycle (fetch → rank → summarize → save → email → notify):
```
py -3 run_digest.py
```

Output lands in `output/` as a dated markdown digest and a JSON snapshot; on Fridays a weekly rollup is also generated. On Windows, a toast notification reports success or failure; if a run crashes, a short alert email is also sent to `ALERT_EMAIL`.

## Scheduling (Windows Task Scheduler)

Register a recurring job that runs Mon–Fri at 10:00 local (CST/UTC+8 — adjust `$RunAt` in the script otherwise):
```
# Run as Administrator
.\schedule_task.ps1
```
- Run immediately: `Start-ScheduledTask -TaskName 'AI-Digest-Agent'`
- Remove: `Unregister-ScheduledTask -TaskName 'AI-Digest-Agent' -Confirm:$false`

## Testing

```
py -3 -m pytest
```
Tests marked `live` hit real external APIs/services and are excluded by default (`pytest.ini`). Run them explicitly with:
```
py -3 -m pytest -m live
```

## Troubleshooting

### `APIConnectionError: Connection error` / "Server disconnected without sending a response"

Short Grok calls succeed, but ranking chunks and digest generation fail after ~10–35s, and the run crashes before emailing.

**Cause:** something on the network path — typically a VPN server that relays `api.x.ai` connections — drops connections that sit idle too long. A non-streamed completion sends no bytes until the whole response is ready, so long generations look idle.

**Mitigation (built in):** all Grok calls are streamed (`grok_utils.py`), which keeps data flowing, and retried with backoff.

**If it still happens:**
1. Check what `api.x.ai` resolves to: `nslookup api.x.ai`. A private address (e.g. `10.x.x.x`) means your VPN is relaying the connection itself rather than passing it through.
2. Switch VPN server/protocol, or exclude `api.x.ai` from the tunnel — then it should resolve to a public (Cloudflare) address.
3. Check `logs/digest.log` for the `Grok call attempt` warnings to confirm.

Keep retry budgets within the scheduled task's 10-minute `ExecutionTimeLimit` (`schedule_task.ps1`), or a stuck run is killed before its crash alert can fire.

## Project layout

- `run_digest.py` — main entry point orchestrating a full run
- `sources/` — fetchers for arXiv, TMLR, lab blogs, and community sources
- `ranker.py` — scores fetched items with Grok
- `digest.py` — generates the daily markdown digest
- `breach_watch.py` — adds 1–2 recent data leaks or hacks at the top of the digest (skipped if none pass its source checks)
- `asia_breaches.py` — counts recent breaches per Asian market from the Breach Vectors dataset (CC BY-SA 4.0) for the table that closes Breach Watch on Mondays
- `probability.py` — reviewed explanations for the daily Probability in Practice section
- `weekly_rollup.py` — generates the Friday strategic rollup
- `tracker.py` — seen-URL tracking, snapshots, discipline/trend deltas
- `email_sender.py` — renders and sends digest/rollup emails
- `notify.py` — saves digests and sends Windows notifications
- `retention.py` — prunes old files from `output/`

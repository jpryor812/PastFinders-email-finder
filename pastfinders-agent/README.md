# PastFinders Lead Generation Agent

A lightweight Python agent that ingests the IRS Exempt Organizations BMF file, enriches museum and heritage nonprofits with public web data, and drafts compliant outreach emails for a human reviewer.

## Features

- Filters the IRS EO BMF dataset by NTEE codes relevant to arts, culture, and history.
- Enriches organizations with websites using ProPublica Nonprofit Explorer (and optional SerpAPI search fallback).
- Fetches a small set of public webpages, respecting `robots.txt` and throttling per domain.
- Extracts tour/donation signals and prioritises role-based contact emails.
- Scores leads, drafts tailored 90–120 word outreach emails (with unsubscribe language), and appends them to `review_queue.csv` for human review.
- Simple CLI for running the end-to-end pipeline plus helper scripts for linting/formatting.

## Requirements

- Python 3.11+
- Access to the IRS EO BMF CSV (download from [IRS](https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf))

### Python setup

```bash
python3 -m venv .venv
source .venv/bin/activate
# Core functionality relies only on the Python standard library
pip install -r requirements.txt
# Optional: install richer parsing/fetching dependencies when you have internet access
pip install -r requirements.optional.txt
```

Copy the sample environment file and edit as needed:

```bash
cp .env.example .env
```

### Environment variables

| Variable | Description | Default |
| --- | --- | --- |
| `PROPUBLICA_API_KEY` | Optional key for the ProPublica Nonprofit Explorer API. Requests without a key still work but are heavily rate-limited. | unset |
| `SEARCH_API_KEY` | Optional key for SerpAPI (Google engine). When omitted, the search fallback is disabled. | unset |
| `USER_AGENT` | User agent string used for outbound HTTP requests. | `PastFindersBot/0.1 (+https://pastfinders.example.com/contact)` |
| `REQUESTS_PER_DOMAIN_PER_MIN` | Soft throttle for page fetches per domain. | `30` |
| `MAX_PAGES_PER_SITE` | Maximum pages fetched per organization. | `5` |
| `TIMEOUT_S` | HTTP timeout in seconds. | `10` |
| `REGION_FILTER` | Optional comma-separated list of state abbreviations to boost scoring. | unset |
| `KEYWORD_HINTS` | Optional comma-separated list of visitor experience keywords to detect. | `walking tour,self-guided,audio tour,donation` |

### Sample data

### Offline execution

The repository is designed to run in sandboxed environments that cannot
install third-party packages. When optional dependencies such as `requests`,
`pandas`, or `beautifulsoup4` are unavailable, the CLI falls back to standard
library implementations. Install the optional requirements for richer parsing,
API integrations, and faster HTTP tooling when you have network access.

A tiny mock `data/sample_bmf.csv` is included with a few museum-like entries to demonstrate the pipeline.

## Running the agent

```bash
python -m src.main --bmf data/sample_bmf.csv --limit 10 --states "PA,NY" --max-sites 10
```

The sample wrapper script runs the same command:

```bash
./scripts/run_sample.sh
```

When the command finishes, you will see a summary of processed organizations and a `review_queue.csv` file in the project root. Each row contains the scored lead, extracted signals, and a draft email. Review every entry manually before sending and personalize further as needed.

## Review queue workflow

1. Inspect `review_queue.csv` in your spreadsheet tool of choice.
2. Validate the website and signals, tweak the email copy, and confirm the contact method (role email or contact form).
3. Send manually using your preferred outreach platform.
4. Track opt-outs and replies to ensure compliance.

## Compliance & best practices

- **Robots.txt**: The agent honours `robots.txt` rules before fetching any page and defaults to conservative throttling.
- **CAN-SPAM/GDPR**: Emails include clear unsubscribe instructions and are never sent automatically. Maintain suppression lists and respect opt-outs.
- **Deliverability**: Send from a warmed domain with SPF, DKIM, and DMARC configured. Limit links (the template uses a single `{{website}}` placeholder) and keep copy short and value-led.
- **Data sources**: Uses only public datasets and webpages. Avoid scraping platforms that prohibit automated access.

## Optional API keys

- **ProPublica Nonprofit Explorer**: Create an account and request an API key at <https://www.propublica.org/datastore/api/nonprofit-explorer>. Add it to `.env` as `PROPUBLICA_API_KEY` for higher rate limits.
- **SerpAPI**: Sign up at <https://serpapi.com/> and store the key in `.env` as `SEARCH_API_KEY` to enable fallback website discovery.

## Scripts

| Script | Purpose |
| --- | --- |
| `scripts/run_sample.sh` | Runs the CLI against the bundled sample data. |
| `scripts/format.sh` | Runs `black` and `ruff` against the `src/` directory if installed. |
| `scripts/lint.sh` | Runs `ruff` in lint mode. |

## Next steps

- Swap the search client with your preferred provider by editing `src/search_client.py`.
- Add caching/deduplication for previously processed EINs if running at scale.
- Extend scoring rules or email templates to suit your outreach strategy.
- Introduce automated tests (`pytest`) for critical modules like NTEE filtering and scoring.

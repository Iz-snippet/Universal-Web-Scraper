# Universal Data Scraper

A local Streamlit application for collecting publicly accessible web data, previewing and cleaning results, and exporting CSV, Excel, JSON, TXT, HTML, or XML. It uses generic semantic/structured-data extraction, optional CSS selectors, an optional Playwright rendering path, YouTube Data API v3 for video research, and Google Gemini for optional analysis of collected YouTube results.

## Requirements

- Python 3.10 or newer
- Internet access to the public pages you choose to collect
- Chromium browser installation for JavaScript-rendered pages
- Optional API keys for the official API integrations

## Run locally

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

Copy-Item .env.example .env
streamlit run app.py
```

Open the local address Streamlit displays. The SQLite history database is created in the project folder.

Run the core checks with `python -m unittest discover -s tests -v`.

## Browser-rendered pages

Playwright is included in the requirements. Install its Chromium browser once:

```powershell
python -m playwright install chromium
```

The task form automatically tries browser rendering when the HTML looks JavaScript-rendered. You can turn this off per task. Rendering does not bypass access controls and uses bounded navigation.

## Official API setup

Configure credentials in `.streamlit/secrets.toml` (recommended) or as environment variables. `.env` is also loaded locally as an environment-variable source; start from `.env.example` if preferred. Streamlit secrets take precedence over environment variables.

- Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, then set `YOUTUBE_API_KEY` and `GEMINI_API_KEY`.
- Or set those same names in the process environment or a local `.env` file.
- **YouTube Data API v3:** enable the API in a Google Cloud project. Search results are enriched with public video and channel details; statistics may be unavailable, and Google's project quota applies.
- **Google Gemini:** the YouTube Research page can make one Gemini request to summarize and analyze the collected results. Analysis is optional and is based only on the returned YouTube sample.

Never commit `.env` or `.streamlit/secrets.toml`. Both are ignored by Git. API keys are never displayed, written to task history, or included in exports.

## Workflow

1. Open **New Scraping Task**, enter a complete public URL, and describe the fields you need.
2. Edit the proposed field names. Add a CSS selector and an HTML attribute (`text`, `href`, `content`, `datetime`, etc.) when a field needs a precise locator.
3. Set the record/page limits, timeout, delay, robots.txt preference, and optional browser-rendering choice.
4. Preview the results, search, choose columns, and remove empty or duplicate rows.
5. Download a selected dataset in **Export Center**, or revisit saved records in **Scraping History**.

Use **YouTube Research** to search public videos by topic, inspect titles, descriptions, channel details, thumbnails, publication dates, and available statistics, then optionally generate a structured Gemini report.

The generic extractor prefers JSON-LD, Open Graph metadata, article/product semantics, and common page structures. It cannot infer every site's custom layout perfectly; use CSS selectors when page-specific precision is needed.

## Safety and limits

- Only HTTP(S) URLs resolving to public IP addresses are accepted. Localhost, private, reserved, and internal IP destinations are rejected. Redirect destinations are checked too.
- Robots rules are respected by default. Use only pages you are authorized to access and follow the site's terms, API policies, and rate limits.
- The app does not bypass CAPTCHA, login, paywalls, or anti-bot controls. A denial is reported as such.
- Per-task defaults cap collection at 500 records and 10 pages, page bodies at 8 MB, and use a minimum delay of 0.5 seconds.
- Browser rendering uses a headless Chromium context with downloads disabled. Treat the browser binary as part of your local environment's trust boundary.
- History/results are stored locally in SQLite. Avoid collecting sensitive personal data.

## Project layout

`app.py` contains the dashboard UI. `scraper/` hosts the request orchestration and platform adapters. `services/` handles extraction, analysis, cleaning, and exports. `database/` stores task history, `config/` loads settings and API credentials, and `utils/` contains validation and helpers.

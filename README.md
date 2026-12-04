# Universal Data Scraper

A local Streamlit application for collecting publicly accessible web data, previewing and cleaning results, and exporting CSV, Excel, JSON, TXT, HTML, or XML. It uses generic semantic/structured-data extraction, optional CSS selectors, an optional Playwright rendering path, Reddit's official OAuth API when configured, and YouTube's official Data API when configured.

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

Copy `.env.example` to `.env`, then fill in only the keys you need. Restart Streamlit after editing the file.

- **YouTube Data API v3:** create a Google Cloud project, enable YouTube Data API v3, and set `YOUTUBE_API_KEY`. Google enforces project quota units; list calls consume quota, and neither free access nor a particular quota is guaranteed. Official video search results do not include view/like counts; those require an authorized follow-up API request.
- **Reddit:** configure `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, and a descriptive `REDDIT_USER_AGENT` according to Reddit's current API requirements. Reddit collection through the dedicated adapter requires the registered app credentials.
- **AI suggestions:** `OPENAI_API_KEY` is reserved for optional future AI mapping. Current instruction-to-field suggestions run locally and need no key.

Never commit `.env` or Streamlit secrets. API keys are not saved to task history or exported datasets.

## Workflow

1. Open **New Scraping Task**, enter a complete public URL, and describe the fields you need.
2. Edit the proposed field names. Add a CSS selector and an HTML attribute (`text`, `href`, `content`, `datetime`, etc.) when a field needs a precise locator.
3. Set the record/page limits, timeout, delay, robots.txt preference, and optional browser-rendering choice.
4. Preview the results, search, choose columns, and remove empty or duplicate rows.
5. Download a selected dataset in **Export Center**, or revisit saved records in **Scraping History**.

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

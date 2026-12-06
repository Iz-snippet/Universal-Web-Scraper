"""Universal Data Scraper — Streamlit application."""
from __future__ import annotations

import json
from datetime import datetime
from urllib.parse import quote_plus

import pandas as pd
import plotly.express as px
import streamlit as st

from config.api_config import get_api_config
from config.settings import APP_NAME
from database.db_manager import HistoryStore
from scraper.universal_scraper import UniversalScraper
from scraper.youtube_scraper import YouTubeAPIError, search_youtube
from services.data_cleaner import clean_dataframe
from services.export_manager import build_export
from services.gemini_analysis import GeminiAnalysisError, analyze_youtube_results
from utils.helpers import suggest_fields
from utils.logger import configure_logging
from utils.validators import URLValidationError

configure_logging()
st.set_page_config(page_title=APP_NAME, page_icon="🌐", layout="wide", initial_sidebar_state="expanded")
with open("assets/style.css", encoding="utf-8") as _css:
    st.markdown(f"<style>{_css.read()}</style>", unsafe_allow_html=True)

store = HistoryStore()
st.session_state.setdefault("results", pd.DataFrame())
st.session_state.setdefault("youtube_results", [])
st.session_state.setdefault("youtube_report", None)
st.session_state.setdefault("last_task", None)
st.session_state.setdefault("field_version", 0)
st.session_state.setdefault("field_rows", [{"Field name": "title", "CSS selector (optional)": "", "Attribute (optional)": "text"}, {"Field name": "description", "CSS selector (optional)": "", "Attribute (optional)": "text"}, {"Field name": "url", "CSS selector (optional)": "", "Attribute (optional)": "href"}])

with st.sidebar:
    st.markdown("# 🌐 Universal\n### Data Scraper")
    section = st.radio("Workspace", ["Dashboard", "New Scraping Task", "YouTube Research", "Scraping History", "Export Center", "API Configuration", "Settings"], label_visibility="collapsed", key="navigation")
    st.divider()
    st.caption("Responsible collection · Public data only")
    st.caption("v1.0 · Local-first storage")

tasks = store.list_tasks()
successes = sum(t["status"] == "success" for t in tasks)
failures = sum(t["status"] == "failed" for t in tasks)
total_records = sum(t["record_count"] for t in tasks)

def metric_row(items):
    cols = st.columns(len(items))
    for col, (label, value, hint) in zip(cols, items):
        col.metric(label, value, hint)

def show_table(df: pd.DataFrame):
    if df.empty:
        st.info("Your scraped records will appear here.")
        return
    cleaned = clean_dataframe(df)
    q = st.text_input("Search results", key="table_search")
    if q:
        mask = cleaned.astype(str).apply(lambda col: col.str.contains(q, case=False, na=False)).any(axis=1)
        cleaned = cleaned[mask]
    with st.expander("Clean and shape data", expanded=False):
        c1, c2, c3 = st.columns(3)
        if c1.checkbox("Remove duplicate rows", key="clean_duplicates"):
            cleaned = cleaned.drop_duplicates()
        if c2.checkbox("Remove empty rows", key="clean_empty"):
            cleaned = cleaned.dropna(how="all")
        selected = c3.multiselect("Columns to show/export", list(cleaned.columns), default=list(cleaned.columns))
        cleaned = cleaned[selected]
        rename = st.text_input("Rename columns (JSON object, optional)", placeholder='{"title":"Article title"}')
        if rename.strip():
            try:
                cleaned = cleaned.rename(columns=json.loads(rename))
            except (ValueError, TypeError):
                st.warning("Enter valid JSON with old and new column names.")
    count = st.selectbox("Preview rows", [10, 25, 50, 100], index=0)
    st.dataframe(cleaned.head(count), use_container_width=True, hide_index=True)
    st.caption(f"{len(cleaned):,} records · {len(cleaned.columns)} fields")
    st.session_state["export_frame"] = cleaned

if section == "Dashboard":
    st.title("Your data collection workspace")
    st.write("Collect, inspect, clean, and export publicly accessible web data.")
    metric_row([("Total tasks", len(tasks), None), ("Successful", successes, None), ("Failed", failures, None), ("Records collected", f"{total_records:,}", None)])
    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("Recent activity")
        if tasks:
            recent = pd.DataFrame(tasks[:10])
            st.dataframe(recent[["created_at", "url", "status", "record_count"]], use_container_width=True, hide_index=True)
        else:
            st.info("No scraping tasks yet. Start a task to see activity here.")
    with right:
        st.subheader("Collection overview")
        if tasks:
            chart = pd.DataFrame({"Status": ["Successful", "Failed"], "Tasks": [successes, failures]})
            st.plotly_chart(px.pie(chart, names="Status", values="Tasks", hole=.62, color_discrete_sequence=["#2D9D78", "#E97969"]), use_container_width=True)
        else:
            st.markdown("<div class='empty-panel'>📊<br><b>Your overview will appear here</b><br>Complete your first task to see collection activity.</div>", unsafe_allow_html=True)
    st.button("＋  Create a scraping task", type="primary", on_click=lambda: st.session_state.update(navigation="New Scraping Task"))

elif section == "New Scraping Task":
    st.title("New scraping task")
    st.write("Describe the data you need. The extractor will inspect public page structure and propose a flexible extraction.")
    with st.form("scrape_form"):
        url = st.text_input("Website URL", placeholder="https://example.com/articles")
        instruction = st.text_area("What data do you want to extract?", placeholder="Extract article titles, summaries, authors, publication dates, and article links.", height=100)
        suggest_clicked = st.form_submit_button("Suggest fields from instructions")
        st.caption("Edit fields below. CSS selectors are optional; leaving them blank uses semantic page analysis.")
        fields_df = st.data_editor(pd.DataFrame(st.session_state.field_rows), num_rows="dynamic", use_container_width=True, key=f"field_editor_{st.session_state.field_version}")
        a, b, c = st.columns(3)
        max_records = a.number_input("Maximum records", min_value=1, max_value=500, value=50)
        max_pages = b.number_input("Maximum pages", min_value=1, max_value=10, value=1)
        timeout = c.number_input("Request timeout (seconds)", min_value=3, max_value=60, value=20)
        d, e, f = st.columns(3)
        delay = d.number_input("Delay between requests (seconds)", min_value=.5, max_value=30., value=2., step=.5)
        render = e.checkbox("Try browser rendering when content appears dynamic", value=True)
        obey_robots = f.checkbox("Respect robots.txt", value=True)
        submitted = st.form_submit_button("▶  Start scraping", type="primary", use_container_width=True)
    if suggest_clicked:
        proposed = suggest_fields(instruction)
        if proposed:
            st.session_state.field_rows = [{"Field name": x, "CSS selector (optional)": "", "Attribute (optional)": "text"} for x in proposed]
            st.session_state.field_version += 1
        st.rerun()
    if submitted:
        fields = []
        for row in fields_df.to_dict("records"):
            name = str(row.get("Field name", "")).strip()
            if name:
                fields.append({"name": name, "selector": str(row.get("CSS selector (optional)", "") or "").strip(), "attribute": str(row.get("Attribute (optional)", "text") or "text").strip()})
        st.session_state.field_rows = fields_df.to_dict("records")
        started = datetime.now().astimezone().isoformat(timespec="seconds")
        progress = st.progress(0, text="Checking address and page access…")
        try:
            scraper = UniversalScraper(timeout=int(timeout), delay=float(delay), obey_robots=obey_robots, render_dynamic=render)
            result = scraper.scrape(url, fields=fields, instructions=instruction, max_records=int(max_records), max_pages=int(max_pages), progress=lambda p, message: progress.progress(p, text=message))
            frame = pd.DataFrame(result.records)
            st.session_state.results = frame
            st.session_state.last_task = result
            store.save_task(url=result.final_url or url, status="success" if result.records else "failed", records=result.records, fields=[f["name"] for f in fields], method=result.method, error=result.message if not result.records else "")
            progress.progress(100, text="Complete")
            if result.records:
                st.success(f"Collected {len(frame)} records using {result.method}.")
            else:
                st.error(result.message or "No matching records were found. Review the fields or try a public page with accessible data.")
            st.caption(result.message)
        except (URLValidationError, ValueError) as exc:
            progress.empty()
            st.error(str(exc))
            store.save_task(url=url, status="failed", records=[], fields=[f["name"] for f in fields], method="none", error=str(exc))
        except Exception as exc:
            progress.empty()
            st.error(f"The task could not be completed: {exc}")
            store.save_task(url=url, status="failed", records=[], fields=[], method="unknown", error=str(exc))
    if not st.session_state.results.empty:
        st.subheader("Data preview")
        show_table(st.session_state.results)
        if st.button("Clear current results"):
            st.session_state.results = pd.DataFrame()
            st.session_state.pop("export_frame", None)
            st.rerun()
    st.caption("Collection follows robots.txt where enabled. This app does not bypass login, paywalls, CAPTCHA, or access controls.")

elif section == "YouTube Research":
    st.title("YouTube research")
    st.write("Search public YouTube videos through the official Data API, then optionally analyze the collected results with Gemini.")
    cfg = get_api_config()
    with st.form("youtube_search_form"):
        query = st.text_input("Topic or keywords", placeholder="For example: sustainable home gardening")
        limit = st.number_input("Maximum videos", min_value=1, max_value=100, value=25)
        analyze_with_gemini = st.checkbox(
            "Generate a Gemini report",
            value=cfg.gemini_configured,
            disabled=not cfg.gemini_configured,
        )
        search_submitted = st.form_submit_button("Search YouTube", type="primary")
    if not cfg.youtube_configured:
        st.info("Configure YOUTUBE_API_KEY in .streamlit/secrets.toml or the environment to search YouTube.")
    if not cfg.gemini_configured:
        st.caption("Gemini analysis is optional. Configure GEMINI_API_KEY to enable it.")

    if search_submitted:
        if not query.strip():
            st.error("Enter a topic or keywords to search.")
        elif not cfg.youtube_configured:
            st.error("YouTube Data API credentials are missing. Configure YOUTUBE_API_KEY and try again.")
        else:
            try:
                with st.spinner("Searching public YouTube results…"):
                    records = search_youtube(query, cfg.youtube_key, int(limit))
                st.session_state.youtube_results = records
                st.session_state.youtube_report = None
                store.save_task(
                    url=f"https://www.youtube.com/results?search_query={quote_plus(query.strip())}",
                    status="success" if records else "failed",
                    records=records,
                    fields=list(records[0]) if records else [],
                    method="official YouTube Data API v3",
                    error="" if records else "No public video results were returned.",
                )
                if analyze_with_gemini and cfg.gemini_configured and records:
                    try:
                        with st.spinner("Generating a Gemini report from the collected results…"):
                            st.session_state.youtube_report = analyze_youtube_results(records, cfg.gemini_key)
                    except GeminiAnalysisError as exc:
                        st.warning(f"YouTube search succeeded, but Gemini analysis could not be completed: {exc}")
                if records:
                    st.success(f"Collected {len(records)} public video results.")
                else:
                    st.info("YouTube returned no public video results for that search.")
            except YouTubeAPIError as exc:
                st.error(str(exc))

    youtube_results = st.session_state.youtube_results
    if youtube_results:
        st.subheader("Collected videos")
        st.dataframe(pd.DataFrame(youtube_results), use_container_width=True)
        st.caption("Missing statistics indicate the metric was not returned publicly by YouTube.")

        with st.expander("Video thumbnails", expanded=True):
            preview_cols = st.columns(3)
            for index, record in enumerate(youtube_results[:9]):
                column = preview_cols[index % len(preview_cols)]
                if record.get("thumbnail"):
                    column.image(
                        record["thumbnail"],
                        caption=record.get("title") or "YouTube video",
                        alt=record.get("title") or "YouTube video thumbnail",
                    )
                if record.get("url"):
                    column.link_button(
                        "Open video",
                        record["url"],
                        key=f"youtube_open_{index}",
                    )

        csv_payload, csv_mime, csv_ext = build_export(pd.DataFrame(youtube_results), "csv")
        json_payload, json_mime, json_ext = build_export(pd.DataFrame(youtube_results), "json")
        export_cols = st.columns(2)
        export_cols[0].download_button(
            "Download video results (CSV)",
            csv_payload,
            f"youtube_results.{csv_ext}",
            csv_mime,
        )
        export_cols[1].download_button(
            "Download video results (JSON)",
            json_payload,
            f"youtube_results.{json_ext}",
            json_mime,
        )

    report = st.session_state.youtube_report
    if report:
        st.subheader("Gemini analysis")
        st.write(report["summary"])
        st.caption(report["scope_note"])
        st.json(report)
        report_payload = json.dumps(report, ensure_ascii=False, indent=2)
        st.download_button(
            "Download Gemini report",
            report_payload,
            "youtube_report.json",
            "application/json",
        )

elif section == "Scraping History":
    st.title("Scraping history")
    if not tasks:
        st.info("Completed tasks and their results will appear here.")
    for task in tasks:
        with st.expander(f"{task['created_at']}  ·  {task['url']}  ·  {task['status']}  ·  {task['record_count']} records"):
            st.write(f"Method: {task['method']} · Fields: {', '.join(task['fields']) or '—'}")
            if task["error"]:
                st.error(task["error"])
            data = store.get_records(task["id"])
            if data:
                st.dataframe(pd.DataFrame(data).head(25), use_container_width=True, hide_index=True)
                for fmt in ["csv", "xlsx", "json", "txt", "html", "xml"]:
                    payload, mime, ext = build_export(pd.DataFrame(data), fmt)
                    st.download_button(f"Download {fmt.upper()}", payload, f"task_{task['id']}.{ext}", mime, key=f"hist_{task['id']}_{fmt}")
            if task["status"] == "failed" and st.button("Retry failed task", key=f"retry_{task['id']}"):
                try:
                    retry_fields=[{"name":name,"selector":"","attribute":"text"} for name in task["fields"]]
                    retry=UniversalScraper(timeout=20,delay=2,obey_robots=True).scrape(task["url"],retry_fields,max_records=50,max_pages=1)
                    store.save_task(url=retry.final_url or task["url"],status="success" if retry.records else "failed",records=retry.records,fields=task["fields"],method=retry.method,error=retry.message if not retry.records else "")
                    st.session_state.results=pd.DataFrame(retry.records)
                    st.success(f"Retry complete: {len(retry.records)} records collected.")
                except Exception as exc:
                    st.error(f"Retry could not be completed: {exc}")

elif section == "Export Center":
    st.title("Export center")
    st.write("Choose a format and download the current result set or a saved task from history.")
    available = store.list_tasks(with_records=True)
    current_export = st.session_state.get("export_frame", st.session_state.results)
    choices = {f"Current results ({len(current_export)} records)": None}
    choices.update({f"{x['created_at']} · {x['url']} ({x['record_count']})": x["id"] for x in available})
    choice = st.selectbox("Dataset", list(choices))
    frame = current_export if choices[choice] is None else pd.DataFrame(store.get_records(choices[choice]))
    if not frame.empty:
        columns = st.multiselect("Columns", list(frame.columns), default=list(frame.columns))
        subset = frame[columns]
        fmt = st.selectbox("File format", ["CSV", "Excel (.xlsx)", "JSON", "TXT", "HTML", "XML"])
        filename = st.text_input("Filename", "scraped_data")
        fmt_key = {"CSV":"csv", "Excel (.xlsx)":"xlsx", "JSON":"json", "TXT":"txt", "HTML":"html", "XML":"xml"}[fmt]
        payload, mime, ext = build_export(subset, fmt_key)
        st.download_button("⬇  Download dataset", payload, f"{filename.strip() or 'scraped_data'}.{ext}", mime, type="primary")
    else:
        st.info("There are no records to export yet. Start a scraping task or select a saved task.")

elif section == "API Configuration":
    st.title("API configuration")
    st.write("Credentials are read on the server from Streamlit secrets or environment variables and are never included in exports.")
    cfg = get_api_config()
    for label, value, note in [
        ("YouTube Data API v3", cfg.youtube_configured, "Public video search and video/channel details. Google project quota limits apply."),
        ("Google Gemini", cfg.gemini_configured, "Optional analysis of the YouTube results collected by this app."),
    ]:
        with st.container(border=True):
            st.subheader(label)
            st.write("Configured" if value else "Not configured")
            st.caption(note)
    st.markdown("Add credentials to `.streamlit/secrets.toml` (recommended):")
    st.code('YOUTUBE_API_KEY = ""\nGEMINI_API_KEY = ""', language="toml")
    st.caption("Environment variables with the same names are supported as a fallback. Restart the app after changing credentials.")

else:
    st.title("Settings")
    st.write("Local application preferences and safety limits.")
    st.text_input("Database location", "scraper_history.db", disabled=True)
    st.number_input("Maximum records per task", 1, 500, 50, disabled=True)
    st.number_input("Minimum request delay (seconds)", .5, 30., 2., disabled=True)
    st.checkbox("Block localhost, private, and internal network addresses", value=True, disabled=True)
    st.caption("These safe defaults apply to every task.")

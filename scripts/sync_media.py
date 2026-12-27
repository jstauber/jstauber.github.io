#!/usr/bin/env python3
"""
Automated Public Media Appearances Sync Pipeline
================================================
Combines curated, URL-verified television and press appearances in
`data/media_appearances.yml` with automated Google News RSS discovery across
Czech grammatical declensions ("Jakub Stauber", "Jakuba Staubera",
"Jakubem Stauberem", "Jakubu Stauberovi") and English queries.

Applies strict academic/political context filtering so non-academic namesakes
are never ingested.

Outputs:
  - data/media_appearances.json
  - _generated/media_list.html    (Interactive filterable Media page ledger)
  - _generated/recent_media.html  (Homepage recent media dispatches)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
GEN_DIR = ROOT_DIR / "_generated"
UA = "JakubStauberAcademicSite/2.0 (https://jstauber.github.io)"

CONTEXT_KEYWORDS = (
    "politolog",
    "fsv",
    "univerzit",
    "charles university",
    "ips",
    "čt24",
    "studio 6",
    "studio čt24",
    "kofroň",
    "stran",
    "volb",
    "vlád",
    "koali",
    "ods",
    "pirát",
    "top 09",
    "ano",
    "sněmov",
    "prezident",
)

TRUSTED_OUTLETS = (
    "čt24",
    "česká televize",
    "irozhlas",
    "český rozhlas",
    "seznam zprávy",
    "deník n",
    "aktuálně.cz",
    "hospodářské noviny",
    "novinky.cz",
    "info.cz",
    "tn.cz",
    "respekt",
    "idnes.cz",
    "lidovky.cz",
)


def normalize_title(t: str) -> str:
    # Strip trailing " - Outlet" from RSS titles before comparing
    base = re.split(r"\s+[-—|]\s+", t)[0]
    return re.sub(r"[^a-z0-9áčďéěíňóřšťúůýž]+", "", base.lower())[:55]


def fetch_google_news_rss() -> list[dict[str, Any]]:
    queries = [
        ('"Jakub Stauber"', "cs", "CZ"),
        ('"Jakuba Staubera"', "cs", "CZ"),
        ('"Jakubem Stauberem"', "cs", "CZ"),
        ('"Jakubu Stauberovi"', "cs", "CZ"),
        ('"Jakub Stauber" "Charles University"', "en-US", "US"),
    ]
    discovered: list[dict[str, Any]] = []
    for q, hl, gl in queries:
        enc_q = urllib.parse.quote(q)
        ceid = f"{gl}:{hl.split('-')[0]}"
        url = f"https://news.google.com/rss/search?q={enc_q}&hl={hl}&gl={gl}&ceid={ceid}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall("./channel/item"):
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                desc = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
                source_el = item.find("source")
                outlet = (source_el.text or "").strip() if source_el is not None else "Press"

                blob = f"{raw_title} {outlet} {desc}".lower()
                if not any(kw in blob for kw in CONTEXT_KEYWORDS) and not any(out in outlet.lower() for out in TRUSTED_OUTLETS):
                    continue
                # Reject obvious non-political local items (e.g. birth notices)
                if "miminka" in blob or "porodnice" in blob:
                    continue

                try:
                    dt = parsedate_to_datetime(pub_date).strftime("%Y-%m-%d")
                except Exception:
                    continue

                clean_title = re.sub(r"\s+-\s+" + re.escape(outlet) + r"$", "", raw_title).strip()
                fmt = "tv" if ("studio" in blob or "česká televize" in outlet.lower()) else "online"
                discovered.append(
                    {
                        "date": dt,
                        "outlet": outlet,
                        "format": fmt,
                        "language": "en" if hl.startswith("en") else "cs",
                        "title": clean_title,
                        "topic": "Automated media mention tracked via Google News RSS",
                        "url": link,
                        "auto_discovered": True,
                    }
                )
        except Exception as exc:
            print(f"[WARN] RSS query failed for {q}: {exc}")
    return discovered


def sig_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", normalize_title(text))
        if len(tok) >= 4
    }


CZECH_MONTHS_GEN = {
    "ledna": 1, "února": 2, "března": 3, "dubna": 4, "května": 5, "června": 6,
    "července": 7, "srpna": 8, "září": 9, "října": 10, "listopadu": 11, "prosince": 12,
}


def extract_czech_broadcast_date(title: str, fallback_year: int | None) -> str | None:
    m = re.search(r"(\d{1,2})\.\s*([a-záčďéěíňóřšťúůýž]+)(?:\s+(\d{4}))?", title.lower())
    if not m:
        return None
    day = int(m.group(1))
    month = CZECH_MONTHS_GEN.get(m.group(2))
    if not month:
        return None
    year = int(m.group(3)) if m.group(3) else fallback_year
    if not year:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def is_duplicate_rss(rss_item: dict[str, Any], existing_items: list[dict[str, Any]]) -> bool:
    rss_tokens = sig_tokens(rss_item.get("title", ""))
    rss_outlet = (rss_item.get("outlet") or "").lower()
    rss_date_str = rss_item.get("date") or ""
    try:
        rss_dt = datetime.strptime(rss_date_str, "%Y-%m-%d").date()
    except Exception:
        rss_dt = None

    rss_bcast_date = extract_czech_broadcast_date(
        rss_item.get("title", ""), rss_dt.year if rss_dt else None
    )

    for ex in existing_items:
        if rss_bcast_date and ex.get("date") == rss_bcast_date and ex.get("format") == "tv":
            return True
        ex_tokens = sig_tokens(ex.get("title", ""))
        overlap = len(rss_tokens & ex_tokens)
        if rss_tokens and ex_tokens:
            sim = overlap / max(1, min(len(rss_tokens), len(ex_tokens)))
            if sim >= 0.45:
                return True
        ex_outlet = (ex.get("outlet") or "").lower()
        same_outlet = bool(
            rss_outlet
            and ex_outlet
            and (rss_outlet in ex_outlet or ex_outlet in rss_outlet)
        )
        if same_outlet and rss_dt and ex.get("date") and overlap >= 2:
            try:
                ex_dt = datetime.strptime(ex["date"], "%Y-%m-%d").date()
                if abs((rss_dt - ex_dt).days) <= 4:
                    return True
            except Exception:
                pass
    return False


def merge_appearances(do_fetch: bool) -> dict[str, Any]:
    yml_path = DATA_DIR / "media_appearances.yml"
    cfg = yaml.safe_load(yml_path.read_text(encoding="utf-8")) if yml_path.exists() else {}
    curated: list[dict[str, Any]] = cfg.get("appearances") or []

    excluded = [t.lower() for t in cfg.get("exclude_titles") or []]

    by_key: dict[str, dict[str, Any]] = {}
    seen_urls: set[str] = set()

    for item in curated:
        tkey = normalize_title(item["title"])
        by_key[tkey] = dict(item)
        seen_urls.add(item["url"])

    if do_fetch:
        for rss_item in fetch_google_news_rss():
            if any(t in rss_item["title"].lower() for t in excluded):
                continue
            tkey = normalize_title(rss_item["title"])
            # Skip if already covered by curated entry on same topic/date window
            if tkey in by_key or rss_item["url"] in seen_urls:
                continue
            # Also avoid duplicate ODS congress clip already linked to canonical CT24 article
            if "ods" in rss_item["title"].lower() and any("ods" in x["title"].lower() for x in curated):
                continue
            if is_duplicate_rss(rss_item, list(by_key.values())):
                continue
            by_key[tkey] = rss_item
            seen_urls.add(rss_item["url"])

    merged = sorted(by_key.values(), key=lambda x: x.get("date", ""), reverse=True)
    return {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_count": len(merged),
        "tv_count": sum(1 for x in merged if x.get("format") == "tv"),
        "podcast_count": sum(1 for x in merged if x.get("format") == "podcast"),
        "online_count": sum(1 for x in merged if x.get("format") not in ("tv", "podcast")),
        "appearances": merged,
    }


def render_html_includes(catalog: dict[str, Any]) -> None:
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    items = catalog["appearances"]

    def render_row(it: dict[str, Any]) -> str:
        date = html.escape(it.get("date", ""))
        outlet = html.escape(it.get("outlet", ""))
        fmt = it.get("format", "online")
        if fmt == "tv":
            fmt_label = "TV / VIDEO BROADCAST"
            btn_label = "Open Broadcast"
        elif fmt == "podcast":
            fmt_label = "PODCAST / VIDEO DISCUSSION"
            btn_label = "Listen / Watch Episode"
        else:
            fmt_label = "ONLINE & PRINT PRESS"
            btn_label = "Open Article"
        title = html.escape(it.get("title", ""))
        topic = html.escape(it.get("topic", ""))
        url = html.escape(it.get("url", "#"))
        alt_url = it.get("alt_url")
        alt_label = html.escape(it.get("alt_label", "Alternate Link"))
        alt_btn = (
            f' <a class="pub-btn" href="{html.escape(alt_url)}" target="_blank" rel="noopener"><i class="bi bi-play-circle"></i> {alt_label}</a>'
            if alt_url
            else ""
        )
        search_blob = html.escape(f"{title} {outlet} {topic} {date}".lower())

        return f"""
<article class="pub-card media-row" data-format="{html.escape(fmt)}" data-search="{search_blob}">
  <div class="pub-year-col">
    <span class="pub-year-pill">{date}</span>
  </div>
  <div class="pub-body-col">
    <div class="ledger-meta" style="margin-bottom:4px;"><span style="color:var(--color-accent);">{outlet}</span> · {fmt_label}</div>
    <h3 class="pub-title"><a href="{url}" target="_blank" rel="noopener">{title}</a></h3>
    <div class="pub-authors" style="margin-bottom:8px;">{topic}</div>
    <div class="pub-actions">
      <a class="pub-btn" href="{url}" target="_blank" rel="noopener"><i class="bi bi-box-arrow-up-right"></i> {btn_label}</a>{alt_btn}
    </div>
  </div>
</article>
""".strip()

    all_rows = "\n".join(render_row(it) for it in items)
    media_page_html = f"""```{{=html}}
<div class="pub-controls-panel">
  <div class="pub-search-row">
    <div class="pub-search-input-wrap">
      <i class="bi bi-search"></i>
      <input type="search" id="media-search-input" placeholder="Search media appearances by topic, party, election, podcast, or outlet..." aria-label="Search media appearances" style="width:100%;height:40px;padding:0 16px 0 40px;border:1px solid var(--color-border-strong);border-radius:var(--radius-sm);background-color:var(--color-surface-raised);color:var(--color-ink);font-family:var(--font-sans);font-size:0.94rem;">
    </div>
  </div>
  <div class="pub-filter-pills" role="tablist" aria-label="Filter media appearances by format">
    <button type="button" class="pub-filter-pill media-filter-pill active" data-mfilter="all">All Appearances ({catalog['total_count']})</button>
    <button type="button" class="pub-filter-pill media-filter-pill" data-mfilter="tv">TV &amp; Studio Broadcasts ({catalog['tv_count']})</button>
    <button type="button" class="pub-filter-pill media-filter-pill" data-mfilter="podcast">Podcasts ({catalog['podcast_count']})</button>
    <button type="button" class="pub-filter-pill media-filter-pill" data-mfilter="online">Online &amp; Print Analysis ({catalog['online_count']})</button>
  </div>
  <div class="pub-sync-status">
    <span><i class="bi bi-broadcast"></i> Curated archive + weekly automated Google News RSS tracker · Last verified: {catalog['updated_at']}</span>
    <span id="media-visible-count">SHOWING {catalog['total_count']} OF {catalog['total_count']}</span>
  </div>
</div>

<div id="media-catalog-container" class="pub-list">
{all_rows}
</div>

<script>
document.addEventListener("DOMContentLoaded", function () {{
  const input = document.getElementById("media-search-input");
  const pills = document.querySelectorAll(".media-filter-pill");
  const wrap = document.getElementById("media-catalog-container");
  const countEl = document.getElementById("media-visible-count");
  if (!wrap) return;
  const rows = Array.from(wrap.querySelectorAll(".media-row"));
  let activeFmt = "all";

  function applyMediaFilter() {{
    const q = (input ? input.value : "").trim().toLowerCase();
    let shown = 0;
    rows.forEach(function (r) {{
      const fmt = r.getAttribute("data-format");
      const blob = r.getAttribute("data-search") || "";
      const okFmt = activeFmt === "all" || fmt === activeFmt;
      const okQ = !q || blob.indexOf(q) !== -1;
      if (okFmt && okQ) {{
        r.style.display = "";
        shown++;
      }} else {{
        r.style.display = "none";
      }}
    }});
    if (countEl) countEl.textContent = "SHOWING " + shown + " OF " + rows.length;
  }}

  pills.forEach(function (p) {{
    p.addEventListener("click", function () {{
      pills.forEach(function (x) {{ x.classList.remove("active"); }});
      p.classList.add("active");
      activeFmt = p.getAttribute("data-mfilter") || "all";
      applyMediaFilter();
    }});
  }});
  if (input) input.addEventListener("input", applyMediaFilter);
}});
</script>
```
"""
    (GEN_DIR / "media_list.html").write_text(media_page_html, encoding="utf-8")

    # Compact recent 3 appearances for Homepage (one-line ledger; full topics on media.html)
    recent_rows = []
    # Only hand-verified entries reach the homepage; automatic finds stay on media.html
    for it in [x for x in items if not x.get("auto_discovered")][:3]:
        recent_rows.append(
            f'<div class="news-item">'
            f'<span class="news-date">{html.escape(it["date"])}</span>'
            f'<span class="news-text"><strong>{html.escape(it["outlet"])}:</strong> '
            f'<a href="{html.escape(it["url"])}" target="_blank" rel="noopener">{html.escape(it["title"])}</a></span>'
            f"</div>"
        )
    recent_html = "```{=html}\n<div class=\"news-list\">\n" + "\n".join(recent_rows) + "\n</div>\n```\n"
    (GEN_DIR / "recent_media.html").write_text(recent_html, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Query live Google News RSS for new media mentions")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    catalog = merge_appearances(do_fetch=args.fetch)

    out_json = DATA_DIR / "media_appearances.json"
    out_json.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {out_json} ({catalog['total_count']} verified media appearances)")

    render_html_includes(catalog)
    print(f"[OK] Wrote Quarto media HTML includes in {GEN_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

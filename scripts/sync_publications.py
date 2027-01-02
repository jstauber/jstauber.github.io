#!/usr/bin/env python3
"""
Automated Academic Publication & Metrics Sync Pipeline for Jakub Stauber
=========================================================================
Fetches live publications, DOIs, citation counts, h-index, Open Access links,
abstracts, and volume/issue/page metadata from:
  1. ORCID Public API (0000-0002-5548-5178)
  2. OpenAlex API (author profile + works + citation metrics)
  3. CrossRef REST API (authoritative volume, issue, pages, BibTeX metadata)
  4. Local manual overrides / datasets / chapters (data/manual_publications.yml)

Outputs:
  - data/publications.json   (structured catalog + bibliometric summary)
  - references.bib           (clean BibTeX file downloadable by visitors)
  - _generated/publications_list.html (interactive filterable UI fragment)
  - _generated/featured_publications.html (homepage selected publications)
  - _generated/publications_summary.html (counts, citations and h-index in one sentence)
  - _generated/scholar_meta.html (Google Scholar Highwire Press + JSON-LD tags)
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

ORCID_ID = "0000-0002-5548-5178"
USER_AGENT = "JakubStauberAcademicSite/2.0 (https://jstauber.github.io; mailto:jakub.stauber@fsv.cuni.cz)"
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
GEN_DIR = ROOT_DIR / "_generated"


def http_get_json(url: str, accept: str = "application/json", retries: int = 3) -> Any | None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
        },
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            print(f"[WARN] HTTP {exc.code} fetching {url}", file=sys.stderr)
            return None
        except Exception as exc:
            if attempt < retries - 1:
                time.sleep(1.0 * (attempt + 1))
                continue
            print(f"[WARN] Failed fetching {url}: {exc}", file=sys.stderr)
            return None
    return None


def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    d = doi.strip()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d, flags=re.IGNORECASE)
    d = re.sub(r"^doi:\s*", "", d, flags=re.IGNORECASE)
    return d.strip().lower() or None


def normalize_title_key(title: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "", title.lower())
    return cleaned[:90]


def clean_html_tags(text: str | None) -> str:
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", html.unescape(no_tags)).strip()


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    positions: dict[int, str] = {}
    for word, pos_list in inverted_index.items():
        for pos in pos_list:
            positions[pos] = word
    if not positions:
        return ""
    ordered = [positions[i] for i in sorted(positions.keys())]
    return clean_html_tags(" ".join(ordered))


def fetch_orcid_works(orcid_id: str) -> list[dict[str, Any]]:
    print(f"[INFO] Querying ORCID works for {orcid_id}...")
    data = http_get_json(f"https://pub.orcid.org/v3.0/{orcid_id}/works", accept="application/orcid+json")
    if not data:
        return []
    works: list[dict[str, Any]] = []
    for group in data.get("group", []):
        summaries = group.get("work-summary", [])
        if not summaries:
            continue
        summary = summaries[0]
        title = (
            ((summary.get("title") or {}).get("title") or {}).get("value")
            or ""
        ).strip()
        if not title:
            continue
        pub_date = summary.get("publication-date") or {}
        year_val = ((pub_date.get("year") or {}).get("value"))
        year = int(year_val) if year_val and str(year_val).isdigit() else None
        journal = ((summary.get("journal-title") or {}).get("value") or "").strip()
        work_type = (summary.get("type") or "journal-article").lower()

        # Skip unpublished oral conference talks / public speeches pushed by institutional OBD
        if work_type in ("public-speech", "lecture-speech", "conference-poster", "conference-abstract"):
            continue

        ext_ids = ((group.get("external-ids") or {}).get("external-id")) or []
        doi = None
        has_isbn = False
        for ext in ext_ids:
            etype = (ext.get("external-id-type") or "").lower()
            if etype == "doi" and not doi:
                doi = normalize_doi(ext.get("external-id-value"))
            elif etype == "isbn":
                has_isbn = True

        category = "article"
        if "book-chapter" in work_type or "chapter" in work_type or (work_type == "other" and has_isbn):
            category = "chapter"
        elif "data" in work_type:
            category = "dataset"
        elif "preprint" in work_type or "working-paper" in work_type:
            category = "working-paper"
        elif work_type == "other" and not doi:
            continue

        works.append(
            {
                "title": clean_html_tags(title),
                "year": year,
                "venue": clean_html_tags(journal),
                "doi": doi,
                "category": category,
                "source": "orcid",
            }
        )
    print(f"[INFO] Found {len(works)} works on ORCID.")
    return works


def fetch_openalex_profile_and_works(orcid_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    print(f"[INFO] Querying OpenAlex author profile for ORCID {orcid_id}...")
    author_data = http_get_json(f"https://api.openalex.org/authors/https://orcid.org/{orcid_id}")
    metrics: dict[str, Any] = {
        "openalex_id": None,
        "works_count": 0,
        "cited_by_count": 0,
        "h_index": 0,
        "i10_index": 0,
    }
    if not author_data:
        return metrics, []

    author_id = author_data.get("id", "")
    short_id = author_id.rstrip("/").split("/")[-1]
    summary_stats = author_data.get("summary_stats") or {}
    metrics = {
        "openalex_id": author_id,
        "works_count": author_data.get("works_count", 0),
        "cited_by_count": author_data.get("cited_by_count", 0),
        "h_index": summary_stats.get("h_index", 0),
        "i10_index": summary_stats.get("i10_index", 0),
    }

    works_url = f"https://api.openalex.org/works?filter=authorships.author.id:{short_id}&per-page=100&sort=publication_year:desc"
    works_resp = http_get_json(works_url)
    results = (works_resp or {}).get("results", [])
    parsed_works: list[dict[str, Any]] = []
    for w in results:
        title = clean_html_tags(w.get("display_name") or w.get("title") or "")
        if not title:
            continue
        doi = normalize_doi(w.get("doi"))
        year = w.get("publication_year")
        biblio = w.get("biblio") or {}
        primary_loc = w.get("primary_location") or {}
        source_obj = primary_loc.get("source") or {}
        venue = clean_html_tags(source_obj.get("display_name") or "")

        authors = []
        seen_authors: set[str] = set()
        for auth in w.get("authorships") or []:
            name = ((auth.get("author") or {}).get("display_name") or "").strip()
            if name and name.lower() not in seen_authors:
                seen_authors.add(name.lower())
                authors.append(name)

        first_page = biblio.get("first_page") or ""
        last_page = biblio.get("last_page") or ""
        pages = f"{first_page}–{last_page}" if first_page and last_page and first_page != last_page else first_page

        oa = w.get("open_access") or {}
        oa_url = oa.get("oa_url") if oa.get("is_oa") else None

        w_type = (w.get("type") or "article").lower()
        category = "article"
        if "book-chapter" in w_type or "chapter" in w_type:
            category = "chapter"
        elif "dataset" in w_type:
            category = "dataset"
        elif "preprint" in w_type:
            category = "working-paper"

        abstract = reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
        topics = [
            (t.get("display_name") or "").strip()
            for t in (w.get("topics") or [])[:3]
            if t.get("display_name")
        ]

        parsed_works.append(
            {
                "title": title,
                "authors": authors,
                "year": year,
                "venue": venue,
                "volume": biblio.get("volume") or "",
                "issue": biblio.get("issue") or "",
                "pages": pages,
                "doi": doi,
                "oa_url": oa_url,
                "is_oa": bool(oa.get("is_oa")),
                "cited_by_count": w.get("cited_by_count", 0),
                "abstract": abstract,
                "category": category,
                "openalex_id": w.get("id"),
                "auto_topics": topics,
            }
        )
    print(f"[INFO] Found {len(parsed_works)} works on OpenAlex.")
    return metrics, parsed_works


def fetch_crossref_doi(doi: str) -> dict[str, Any] | None:
    encoded = urllib.parse.quote(doi, safe="")
    resp = http_get_json(f"https://api.crossref.org/works/{encoded}")
    if not resp or "message" not in resp:
        return None
    msg = resp["message"]
    titles = msg.get("title") or []
    title = clean_html_tags(titles[0]) if titles else ""

    authors = []
    seen_cr_authors: set[str] = set()
    for a in msg.get("author") or []:
        given = (a.get("given") or "").strip()
        family = (a.get("family") or "").strip()
        full = f"{given} {family}".strip()
        if full and full.lower() not in seen_cr_authors:
            seen_cr_authors.add(full.lower())
            authors.append(full)

    containers = msg.get("container-title") or []
    venue = clean_html_tags(containers[0]) if containers else ""

    # Prefer print publication year when volume/issue exist, else online/issued
    year = None
    for date_field in ("published-print", "issued", "published-online", "created"):
        parts = ((msg.get(date_field) or {}).get("date-parts") or [[]])[0]
        if parts and isinstance(parts[0], int):
            year = parts[0]
            break

    pages = (msg.get("page") or "").replace("-", "–")
    abstract = clean_html_tags(msg.get("abstract") or "")

    return {
        "title": title,
        "authors": authors,
        "year": year,
        "venue": venue,
        "volume": str(msg.get("volume") or ""),
        "issue": str(msg.get("issue") or ""),
        "pages": pages,
        "abstract": abstract,
        "crossref_type": msg.get("type") or "",
    }


def make_slug(authors: list[str], year: int | None, title: str) -> str:
    first_author = "stauber"
    if authors:
        parts = authors[0].split()
        first_author = re.sub(r"[^a-z0-9]", "", parts[-1].lower()) or "stauber"
    yr = str(year or "nd")
    words = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in title.split() if len(w) > 3]
    keyword = words[0] if words else "work"
    return f"{first_author}{yr}{keyword}"


def build_bibtex(entry: dict[str, Any]) -> str:
    cat = entry.get("category", "article")
    bib_type = "article"
    if cat == "chapter":
        bib_type = "incollection"
    elif cat == "dataset":
        bib_type = "misc"

    cite_key = entry.get("cite_key") or make_slug(entry.get("authors", []), entry.get("year"), entry.get("title", ""))
    authors_bib = " and ".join(entry.get("authors") or ["Jakub Stauber"])
    fields = [
        ("author", authors_bib),
        ("title", entry.get("title", "")),
        ("year", str(entry.get("year") or "")),
    ]
    if bib_type == "article" and entry.get("venue"):
        fields.append(("journal", entry["venue"]))
    elif bib_type == "incollection" and entry.get("venue"):
        fields.append(("booktitle", entry["venue"]))
    elif entry.get("venue"):
        fields.append(("howpublished", entry["venue"]))

    if entry.get("volume"):
        fields.append(("volume", str(entry["volume"])))
    if entry.get("issue"):
        fields.append(("number", str(entry["issue"])))
    if entry.get("pages"):
        fields.append(("pages", str(entry["pages"]).replace("–", "--")))
    if entry.get("doi"):
        fields.append(("doi", entry["doi"]))
        fields.append(("url", f"https://doi.org/{entry['doi']}"))
    elif entry.get("download_url"):
        fields.append(("url", entry["download_url"]))

    lines = [f"@{bib_type}{{{cite_key},"]
    for k, v in fields:
        if v:
            lines.append(f"  {k} = {{{v}}},")
    lines.append("}")
    return "\n".join(lines)


def format_coauthors(authors: list[str]) -> str:
    """'With X and Y', or an empty string for work by Jakub Stauber alone."""
    others = [html.escape(a) for a in authors if "stauber" not in a.lower()]
    if not others:
        return ""
    names = others[0] if len(others) == 1 else ", ".join(others[:-1]) + f" and {others[-1]}"
    return f"With {names}. "


def should_skip_duplicate_or_thesis(entry: dict[str, Any]) -> bool:
    title_low = (entry.get("title") or "").lower()
    venue_low = (entry.get("venue") or "").lower()
    doi_low = (entry.get("doi") or "").lower()
    abs_low = (entry.get("abstract") or "").lower()
    # Skip Figshare replication supplements as standalone articles (they are linked as replication badges)
    if "figshare" in doi_low or "supplement" in title_low or "replication data" in title_low:
        return True
    # Skip dissertations / theses / grey literature deposits
    if (
        "habilitation" in venue_low
        or "dissertation" in venue_low
        or "grey literature" in venue_low
        or "this dissertation" in abs_low
        or "this thesis examines" in abs_low
        or title_low.startswith("vzorce institucionalizace politických stran")
        or title_low.startswith("nové politické strany pohledem teorie institucionalizace")
    ):
        return True
    return False


def merge_catalog() -> dict[str, Any]:
    manual_cfg_path = DATA_DIR / "manual_publications.yml"
    manual_cfg = yaml.safe_load(manual_cfg_path.read_text(encoding="utf-8")) if manual_cfg_path.exists() else {}
    overrides: dict[str, dict[str, Any]] = {
        k.lower(): v for k, v in (manual_cfg.get("overrides") or {}).items()
    }
    manual_entries: list[dict[str, Any]] = manual_cfg.get("manual_entries") or []

    orcid_works = fetch_orcid_works(ORCID_ID)
    metrics, openalex_works = fetch_openalex_profile_and_works(ORCID_ID)

    by_doi: dict[str, dict[str, Any]] = {}
    by_title: dict[str, dict[str, Any]] = {}

    def upsert(item: dict[str, Any]) -> None:
        if should_skip_duplicate_or_thesis(item):
            return
        doi = normalize_doi(item.get("doi"))
        if doi:
            item["doi"] = doi
        tkey = normalize_title_key(item.get("title", ""))
        existing = (by_doi.get(doi) if doi else None) or by_title.get(tkey)

        if not existing:
            rec = dict(item)
            if doi:
                by_doi[doi] = rec
            if tkey:
                by_title[tkey] = rec
            return

        # Prefer more complete venue details (e.g. manual chapter editors/publisher over bare book title)
        if item.get("venue") and (
            not existing.get("venue")
            or (item.get("category") == "chapter" and len(item["venue"]) > len(existing.get("venue", "")))
        ):
            existing["venue"] = item["venue"]
        for field in ("title", "volume", "issue", "pages", "oa_url", "abstract", "download_url", "replication_url", "openalex_id"):
            if item.get(field) and not existing.get(field):
                existing[field] = item[field]
        if item.get("authors") and (not existing.get("authors") or len(item["authors"]) > len(existing["authors"])):
            existing["authors"] = item["authors"]
        if item.get("year") and not existing.get("year"):
            existing["year"] = item["year"]
        if item.get("cited_by_count", 0) > existing.get("cited_by_count", 0):
            existing["cited_by_count"] = item["cited_by_count"]
        if item.get("is_oa"):
            existing["is_oa"] = True
        if item.get("featured"):
            existing["featured"] = True
        if item.get("category") and existing.get("category") in (None, "article") and item["category"] != "article":
            existing["category"] = item["category"]
        if item.get("tags"):
            merged_tags = list(dict.fromkeys((existing.get("tags") or []) + item["tags"]))
            existing["tags"] = merged_tags
        if doi and not existing.get("doi"):
            existing["doi"] = doi
            by_doi[doi] = existing

    # Seed from OpenAlex first (richest citation + OA + authors), then ORCID, then manual
    for w in openalex_works:
        upsert(w)
    for w in orcid_works:
        upsert(w)
    for m in manual_entries:
        upsert(m)

    # Also ensure every DOI mentioned in overrides is fetched even if ORCID/OpenAlex lagged
    for ov_doi in overrides:
        if "/" in ov_doi and ov_doi not in by_doi:
            upsert({"doi": ov_doi, "title": ov_doi, "category": "article"})

    # Deduplicate unique records
    unique_records: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for rec in list(by_doi.values()) + list(by_title.values()):
        if id(rec) not in seen_ids:
            seen_ids.add(id(rec))
            unique_records.append(rec)

    # Enrich DOI records with authoritative CrossRef metadata (fixes 0(0) ahead-of-print issues!)
    print(f"[INFO] Enriching {len(unique_records)} unique records via CrossRef...")
    for rec in unique_records:
        doi = rec.get("doi")
        if doi and not doi.startswith("10.17605/osf.io"):
            cr = fetch_crossref_doi(doi)
            if cr:
                if cr.get("title") and (rec.get("title") == doi or len(cr["title"]) >= len(rec.get("title", "")) - 5):
                    rec["title"] = cr["title"]
                if cr.get("authors"):
                    rec["authors"] = cr["authors"]
                if cr.get("venue"):
                    rec["venue"] = cr["venue"]
                if cr.get("volume"):
                    rec["volume"] = cr["volume"]
                if cr.get("issue"):
                    rec["issue"] = cr["issue"]
                if cr.get("pages"):
                    rec["pages"] = cr["pages"]
                if cr.get("year"):
                    rec["year"] = cr["year"]
                if cr.get("abstract") and not rec.get("abstract"):
                    rec["abstract"] = cr["abstract"]

        # Apply manual overrides
        if doi and doi in overrides:
            ov = overrides[doi]
            for k, v in ov.items():
                rec[k] = v

        # Clean default values & corrupted scraped JS abstracts
        if rec.get("abstract") and ("function " in rec["abstract"] or "XMLHttpRequest" in rec["abstract"]):
            rec["abstract"] = ""
        if rec.get("venue") and rec["venue"].isupper():
            rec["venue"] = rec["venue"].title()
        rec.setdefault("authors", ["Jakub Stauber"])
        rec.setdefault("category", "article")
        rec.setdefault("cited_by_count", 0)
        rec.setdefault("is_oa", bool(rec.get("oa_url") or rec.get("download_url")))
        rec.setdefault("featured", False)
        if not rec.get("tags"):
            rec["tags"] = rec.get("auto_topics", [])[:2]
        rec["cite_key"] = make_slug(rec["authors"], rec.get("year"), rec.get("title", "work"))
        rec["bibtex"] = build_bibtex(rec)

    # Secondary title deduplication after CrossRef title normalization
    deduped: dict[str, dict[str, Any]] = {}
    for rec in unique_records:
        if should_skip_duplicate_or_thesis(rec):
            continue
        tkey = normalize_title_key(rec.get("title", ""))
        if not tkey:
            continue
        if tkey in deduped:
            prev = deduped[tkey]
            # Keep the one with DOI or higher citation count
            if (rec.get("doi") and not prev.get("doi")) or (rec.get("cited_by_count", 0) > prev.get("cited_by_count", 0)):
                deduped[tkey] = rec
        else:
            deduped[tkey] = rec

    final_list = sorted(
        deduped.values(),
        key=lambda x: (x.get("year") or 0, x.get("featured", False), x.get("cited_by_count", 0)),
        reverse=True,
    )

    # Ensure unique cite_keys
    used_keys: set[str] = set()
    for rec in final_list:
        base_key = rec["cite_key"]
        key = base_key
        suffix = ord("a")
        while key in used_keys:
            key = f"{base_key}{chr(suffix)}"
            suffix += 1
        used_keys.add(key)
        rec["cite_key"] = key
        rec["bibtex"] = build_bibtex(rec)

    total_citations = max(
        metrics.get("cited_by_count", 0),
        sum(r.get("cited_by_count", 0) for r in final_list),
    )
    summary = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "orcid": ORCID_ID,
        "openalex_id": metrics.get("openalex_id"),
        "total_publications": len(final_list),
        "peer_reviewed_articles": sum(1 for r in final_list if r.get("category") == "article"),
        "total_citations": total_citations,
        "h_index": metrics.get("h_index", 0),
        "i10_index": metrics.get("i10_index", 0),
        "open_access_count": sum(1 for r in final_list if r.get("is_oa")),
    }

    return {"summary": summary, "publications": final_list}


def render_publication(pub: dict[str, Any], idx: int, compact: bool = False) -> str:
    title = re.sub(r"\b(\d{4})-(\d{4})\b", r"\1–\2", html.escape(pub.get("title", "")))
    year = pub.get("year") or "Forthcoming"
    venue = html.escape(pub.get("venue") or "")
    vol = html.escape(str(pub.get("volume") or ""))
    issue = html.escape(str(pub.get("issue") or ""))
    # Word joiners keep page ranges such as 23–48 on one line
    pages = html.escape(str(pub.get("pages") or "")).replace("–", "\u2060–\u2060")
    doi = pub.get("doi")
    category = pub.get("category", "article")
    citations = pub.get("cited_by_count") or 0
    tags = pub.get("tags") or []
    abstract = html.escape(pub.get("abstract") or "")
    bibtex = html.escape(pub.get("bibtex") or "")
    cite_key = html.escape(pub.get("cite_key") or f"pub-{idx}")

    link = f"https://doi.org/{doi}" if doi else (pub.get("download_url") or pub.get("oa_url") or "")
    title_html = f'<a href="{html.escape(link)}">{title}</a>' if link else title

    where = f"<em>{venue}</em>" if venue else ""
    # In a book chapter only the book's title is italic, not the editors and the publisher
    if book := re.match(r"(In: .*?\(eds?\)) (.+)\. ([^.:]+: .+)$", venue):
        where = f"{book[1]} <em>{book[2]}</em>. {book[3]}"
    if vol:
        where += f" {vol}({issue})" if issue else f" {vol}"
    if pages:
        where += f", {pages}"
    if compact:
        where += f", {year}"
    detail = format_coauthors(pub.get("authors", [])) + where
    if citations > 1 and not compact:
        detail += f". Cited {citations} times"

    if compact:
        return f'<article class="pub"><h3>{title_html}</h3><p>{detail}</p></article>'

    actions: list[str] = []
    drawers: list[str] = []
    if pub.get("oa_url") and pub["oa_url"] != link:
        actions.append(f'<a href="{html.escape(pub["oa_url"])}">Full text</a>')
    if pub.get("replication_url"):
        actions.append(f'<a href="{html.escape(pub["replication_url"])}">Data and code</a>')
    if pub.get("download_url") and pub["download_url"] != link:
        actions.append(f'<a href="{html.escape(pub["download_url"])}">Download data</a>')
    if abstract:
        actions.append(f'<button type="button" data-drawer="abs-{cite_key}" aria-expanded="false">Abstract</button>')
        drawers.append(f'<div id="abs-{cite_key}" class="drawer" hidden><p>{abstract}</p></div>')
    if bibtex:
        actions.append(f'<button type="button" data-drawer="bib-{cite_key}" aria-expanded="false">BibTeX</button>')
        drawers.append(
            f'<div id="bib-{cite_key}" class="drawer" hidden><pre id="bib-code-{cite_key}">{bibtex}</pre>'
            f'<button type="button" class="text-button" data-copy="bib-code-{cite_key}">Copy BibTeX</button></div>'
        )

    search = html.escape(
        f"{pub.get('title', '')} {' '.join(pub.get('authors', []))} {pub.get('venue', '')} {year} {' '.join(tags)}".lower()
    )
    has_data = "true" if (pub.get("replication_url") or pub.get("download_url") or category == "dataset") else "false"

    return f"""
<article class="pub" data-type="{html.escape(category)}" data-year="{year}" data-has-data="{has_data}" data-search="{search}">
  <h3>{title_html}</h3>
  <p>{detail}</p>
  <div class="act">{''.join(actions)}</div>
  {''.join(drawers)}
</article>
""".strip()


def wrap_raw_html(block: str) -> str:
    return f"```{{=html}}\n{block.strip()}\n```\n"


def generate_html_fragments(catalog: dict[str, Any]) -> None:
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    summary = catalog["summary"]
    pubs = catalog["publications"]

    # 1. Summary line for the publications page
    first_year = min(p["year"] for p in pubs if p.get("year"))
    summary_html = (
        f'<p class="lead">Articles, chapters, datasets and preprints since {first_year}. '
        f"{summary['total_citations']} citations and an h-index of {summary['h_index']} on OpenAlex.</p>"
    )
    (GEN_DIR / "publications_summary.html").write_text(wrap_raw_html(summary_html), encoding="utf-8")

    # 1b. CV bibliometrics row, so the CV never disagrees with the publications page
    cv_html = f"""
<div class="row-item">
  <div class="when">Citations</div>
  <div class="about">OpenAlex: {summary['total_citations']} citations, <span class="nowrap">h-index {summary['h_index']}</span>. Google Scholar: 117+ citations, <span class="nowrap">h-index 6</span>. Web of Science: 32+ citations, <span class="nowrap">h-index 4</span>.</div>
</div>
"""
    (GEN_DIR / "cv_bibliometrics.html").write_text(wrap_raw_html(cv_html), encoding="utf-8")

    # 2. Four featured publications for the homepage
    featured = [p for p in pubs if p.get("featured")][:4]
    if len(featured) < 4:
        featured = pubs[:4]
    featured_items = "\n".join(render_publication(p, i, compact=True) for i, p in enumerate(featured))
    (GEN_DIR / "featured_publications.html").write_text(
        wrap_raw_html(f'<div class="pub-list">\n{featured_items}\n</div>'), encoding="utf-8"
    )

    # 3. Full publications list, grouped by year
    groups: dict[Any, list[str]] = {}
    for i, p in enumerate(pubs):
        groups.setdefault(p.get("year") or "Forthcoming", []).append(render_publication(p, i))
    years_html = "\n".join(
        f'<section class="year"><h2>{year}</h2><div>\n' + "\n".join(items) + "\n</div></section>"
        for year, items in groups.items()
    )
    updated = datetime.strptime(summary["updated_at"], "%Y-%m-%d %H:%M UTC")
    full_pubs_html = f"""
<div id="year-bars" class="year-bars" role="group" aria-label="Filter by year"></div>
<div class="filter-bar">
  <input type="search" id="filter-input" placeholder="Search title, co-author or journal" aria-label="Search publications">
  <span id="filter-count" class="soft" role="status">{len(pubs)} works</span>
</div>
<div class="tabs" role="group" aria-label="Filter by type">
  <button type="button" class="active" data-type-filter="all" aria-pressed="true">All</button>
  <button type="button" data-type-filter="article" aria-pressed="false">Articles</button>
  <button type="button" data-type-filter="chapter" aria-pressed="false">Chapters</button>
  <button type="button" data-type-filter="dataset" aria-pressed="false">Datasets</button>
  <button type="button" data-type-filter="working-paper" aria-pressed="false">Preprints</button>
  <button type="button" data-type-filter="data" aria-pressed="false">With open data</button>
</div>

<div data-filter-list="works">
{years_html}
</div>
<p id="filter-empty" hidden>No publications match. Clear the search or choose All.</p>
<p class="source">Updated weekly from ORCID, OpenAlex and Crossref, most recently on {updated.day} {updated:%B %Y}. <a href="references.bib" download="Jakub_Stauber_Publications.bib">Download all as BibTeX</a></p>
"""
    (GEN_DIR / "publications_list.html").write_text(wrap_raw_html(full_pubs_html), encoding="utf-8")

    # 4. Highwire Press Google Scholar meta tags & Schema.org JSON-LD for publications page
    scholar_works_jsonld = []
    for p in pubs:
        work_ld: dict[str, Any] = {
            "@type": "ScholarlyArticle" if p.get("category") != "dataset" else "Dataset",
            "headline": p.get("title"),
            "name": p.get("title"),
            "author": [{"@type": "Person", "name": a} for a in p.get("authors", [])],
        }
        if p.get("year"):
            work_ld["datePublished"] = str(p["year"])
        if p.get("doi"):
            work_ld["sameAs"] = f"https://doi.org/{p['doi']}"
            work_ld["identifier"] = f"https://doi.org/{p['doi']}"
        if p.get("venue"):
            work_ld["isPartOf"] = {"@type": "Periodical", "name": p["venue"]}
        scholar_works_jsonld.append(work_ld)

    jsonld_payload = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Publications — Jakub Stauber",
        "url": "https://jakubstauber.com/publications.html",
        "about": {
            "@type": "Person",
            "name": "Jakub Stauber",
            "identifier": f"https://orcid.org/{ORCID_ID}",
        },
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(scholar_works_jsonld),
            "itemListElement": [
                {"@type": "ListItem", "position": idx + 1, "item": w}
                for idx, w in enumerate(scholar_works_jsonld)
            ],
        },
    }
    scholar_meta_html = (
        '<script type="application/ld+json">\n'
        + json.dumps(jsonld_payload, ensure_ascii=False, indent=2)
        + "\n</script>"
    )
    (GEN_DIR / "scholar_meta.html").write_text(scholar_meta_html, encoding="utf-8")


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    GEN_DIR.mkdir(parents=True, exist_ok=True)

    catalog = merge_catalog()

    # Save structured JSON
    pub_json_path = DATA_DIR / "publications.json"
    pub_json_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {pub_json_path} ({len(catalog['publications'])} publications)")

    # Save master references.bib
    bib_entries = [p["bibtex"] for p in catalog["publications"] if p.get("bibtex")]
    bib_header = (
        f"% Automatically generated BibTeX bibliography for Mgr. Jakub Stauber, Ph.D.\n"
        f"% ORCID: https://orcid.org/{ORCID_ID}\n"
        f"% Last synced: {catalog['summary']['updated_at']}\n\n"
    )
    bib_path = ROOT_DIR / "references.bib"
    bib_path.write_text(bib_header + "\n\n".join(bib_entries) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {bib_path}")

    # Generate HTML includes for Quarto
    generate_html_fragments(catalog)
    print(f"[OK] Generated Quarto HTML fragments in {GEN_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

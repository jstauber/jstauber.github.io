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
  - _generated/metrics_bar.html (live scholarly metrics strip)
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


def format_authors_academic(authors: list[str]) -> str:
    if not authors:
        return "<strong>Jakub Stauber</strong>"
    formatted = []
    for name in authors:
        esc = html.escape(name)
        if "stauber" in name.lower():
            formatted.append(f"<strong>{esc}</strong>")
        else:
            formatted.append(esc)
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]} &amp; {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", &amp; {formatted[-1]}"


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


def render_publication_card(pub: dict[str, Any], idx: int, compact: bool = False) -> str:
    title = html.escape(pub.get("title", ""))
    authors_html = format_authors_academic(pub.get("authors", []))
    year = pub.get("year") or "Forthcoming"
    venue = html.escape(pub.get("venue") or "")
    vol = html.escape(str(pub.get("volume") or ""))
    issue = html.escape(str(pub.get("issue") or ""))
    pages = html.escape(str(pub.get("pages") or ""))
    doi = pub.get("doi")
    cat = pub.get("category", "article")
    citations = pub.get("cited_by_count", 0)
    tags = pub.get("tags") or []
    abstract = html.escape(pub.get("abstract") or "")
    bibtex = html.escape(pub.get("bibtex") or "")
    cite_key = html.escape(pub.get("cite_key") or f"pub-{idx}")

    vol_issue_str = ""
    if vol and issue:
        vol_issue_str = f" {vol}({issue})"
    elif vol:
        vol_issue_str = f" {vol}"
    if pages:
        vol_issue_str += f": {pages}"

    title_link = f"https://doi.org/{html.escape(doi)}" if doi else (pub.get("download_url") or pub.get("oa_url") or "")
    title_html = (
        f'<a href="{html.escape(title_link)}" target="_blank" rel="noopener">{title}</a>'
        if title_link
        else title
    )

    cat_labels = {
        "article": "Journal Article",
        "chapter": "Book Chapter",
        "dataset": "Dataset",
        "working-paper": "Working Paper",
    }
    cat_badge = cat_labels.get(cat, "Publication")

    badges_row_html = ""
    if not compact:
        badges_html = [f'<span class="pub-badge pub-badge-type">{cat_badge}</span>']
        if pub.get("is_oa"):
            badges_html.append('<span class="pub-badge pub-badge-oa"><i class="bi bi-unlock-fill"></i> Open Access</span>')
        if pub.get("replication_url"):
            badges_html.append('<span class="pub-badge pub-badge-rep"><i class="bi bi-database-check"></i> Replication Data</span>')
        if citations and citations > 0:
            badges_html.append(f'<span class="pub-badge pub-badge-cite" title="OpenAlex citation count"><i class="bi bi-quote"></i> {citations} citations</span>')
        for t in tags[:3]:
            badges_html.append(f'<span class="pub-tag">{html.escape(t)}</span>')
        badges_row_html = f'<div class="pub-badges">{"".join(badges_html)}</div>'

    actions: list[str] = []
    if doi:
        actions.append(
            f'<a class="pub-btn pub-btn-primary" href="https://doi.org/{html.escape(doi)}" target="_blank" rel="noopener">'
            f'<i class="bi bi-box-arrow-up-right"></i> DOI</a>'
        )
    if not compact and pub.get("oa_url") and (not doi or pub.get("oa_url") != f"https://doi.org/{doi}"):
        actions.append(
            f'<a class="pub-btn" href="{html.escape(pub["oa_url"])}" target="_blank" rel="noopener">'
            f'<i class="bi bi-file-earmark-pdf"></i> Full Text</a>'
        )
    if not compact and pub.get("replication_url"):
        actions.append(
            f'<a class="pub-btn pub-btn-accent" href="{html.escape(pub["replication_url"])}" target="_blank" rel="noopener">'
            f'<i class="bi bi-code-square"></i> Replication</a>'
        )
    if not compact and pub.get("download_url"):
        actions.append(
            f'<a class="pub-btn pub-btn-accent" href="{html.escape(pub["download_url"])}" target="_blank" rel="noopener">'
            f'<i class="bi bi-download"></i> Download Data</a>'
        )

    if abstract and not compact:
        actions.append(
            f'<button type="button" class="pub-btn pub-toggle-btn" data-target="abs-{cite_key}" aria-expanded="false">'
            f'<i class="bi bi-card-text"></i> Abstract</button>'
        )
    if bibtex:
        actions.append(
            f'<button type="button" class="pub-btn pub-toggle-btn" data-target="bib-{cite_key}" aria-expanded="false">'
            f'<i class="bi bi-braces"></i> BibTeX</button>'
        )

    drawers = []
    if abstract and not compact:
        drawers.append(
            f'<div id="abs-{cite_key}" class="pub-drawer" hidden>'
            f'<p class="pub-abstract-text">{abstract}</p>'
            f'</div>'
        )
    if bibtex:
        drawers.append(
            f'<div id="bib-{cite_key}" class="pub-drawer" hidden>'
            f'<div class="pub-bib-header"><span>BibTeX Citation</span>'
            f'<button type="button" class="pub-copy-bib" data-bib="{cite_key}"><i class="bi bi-clipboard"></i> Copy</button></div>'
            f'<pre id="bib-code-{cite_key}" class="pub-bib-pre"><code>{bibtex}</code></pre>'
            f'</div>'
        )

    search_blob = html.escape(
        f"{pub.get('title', '')} {' '.join(pub.get('authors', []))} {pub.get('venue', '')} {year} {' '.join(tags)}".lower()
    )
    has_data = "true" if (pub.get("replication_url") or pub.get("download_url") or cat == "dataset") else "false"
    is_oa_attr = "true" if pub.get("is_oa") else "false"

    venue_html = f'<span class="pub-venue"><em>{venue}</em>{vol_issue_str}</span>' if venue else ""

    return f"""
<article class="pub-card" data-category="{html.escape(cat)}" data-year="{year}" data-oa="{is_oa_attr}" data-replication="{has_data}" data-search="{search_blob}">
  <div class="pub-year-col">
    <span class="pub-year-pill">{year}</span>
  </div>
  <div class="pub-body-col">
    <h3 class="pub-title">{title_html}</h3>
    <div class="pub-authors">{authors_html}</div>
    {venue_html}
    {badges_row_html}
    <div class="pub-actions">{''.join(actions)}</div>
    {''.join(drawers)}
  </div>
</article>
""".strip()


def wrap_raw_html(block: str) -> str:
    return f"```{{=html}}\n{block.strip()}\n```\n"


def generate_html_fragments(catalog: dict[str, Any]) -> None:
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    summary = catalog["summary"]
    pubs = catalog["publications"]

    # 1. Metrics bar HTML
    metrics_html = f"""
<div class="metrics-strip" aria-label="Academic Impact Metrics">
  <div class="metric-item">
    <span class="metric-value">{summary['total_publications']}</span>
    <span class="metric-label">Publications &amp; Datasets</span>
  </div>
  <div class="metric-item">
    <span class="metric-value">{summary['total_citations']}</span>
    <span class="metric-label">Citations (OpenAlex)</span>
  </div>
  <div class="metric-item">
    <span class="metric-value">{summary['h_index']}</span>
    <span class="metric-label">h-index</span>
  </div>
  <div class="metric-item">
    <span class="metric-value">{summary['open_access_count']}</span>
    <span class="metric-label">Open-Access Outputs</span>
  </div>
</div>
"""
    (GEN_DIR / "metrics_bar.html").write_text(wrap_raw_html(metrics_html), encoding="utf-8")

    # 1b. CV bibliometrics row, so the CV never disagrees with the homepage
    cv_html = f"""
<div class="cv-entry">
  <div class="cv-period">Bibliometrics</div>
  <div class="cv-org">OpenAlex: h-index <strong>{summary['h_index']}</strong>, <strong>{summary['total_citations']}</strong> citations · Google Scholar: h-index <strong>6</strong>, <strong>117+</strong> citations · Web of Science: h-index <strong>4</strong>, <strong>32+</strong> citations</div>
</div>
"""
    (GEN_DIR / "cv_bibliometrics.html").write_text(wrap_raw_html(cv_html), encoding="utf-8")

    # 2. Featured publications for Homepage (top 4 flagship works for uncluttered pacing)
    featured = [p for p in pubs if p.get("featured")][:4]
    if len(featured) < 4:
        featured = pubs[:4]
    featured_cards = "\n".join(render_publication_card(p, i, compact=True) for i, p in enumerate(featured))
    featured_html = f"""
<div class="pub-list featured-pub-list">
{featured_cards}
</div>
"""
    (GEN_DIR / "featured_publications.html").write_text(wrap_raw_html(featured_html), encoding="utf-8")

    # 3. Full Interactive Publications Page fragment
    all_cards = "\n".join(render_publication_card(p, i, compact=False) for i, p in enumerate(pubs))
    full_pubs_html = f"""
<div class="pub-analytics-bar">
  <div class="pub-Controls-header">
    <span><i class="bi bi-bar-chart-fill"></i> OUTPUTS BY PUBLICATION YEAR (CLICK ANY YEAR TO FILTER)</span>
    <span>ORCID · OPENALEX · CROSSREF</span>
  </div>
  <div id="pub-year-histogram" class="pub-year-bars" aria-label="Publications per year"></div>
</div>

<div class="pub-controls-panel">
  <div class="pub-search-row">
    <div class="pub-search-input-wrap">
      <i class="bi bi-search"></i>
      <input type="search" id="pub-search-input" placeholder="Filter by keyword, co-author, journal, or year..." aria-label="Search publications">
    </div>
    <a class="pub-btn pub-btn-download-bib" href="references.bib" download="Jakub_Stauber_Publications.bib">
      <i class="bi bi-download"></i> Download All (.bib)
    </a>
  </div>
  <div class="pub-filter-pills" role="tablist" aria-label="Filter publications by type">
    <button type="button" class="pub-filter-pill active" data-filter="all">All ({len(pubs)})</button>
    <button type="button" class="pub-filter-pill" data-filter="article">Journal Articles ({sum(1 for p in pubs if p.get('category') == 'article')})</button>
    <button type="button" class="pub-filter-pill" data-filter="chapter">Book Chapters ({sum(1 for p in pubs if p.get('category') == 'chapter')})</button>
    <button type="button" class="pub-filter-pill" data-filter="dataset">Datasets ({sum(1 for p in pubs if p.get('category') == 'dataset')})</button>
    <button type="button" class="pub-filter-pill" data-filter="working-paper">Preprints ({sum(1 for p in pubs if p.get('category') == 'working-paper')})</button>
    <button type="button" class="pub-filter-pill" data-filter="replication">Replication &amp; Open Data</button>
  </div>
  <div class="pub-sync-status">
    <span><i class="bi bi-arrow-repeat"></i> Automatically synced via ORCID (<a href="https://orcid.org/{ORCID_ID}" target="_blank" rel="noopener">{ORCID_ID}</a>), CrossRef &amp; OpenAlex · Last verified: {summary['updated_at']}</span>
    <span id="pub-visible-count">Showing {len(pubs)} of {len(pubs)}</span>
  </div>
</div>

<div id="pub-catalog-container" class="pub-list">
{all_cards}
</div>
<div id="pub-empty-state" class="pub-empty-state" hidden>
  <i class="bi bi-journal-x"></i>
  <p>No publications match your current filter. Try clearing the search box.</p>
</div>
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

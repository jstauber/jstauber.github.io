# Jakub Stauber — Academic Website (`jstauber.github.io`)

Personal academic website of **Mgr. Jakub Stauber, Ph.D.** (Assistant Professor, Institute of Political Studies, Faculty of Social Sciences, Charles University), built with [Quarto](https://quarto.org/) and powered by an automated **ORCID + OpenAlex + CrossRef** publication pipeline.

## Key Features

- **Zero-Touch Publication Automation (`scripts/sync_publications.py`):** Automatically fetches publications, citation counts, $h$-index, Open Access full-text links, abstracts, volume/issue/page metadata, and BibTeX records from **ORCID (`0000-0002-5548-5178`)**, **OpenAlex**, and **CrossRef**, merged with manual datasets/overrides in `data/manual_publications.yml`.
- **Reproducible `Data -> Script -> Visualization` Pipeline (`scripts/build_empirical_viz_data.py`):** Reads raw OSF datafiles (`data/raw_osf/2x9r3/Global Media Visibility of States Dataset V1 - GLOWIN.csv` and `data/raw_osf/6j9ts/ideal_UNGA_2004_2025.csv`, or re-downloads via `--fetch`), verifies SHA-256 checksums, and outputs `data/empirical_lab.json` + `_generated/empirical_data_script.html` so zero chart numbers or captions are ever hand-typed.
- **Scheduled Weekly GitHub Action (`.github/workflows/update-site.yml`):** Every Monday at 06:00 UTC (and on every source push or manual trigger), GitHub Actions syncs new publications/citations, regenerates `references.bib` and HTML components, renders Quarto into `docs/`, and commits updates automatically.
- **Interactive Publications UI:** Client-side instant search, category filters (Journal Articles, Book Chapters, Datasets, Preprints, Replication & Open Data), expandable abstracts, one-click BibTeX copy, and full `.bib` download.
- **SEO & Academic Discoverability:** `Schema.org` (`Person`, `CollectionPage`, `ScholarlyArticle`, `Dataset`) JSON-LD structured data, XML sitemap, `robots.txt`, RSS feed (`blog/index.xml`), Open Graph & Twitter/X preview cards, and Light/Dark theme switcher.

## Design

The look and the writing rules are in [`DESIGN.md`](DESIGN.md). Styles are in `assets/site.css`, page behaviour in `assets/site-ui.html`.

## Local Development

```bash
# 1. Refresh publications, citation counts, and BibTeX from APIs
python3 scripts/sync_publications.py

# 2. Render or live-preview the Quarto website
quarto render
quarto preview
```

## Customizing Manual Overrides or Non-DOI Entries

Edit [`data/manual_publications.yml`](data/manual_publications.yml) to pin featured items on the homepage, attach Figshare/OSF replication links, or add book chapters without DOIs.

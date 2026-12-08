#!/usr/bin/env python3
"""
Umami Cloud (Hobby Plan) Header Tag Generator
=============================================
Reads `data/umami.yml` (plus optional `UMAMI_WEBSITE_ID` env var override)
and writes `_generated/umami_head.html` for Quarto's `include-in-header`.

Hobby-plan protections built in:
  - Restricts collection via `data-domains="jstauber.github.io"` so localhost,
    forks, and bots on mirror hosts never burn the 100,000/month Hobby quota.
  - Enables `data-exclude-search="true"` and `data-exclude-hash="true"` so
    in-page anchor jumps (`#empirical-sandbox`) and `?utm_*` strings do not
    fragment pageview rows or inflate event counts.
  - Emits the live `<script>` tag only when a valid UUID is configured, avoiding
    failed `400` beacon requests prior to pasting the Umami Website ID.
"""

from __future__ import annotations

import argparse
import html
import os
import re
from pathlib import Path

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
CFG_PATH = ROOT_DIR / "data" / "umami.yml"
OUT_PATH = ROOT_DIR / "_generated" / "umami_head.html"

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync Umami Cloud Hobby Plan tracking header")
    parser.add_argument("--set-id", dest="set_id", help="Persist the Umami Website ID (UUID) into data/umami.yml")
    args = parser.parse_args()

    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}

    if args.set_id is not None:
        candidate = args.set_id.strip()
        if candidate and not UUID_RE.match(candidate):
            raise SystemExit(f"[ERROR] Invalid Umami Website ID UUID format: {candidate!r}")
        cfg["website_id"] = candidate
        raw_text = CFG_PATH.read_text(encoding="utf-8")
        if re.search(r"^website_id:\s*.*$", raw_text, flags=re.MULTILINE):
            updated = re.sub(
                r"^website_id:\s*.*$",
                f'website_id: "{candidate}"',
                raw_text,
                count=1,
                flags=re.MULTILINE,
            )
            CFG_PATH.write_text(updated, encoding="utf-8")
        else:
            CFG_PATH.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        print(f"[OK] Saved website_id={candidate} to {CFG_PATH}")

    enabled = bool(cfg.get("enabled", True))
    script_url = str(cfg.get("script_url") or "https://cloud.umami.is/script.js").strip()
    website_id = (os.environ.get("UMAMI_WEBSITE_ID") or cfg.get("website_id") or "").strip()
    domains = str(cfg.get("domains") or "jstauber.github.io").strip()
    exclude_search = bool(cfg.get("exclude_search", True))
    exclude_hash = bool(cfg.get("exclude_hash", True))

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    if not enabled:
        OUT_PATH.write_text("<!-- Umami analytics disabled in data/umami.yml -->\n", encoding="utf-8")
        print(f"[OK] Wrote disabled stub to {OUT_PATH}")
        return 0

    if not UUID_RE.match(website_id):
        OUT_PATH.write_text(
            "<!-- Umami Cloud (Hobby Plan) configured; awaiting website_id UUID in data/umami.yml or UMAMI_WEBSITE_ID env var -->\n",
            encoding="utf-8",
        )
        print(f"[OK] Wrote standby Umami header stub to {OUT_PATH} (awaiting website_id UUID)")
        return 0

    attrs = [
        "defer",
        f'src="{html.escape(script_url)}"',
        f'data-website-id="{html.escape(website_id)}"',
    ]
    if domains:
        attrs.append(f'data-domains="{html.escape(domains)}"')
    if exclude_search:
        attrs.append('data-exclude-search="true"')
    if exclude_hash:
        attrs.append('data-exclude-hash="true"')

    tag = (
        "<!-- Umami Cloud Analytics (Hobby Plan — Cookieless, GDPR-Compliant) -->\n"
        f"<script {' '.join(attrs)}></script>\n"
    )
    OUT_PATH.write_text(tag, encoding="utf-8")
    print(f"[OK] Wrote active Umami Cloud script tag ({website_id}) to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

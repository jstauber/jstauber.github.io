# DESIGN.md — Canonical Design System & UI Rules (`jstauber.github.io`)

> **Mandatory Contract:** Every UI edit, CSS rule, Python-generated HTML fragment, and `.qmd` template in this repository MUST obey this specification. Any pattern violating Section 5 ("Forbidden Patterns") must be refactored immediately.

---

## 0. Repository Stack Audit (Ground Truth)

Before defining tokens and components, this repo was audited directly:
- **Framework & Build Config:** **Quarto (`1.3.450`)** static website configured via [`_quarto.yml`](./_quarto.yml) (rendering `*.qmd` and `blog/**/*.qmd` → `docs/`). There is **no `package.json`, React/Next.js runtime, Tailwind config, or npm-installed `shadcn/ui`**—this is a pure Quarto + Pandoc + Bootstrap 5 + Vanilla JS + Python static architecture.
- **Global Stylesheet:** [`assets/custom-v2.css`](./assets/custom-v2.css) (referenced in `_quarto.yml` under `format.html.css`).
- **Existing Component & Partial Sources Audited:**
  1. [`index.qmd`](./index.qmd) — Homepage shell, hero dossier, empirical SVG data lab (`#empirical-sandbox`), research pillars, news list.
  2. [`scripts/sync_publications.py`](./scripts/sync_publications.py) → generates [`_generated/metrics_bar.html`](./_generated/metrics_bar.html), [`_generated/featured_publications.html`](./_generated/featured_publications.html), and [`_generated/publications_list.html`](./_generated/publications_list.html).
  3. [`assets/publications-ui.html`](./assets/publications-ui.html) — Global `⌘K` Command Palette (`#cmdk-backdrop`), interactive SVG empirical chart renderer, publication-year histogram (`#pub-year-histogram`), drawer toggles, and toast status (`#js-toast`).
  4. [`research.qmd`](./research.qmd) & [`cv.qmd`](./cv.qmd) — Project entries, open-dataset blocks, and `.cv-timeline` vertical timeline entries.

*(Note: Current draft styles in `assets/custom-v2.css` and `index.qmd` still contain legacy violations—such as a 3-rounded-card row, multi-color blue+crimson accents, purple badge tints, 1.5x intermediate type jumps, and soft drop shadows—that will be eliminated once this `DESIGN.md` is approved.)*

---

## 1. Typography

### Approved Font Stack
Loaded via Google Fonts in [`assets/seo-head.html`](./assets/seo-head.html) with variable weight axes (`200..800`):

```css
:root {
  --font-display: "Archivo", sans-serif;
  --font-sans: "Plus Jakarta Sans", sans-serif;
  --font-mono: "JetBrains Mono", monospace;
}
```
- **Display (`--font-display`):** `Archivo` (Swiss-industrial grotesque, weights `200` ExtraLight & `800` ExtraBold, upright/non-italic). Used for hero titles, section headers, and monumental bibliometric figures.
- **Body / UI (`--font-sans`):** `Plus Jakarta Sans` (weights `200`/`300` Light for lead decks, `400` Regular for long-form reading, `800` ExtraBold for tight structural labels).
- **Monospace (`--font-mono`):** `JetBrains Mono` (weights `300` & `700`). Used for DOIs, ORCID IDs, BibTeX blocks, years, axis ticks, and keyboard shortcuts.

### Banned Fonts (NEVER USE)
Never declare or fall back to generic stock fonts anywhere in CSS, inline styles, or SVG `<text>` attributes:
- ❌ `Inter`
- ❌ `Roboto`
- ❌ `Open Sans`
- ❌ `Arial`
- ❌ `system-ui`, `-apple-system`, `BlinkMacSystemFont`, `Segoe UI`, `Helvetica`

### Type Scale: Weight Extremes (`200` vs `800`) & `3x` Size Jumps
Reject timid `1.25x–1.5x` Bootstrap heading ladders. Hierarchy is established through **dramatic `3x` scale jumps** paired with **weight extremes (`200` vs `800`)**:

| Token | Size (`rem` / `px`) | Jump Ratio | Weight | Font Family | Usage |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `--text-micro` | `0.75rem` (`12px`) | `1x` (base micro) | `700` / `300` | `--font-mono` | Metadata, DOIs, axis ticks, kbd tags, eyebrows (`letter-spacing: 0.12em`) |
| `--text-body` | `1.0rem` (`16px`) | Reading anchor | `400` (`200` for lead deck) | `--font-sans` | Prose, abstracts, descriptions (`max-width: 62ch`, `line-height: 1.65`) |
| `--text-title` | `2.25rem` (`36px`) | **`3x` `--text-micro`** | `800` (with `200` upright contrast) | `--font-display` | Major section headers & page titles (`line-height: 1.05`, `letter-spacing: -0.03em`) |
| `--text-monument` | `3.0rem`–`4.5rem` (`48px`–`72px`) | **`3x–4.5x` `--text-body`** | `800` (paired with `200` numeral/subtitle) | `--font-display` | Asymmetric hero name & monumental data figures (`line-height: 0.96`) |

---

## 2. Color System: ONE Dominant Color + ONE Accent

Strict two-pole chromatic discipline. **Zero secondary accent rainbows** (no separate blue, green, amber, and purple badge palettes; no purple or indigo gradients on white).

- **Dominant Color (`90%` of ink & structural surfaces):** **Deep Archival Ink / Slate Obsidian** (`#0F1419` on warm newsprint `#F6F4EF` in Light Mode; `#F6F4EF` ink on `#0B0E11` in Dark Mode).
- **Single Accent Color (`10%` focal signal):** **Charles University Vermilion / Academic Crimson** (`#B91C1C` Light / `#EF4444` Dark) — used *exclusively* for active states, primary CTAs, focal data series (e.g., Czechia line), active filter indicators, and hairlines.

### Mandatory CSS Custom Properties
All colors MUST reference these exact variables—never hardcoded hex values in component rules:

```css
:root {
  /* Surfaces (Warm Archival Paper — never sterile #FFFFFF page background) */
  --color-bg: #F6F4EF;
  --color-surface: #EFECE4;
  --color-surface-raised: #FAF9F6;

  /* ONE Dominant Color (Archival Ink) + tonal steps */
  --color-ink: #0F1419;
  --color-ink-muted: #4A525D;
  --color-ink-subtle: #7A828E;
  --color-border: #D8D3C8;
  --color-border-strong: #0F1419;

  /* ONE Accent Color (Charles Crimson) */
  --color-accent: #B91C1C;
  --color-accent-hover: #991B1B;
  --color-accent-tint: rgba(185, 28, 28, 0.08);
  --color-on-accent: #FAF9F6;
}

body.quarto-dark {
  --color-bg: #0B0E11;
  --color-surface: #12171D;
  --color-surface-raised: #181F27;

  --color-ink: #F3F1EC;
  --color-ink-muted: #A8B0BC;
  --color-ink-subtle: #8F98A6;
  --color-border: #242C37;
  --color-border-strong: #F3F1EC;

  --color-accent: #EF4444;
  --color-accent-hover: #F87171;
  --color-accent-tint: rgba(239, 68, 68, 0.14);
  --color-on-accent: #0B0E11;
}
```

### Chromatic Bans
- ❌ **NO purple or indigo gradients on white** (no `linear-gradient(135deg, #1e3a8a, #2563eb)`, no `#5b21b6` purple replication pills, no blue/violet radial background blobs).
- ❌ **NO multi-hue traffic-light badges** (differentiate badge types via `1px solid var(--color-border-strong)`, solid `--color-ink` fill, or `--color-accent` indicator dot—never green/blue/purple/orange confetti).

---

## 3. Spacing & Layout Rhythm (`8px` Grid)

Every margin, padding, gap, and structural offset MUST snap to an **8px spatial rhythm**:

```css
:root {
  --space-1: 8px;    /* 0.5rem — tight inline icon/badge gap */
  --space-2: 16px;   /* 1.0rem — compact control padding & row gap */
  --space-3: 24px;   /* 1.5rem — internal panel/dossier padding */
  --space-4: 32px;   /* 2.0rem — major column gutter */
  --space-6: 48px;   /* 3.0rem — subsection separation */
  --space-8: 64px;   /* 4.0rem — primary editorial section rhythm */
  --space-12: 96px;  /* 6.0rem — monumental hero & page-level vertical breathing room */
}
```
- **Borders & Geometry over Drop Shadows:** Separate zones with crisp `1px solid var(--color-border)` hairlines, stark `2px solid var(--color-border-strong)` architectural rules, and asymmetric **12-column editorial grids** (e.g., `4-col` sticky section index on the left + `8-col` ledger list on the right).
- **Corner Radius:** Sharp architectural precision (`--radius-none: 0px`, `--radius-sm: 4px`, `--radius-md: 8px` max). No bubbly `20px–26px` SaaS rounded containers.

---

## 4. Component Inventory & Reuse Map

Because this repository is **Quarto + Static HTML/CSS/JS** (not React/Tailwind), **shadcn/ui architectural primitives** are mapped to flat, border-driven CSS classes in [`assets/custom-v2.css`](./assets/custom-v2.css) alongside our **existing repo includes and scripts**. Always reuse these primitives rather than inventing ad-hoc inline styles:

### A. `shadcn/ui`-Equivalent Structural Primitives (CSS Class Contract in `assets/custom-v2.css`)
| Primitive | Selector / Markup Pattern | Visual Contract |
| :--- | :--- | :--- |
| **Button** | `.btn-academic` (variants: `.btn-academic-primary`, `.btn-academic-ghost`) | `height: 40px` (`5 × 8px`), `padding: 0 var(--space-2)`, `border-radius: 4px`, flat `1px solid var(--color-border-strong)`, zero drop-shadow. Primary uses `--color-accent` fill. |
| **Badge** | `.pub-badge` / `.pub-tag` | Monospace `--text-micro`, `4px` radius, hairline border (`--color-border`), optional `6px` `--color-accent` dot for Open Access / Featured. |
| **Tabs** | `.lab-tabs` + `.lab-tab-btn[role="tab"]` | Sharp bottom-border or solid ink active tab indicator (`2px solid var(--color-accent)`), zero box-shadow. |
| **Input / Search** | `#pub-search-input` inside `.pub-search-input-wrap` | `height: 40px`, `1px solid var(--color-border-strong)`, `--color-surface-raised` background, `2px` `--color-accent` focus ring. |
| **Collapsible Drawer** | `.pub-toggle-btn[data-target]` + `.pub-drawer[hidden]` | Driven by [`assets/publications-ui.html`](./assets/publications-ui.html); expands Abstract & BibTeX cleanly with a `2px` left `--color-accent` rule. |
| **Command Dialog (`⌘K`)** | `#cmdk-backdrop` + `.cmdk-modal` + `.cmdk-trigger-btn` | Driven by [`assets/publications-ui.html`](./assets/publications-ui.html); crisp `1px solid var(--color-border-strong)` dialog frame, keyboard navigable (`↑`/`↓`/`Enter`/`Esc`). |
| **Separator / Ledger Rule** | `.editorial-rule` / `<hr>` | `1px solid var(--color-border)` or heavy `2px solid var(--color-ink)` section top rule. |
| **Toast** | `#js-toast.js-toast` | Driven by `showToast()` in [`assets/publications-ui.html`](./assets/publications-ui.html); flat `--color-ink` surface with `2px` left `--color-accent` bar. |

### B. Existing Repo Includes & Generators (Reuse via Quarto Includes — Do NOT Hand-Roll)
1. **Automated Metrics Ledger:** `{{< include _generated/metrics_bar.html >}}`  
   - *Source:* Generated by `generate_html_fragments()` in [`scripts/sync_publications.py`](./scripts/sync_publications.py). Renders `.metrics-strip` → `.metric-item`. Style as a unified **horizontal typographic ledger** divided by `1px` vertical hairlines (not 4 floating shadowed boxes).
2. **Featured Publications Ledger:** `{{< include _generated/featured_publications.html >}}`  
   - *Source:* Generated by `render_publication_card(compact=True)` in [`scripts/sync_publications.py`](./scripts/sync_publications.py).
3. **Full Filterable Publication Archive + Year Histogram:** `{{< include _generated/publications_list.html >}}`  
   - *Source:* Generated by [`scripts/sync_publications.py`](./scripts/sync_publications.py) and hydrated by [`assets/publications-ui.html`](./assets/publications-ui.html) (`#pub-year-histogram`, `#pub-search-input`, `.pub-filter-pill`, `#pub-catalog-container`).
4. **Scholar & Person Structured Data:**  
   - Global `<head>` partial: [`assets/seo-head.html`](./assets/seo-head.html) (`include-in-header` in `_quarto.yml`).  
   - Per-publication Schema.org `CollectionPage`: [`_generated/scholar_meta.html`](./_generated/scholar_meta.html) (`include-in-header` in `publications.qmd`).
5. **Brand Monogram & Favicon:**  
   - [`assets/logo.svg`](./assets/logo.svg) (referenced via `website.navbar.logo` in `_quarto.yml`) & [`assets/favicon.svg`](./assets/favicon.svg) — must strictly use `--color-ink`, `--color-bg`, and `--color-accent` (no blue/purple SVG gradients).
6. **Empirical SVG Data Lab & CV Timeline:**  
   - `#empirical-sandbox` (`#lab-country-controls` + `#lab-svg-container`) hydrated in [`assets/publications-ui.html`](./assets/publications-ui.html).  
   - `.cv-timeline` → `.cv-entry` (`cv.qmd`) for chronological academic appointments and degrees.

---

## 5. Forbidden Patterns (Hard Rejects)

1. ❌ **NO three rounded cards in a row:** Never render 3 equal-width rounded cards side-by-side (e.g., the current `.cards-grid` on `index.qmd` and `research.qmd`). Replace with **editorial index rows** (numbered `01 / 02 / 03` hairline-divided horizontal bands or an asymmetric `4-col` sticky heading + `8-col` stacked specification table).
2. ❌ **NO centered-everything heroes:** Never center-align hero text, portraits, pill clouds, or CTA stacks. Heroes must be **flush-left asymmetric compositions** anchored to a strict typographic baseline grid.
3. ❌ **NO `0.1`-opacity drop shadows on everything:** Ban `box-shadow: 0 8px 24px rgba(..., 0.08)` / `0.1` ambient elevation across cards, metric boxes, and publication items. Default surface elevation is **`box-shadow: none`**—depth comes from background contrast (`--color-bg` vs `--color-surface-raised`) and crisp `1px` borders. (A single hard architectural shadow is permitted *only* on the floating modal dialog `#cmdk-backdrop .cmdk-modal`).
4. ❌ **NO purple/indigo gradients on white** or multi-colored SaaS pill confetti.
5. ❌ **NO banned generic fonts** (`Inter`, `Roboto`, `Open Sans`, `Arial`, `system-ui`) or mushy `1.2x–1.5x` mid-weight (`500`/`600`) heading hierarchies.

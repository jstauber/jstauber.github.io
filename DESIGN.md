# Design rules

The site should read as one researcher's own page: a person, a finding, a list of work. When a new page or component needs a decision, prefer the plainer option.

## Look

- White background, black text. Dark mode swaps the same tokens.
- One typeface, Literata, for headings, text and chart labels. A real monospace font is used only for code. Literata is served from `assets/fonts/`, not from Google.
- From about 25 px up, headings and the large numbers in charts use the display cut (`font-variation-settings: "opsz" 72`): thinner hairlines, tighter spacing. Smaller headings keep the text cut, because the hairlines get too thin.
- Red (`--color-accent`) marks data: the series or value a chart is about. It is never used for links, buttons, headings or decoration. The one exception is the outlier in the boxplot mark.
- Links are underlined text. There are no button boxes, cards, shadows, gradients, badges or rounded corners. The chosen filter, tab or opened abstract has a thicker underline. (The one shade is at the edge of code that scrolls sideways on phones.)
- A thin line separates list items. A black line starts a new block, such as a chart or a year.
- Font sizes in `assets/site.css` are in `rem`, where 1rem is 17 px, or more for readers who set larger text in their browser. Labels inside a chart drawing stay in px.
- Text lines stay under about 75 characters. In Literata `60ch` is about that long, because its zero is wide; text in a note stops at 640 px, and only figures, code and tables use the full column.
- Header, page and footer share one left and one right edge, up to 1128 px wide. Lists of work use the date column `--col`.

## Brand

- The mark is three outlined boxplots with one red outlier, the same as on social media. It shows no real data and never gets numbers or labels.
- Its proportions are fixed. Below about 60 px use `mark-small.svg`, which has heavier lines. Each drawing has a `-dark` version.
- It stands small next to the name in the header, in the browser tab and on the link preview. Large, it stands once on a page: in the black band at the end, and on a page without a chart or photo, such as "Page not found".
- The line is "Data-driven political science". It stands under the name on the homepage and on the link preview.
- Link previews are 1200 by 630 px, white with a black base that carries the small mark, the name and the address, as on the social cards. The site uses `assets/og-card.png`; each note has its own `card.png` with its main finding, set under `open-graph` and `twitter-card`.

- Every page ends on a full-width black band (`--color-base`) with the name, the profile links and the large mark on the right: the same base as on the social cards. It is the only dark surface in light mode.

## Writing

- First person: "I study political parties", not "His research focuses on" or "Researching".
- Sentence case everywhere, including buttons, labels and new headings. Titles of papers keep their published form.
- A chart headline states the finding in a full sentence, with the number in it. The line below the chart says what is measured and links the source.
- Say what a link opens: "Full text", "Data and code", "All publications".
- Citation counts and the h-index appear on Publications and in the CV, not on the homepage.

## Leave out

- Small labels above headings, all-caps text, 01/02/03 numbering that is not a sequence.
- Dots, slashes or arrows as separators or decoration in text.
- Headings with one word in another weight or colour.
- Scroll animations, counting numbers, progress bars. Motion only answers something the reader does.

## Charts

- One series in red, one in black where a comparison needs it, the rest in `--color-line`.
- Where a dataset covers every state, show every state: 193 thin lines behind the UN chart, 147 circles beside the news bars. They come from `assets/all-states.json`, which the same script writes, and load after the page. The charts must read well without them.
- In the homepage charts the red and black series carry large numbers at the line ends; the rest stay small. The large numbers stand exactly at their line ends; the small labels move.
- Label lines directly instead of using a legend where space allows.
- No chart number is typed by hand. `scripts/build_empirical_viz_data.py` writes the data and the sentences with numbers.
- Charts must work at 390 px wide, in dark mode and with a keyboard.
- A time axis keeps its empty years. On Publications, 2016 and 2022 show as gaps.
- Labels stand at the end of their line, on the same height. Where they would collide they move apart and a thin line joins each to its series. Pointing at a homepage chart shows that day's or year's values in the labels.
- Open datasets on Research carry a small chart of their own data: `<figure class="data-figure" data-figure="biddle">`, drawn by `assets/site-ui.html` from the same JSON as the homepage. Never name a line by "black" in text, because it is white in dark mode.

## Blog posts

Post charts use the CSS variables from `assets/site.css`. Keep the names `--color-*`, `--space-*` and `--font-*`: older posts depend on them. `--font-mono` is the chart label font (Literata); `--font-code` is monospace. Covers have a white background; in dark mode a filter in `assets/site-ui.html` turns it into the dark palette, red included.

- A note opens with title, standfirst, then date and topics on one line. Text stands on the left edge of the page, the contents list on the right edge. "More notes" at the end is added by `assets/site-ui.html`.
- Use `###` headings for parts of a section, not a line of bold text.
- Monospace is for code, file names and variable names, not for numbers.
- Charts (`.wk`, `.explorer`) take the full page width from 992 px up, under a headline of up to 28 px; the text beside them keeps its narrow column. The contents list hides while a chart passes it.
- Bold inside a note is for the words that open a paragraph or list item, not for names, journals or numbers within it.
- Code stands between two thin rules, in black and grey. On phones code and output scroll, with a shade at the edge that has more; references in BibTeX wrap. Formulas are MathML, set in STIX Two Math (self-hosted), so they need no outside script. Long formulas get smaller and scroll inside their own line.
- Tables and Quarto callouts are styled in `assets/site.css`: no boxes, colours or icons.

## Notes list

The newest note opens the list with a large cover; the rest are rows. Topics stand below the list, once at least two notes share one. When a cover is a chart, start `image-alt` with the chart type and a colon ("Dot chart: how often …"): the part after the colon becomes its caption; say what red and grey mean if the cover has no labels. Covers are 1280 by 800 px, and the list leaves out the top 100 px and bottom 90 px of a chart. A cover whose text starts with "Map:" is shown whole. Chart covers are hidden on phones, where their labels are too small.

## Loading and printing

- Nothing may jump while a page loads. Anything drawn by a script needs its height reserved in `assets/site.css`, as `#plot:empty` does.
- The CV, publications and notes print on A4 without menus, filters and buttons. Dots and bars in charts must still print.

## Where things are

| File | What it does |
| --- | --- |
| `assets/site.css` | All styles and tokens |
| `assets/site-ui.html` | Homepage and Research charts, "More notes", list filters, abstracts, BibTeX copy, analytics events |
| `assets/fonts/` | Literata and its licence |
| `assets/brand/` | The boxplot mark and the phone home-screen icon |
| `assets/seo-head.html` | Font preload and metadata |
| `assets/latest-notes.ejs` | "Latest notes" list on the homepage |
| `scripts/sync_publications.py` | Publication lists, summary sentence, CV citation row |
| `scripts/sync_media.py` | Media lists |
| `scripts/build_empirical_viz_data.py` | Chart data and the Suwałki simulation |

Quarto moves the first `<h1>` in a container, and any `<aside>`, out of raw HTML. On the homepage the portrait therefore comes before the `<h1>`, and side columns are `<div>`s.

"""Builds the post's charts as small HTML fragments. Standard library only.

Run `python charts.py` in this folder after changing anything in data/.
Colours come from the site's CSS variables, so the charts follow light and dark mode.
"""
import csv
import html
from pathlib import Path

HERE = Path(__file__).parent


def rows(name):
    with open(HERE / "data" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save(name, body):
    (HERE / name).write_text("```{=html}\n" + body.strip() + "\n```\n", encoding="utf-8")


def figure(title, body, source, legend=""):
    return (f'<figure class="wk">\n<p class="wk-title">{title}</p>\n{legend}{body}\n'
            f'<figcaption>{source}</figcaption>\n</figure>')


REPO = "https://github.com/cjbarrie/promptstability_analysis"

# 1. Same prompt against reworded prompts, 12 outcomes -------------------------
body = ['<div class="wk-dumb">']
for r in rows("pss_summary.csv"):
    same, mean, lo, hi = (float(r[k]) * 100 for k in
                          ("same_prompt", "reworded_mean", "reworded_min", "reworded_max"))
    tip = (f'{r["outcome"]}. Same prompt {same/100:.2f}; reworded, average {mean/100:.2f} '
           f'(from {lo/100:.2f} to {hi/100:.2f})')
    body.append(
        f'<div class="wk-lab">{html.escape(r["outcome"])}</div>'
        f'<div class="wk-track" role="img" aria-label="{html.escape(tip)}" title="{html.escape(tip)}">'
        f'<i class="wk-ref" style="left:80%"></i>'
        f'<i class="wk-range" style="left:{lo:.1f}%;width:{hi-lo:.1f}%"></i>'
        f'<i class="wk-dot wk-accent" style="left:{mean:.1f}%"></i>'
        f'<i class="wk-dot wk-open" style="left:{same:.1f}%"></i></div>')
body.append('<div></div><div class="wk-axis">' + "".join(
    f'<span style="left:{v*100:.0f}%">{t}</span>'
    for v, t in ((0, "0"), (.2, "0.2"), (.4, "0.4"), (.6, "0.6"), (.8, "0.8"), (1, "1"))) + "</div></div>")
save("_fig-stability.html", figure(
    "Agreement holds when the prompt is repeated and drops when it is reworded",
    "\n".join(body),
    "Krippendorff’s alpha for 12 outcomes. The vertical line marks 0.8, the paper’s reference point. "
    "The range covers all 25 paraphraser temperatures, including the high ones that can garble the prompt. "
    f'Data: summary files in the <a href="{REPO}">authors’ repository</a>. Chart: this blog.',
    '<p class="wk-legend"><span><i class="wk-key wk-open"></i>same prompt, 30 runs</span>'
    '<span><i class="wk-key wk-accent"></i>reworded prompts, average</span>'
    '<span><i class="wk-key-line"></i>range across paraphrases</span></p>\n'))

# 2. Share of pro-Trump labels by wording --------------------------------------
R, W = 9, 1000


def swarm(points):
    """Stack dots so that none overlap; x is the true value."""
    placed = []
    for p in sorted(points, key=lambda p: p["x"]):
        k = 0
        while True:
            y = (k + 1) // 2 * (2 * R + 1) * (1 if k % 2 else -1)
            if all((p["x"] - q["x"]) ** 2 + (y - q["y"]) ** 2 >= (2 * R + 1) ** 2 for q in placed):
                break
            k += 1
        placed.append({**p, "y": y})
    return placed


wording = [{"x": float(r["pro_trump"]) * W / 100, "v": float(r["pro_trump"]),
            "prompt": r["prompt"], "same": r["same_task"] == "true"}
           for r in rows("stance_by_wording.csv")]
HUMAN = 44
body = ['<div class="wk-swarm">']
for same, label, cls in ((True, "Still asks for the stance towards Trump", "wk-fill-accent"),
                         (False, "Asks something else", "wk-fill-ink")):
    pts = swarm([p for p in wording if p["same"] is same])
    half = max(abs(p["y"]) for p in pts) + R + 8
    values = [p["v"] for p in pts]
    body.append(
        f'<p class="wk-lane"><strong>{label}</strong> {len(pts)} wordings, '
        f'{min(values):.0f}% to {max(values):.0f}%</p>'
        f'<svg viewBox="0 {-half} {W} {2*half}" role="img" aria-label="{label}: {len(pts)} wordings, '
        f'from {min(values):.0f} to {max(values):.0f} percent pro-Trump">'
        f'<line class="wk-human" x1="{HUMAN*W/100}" x2="{HUMAN*W/100}" y1="{-half}" y2="{half}"/>'
        + "".join(f'<circle class="{cls}" cx="{p["x"]:.0f}" cy="{p["y"]}" r="{R}">'
                  f'<title>{p["v"]:.0f}%: {html.escape(p["prompt"])}</title></circle>' for p in pts)
        + "</svg>")
body.append('<div class="wk-axis">' + "".join(
    f'<span style="left:{v}%">{v}%</span>' for v in (0, 20, 40, 60, 80, 100)) + "</div></div>")
save("_fig-wordings.html", figure(
    "The same 100 tweets, labelled with 72 wordings of one prompt",
    "\n".join(body),
    "Each dot is one wording; its position is the share of tweets labelled pro-Trump. On a computer, hover over a dot "
    "to read the prompt. The dashed line is the human coders’ share, 44%. The split between the two rows is this blog’s "
    f'rough text rule. Reanalysis of data from the <a href="{REPO}">authors’ repository</a>.'))

# 3. How much agreement in the stance example ----------------------------------
bars = (("Same prompt, 20 runs", .93), ("29 wordings, same question", .84),
        ("All 72 wordings", .60), ("Original prompt and human labels", .50))
body = ['<div class="wk-bars">'] + [
    f'<div class="wk-lab">{t}</div><div class="wk-barrow"><i class="{"wk-bar wk-accentbar" if i == 3 else "wk-bar"}" '
    f'style="width:{v*86:.1f}%"></i><b>{v:.2f}</b></div>' for i, (t, v) in enumerate(bars)] + ["</div>"]
save("_fig-agreement.html", figure(
    "Agreeing with itself is easier than agreeing with people", "\n".join(body),
    "Krippendorff’s alpha for the 100 stance tweets; 1 is full agreement and 0 is chance. Reanalysis by this blog."))

# 4. Rare categories, one square per post in 1,000 -----------------------------
body = ['<div class="wk-rare">']
for label, pct in (("Incitement to violence", .2), ("Attacks on democratic norms", 1.9),
                   ("Civic duty appeals", 2.3)):
    n = round(pct * 10)
    cells = "".join(f'<rect class="wk-fill-accent" x="{(i//10)*10+1}" y="{(i%10)*10+1}" width="8" height="8"/>'
                    for i in range(n))
    slug = label.split()[0].lower()
    body.append(
        f'<p class="wk-lane"><strong>{label}</strong> {pct}%, or {n} in 1,000 posts</p>'
        f'<svg viewBox="0 0 1000 100" role="img" aria-label="{label}: {n} of 1,000 posts">'
        f'<defs><pattern id="wk-{slug}" width="10" height="10" patternUnits="userSpaceOnUse">'
        f'<rect class="wk-fill-empty" x="1" y="1" width="8" height="8"/></pattern></defs>'
        f'<rect width="1000" height="100" fill="url(#wk-{slug})"/>{cells}</svg>')
body.append("</div>")
save("_fig-rare.html", figure(
    "How rare the categories are: each square is one post in 1,000", "\n".join(body),
    "Shares as reported in the abstract of Norton et al. (2026). Chart: this blog."))

# 5. Three pillars of embassy messaging ----------------------------------------
pillars = (("Epistemic sovereignty", 88678, "confrontation, crises"),
           ("Multipolar legitimacy", 74864, "routine diplomacy"),
           ("Normative counter-framing", 55675, "culture, history, religion"))
total = sum(n for _, n, _ in pillars)
body = ['<div class="wk-bars">'] + [
    f'<div class="wk-lab">{t}<small>{d}</small></div><div class="wk-barrow">'
    f'<i class="{"wk-bar wk-accentbar" if i == 0 else "wk-bar"}" style="width:{n/pillars[0][1]*66:.1f}%"></i>'
    f'<b>{n:,}</b></div>' for i, (t, n, d) in enumerate(pillars)] + ["</div>"]
save("_fig-pillars.html", figure(
    "The confrontational pillar is the largest", "\n".join(body),
    f"{total:,} posts by Russian diplomatic accounts, January 2020 to April 2024. Counts from Dubé et al. (2026); "
    "the short glosses are this blog’s. The last count is 25.4% of the total; the article gives 26 per cent. Chart: this blog."))

# Shared styles ----------------------------------------------------------------
save("_styles.html", """<style>
.wk{margin:var(--space-4) 0;padding:var(--space-3) 0;border-top:1px solid var(--color-border-strong);border-bottom:1px solid var(--color-border)}
.wk p{max-width:none}
.wk .wk-title{font-family:var(--font-display);font-weight:700;font-size:1.125rem;line-height:1.3;color:var(--color-ink);margin:0 0 var(--space-2)}
.wk figcaption{font-size:.8125rem;line-height:1.5;color:var(--color-ink-muted);margin-top:var(--space-2);text-align:left}
.wk .wk-legend{display:flex;flex-wrap:wrap;gap:4px var(--space-3);font-size:.8125rem;color:var(--color-ink-muted);margin:0 0 var(--space-2)}
.wk-legend span{display:inline-flex;align-items:center;gap:var(--space-1)}
.wk-key{width:12px;height:12px;border-radius:50%;display:inline-block}
.wk-key-line{width:24px;height:2px;background:var(--color-ink-subtle);display:inline-block}
.wk-open{background:var(--color-bg);border:2px solid var(--color-ink)}
.wk-accent{background:var(--color-accent)}
.wk-dumb,.wk-bars{display:grid;grid-template-columns:minmax(120px,250px) 1fr;column-gap:var(--space-3);align-items:center}
.wk-lab{font-size:.875rem;line-height:1.3;color:var(--color-ink);padding:4px 0}
.wk-lab small{display:block;color:var(--color-ink-muted);font-size:.8125rem}
.wk-track{position:relative;height:28px;margin-right:12px;border-bottom:1px solid var(--color-border)}
.wk-track i{position:absolute;display:block}
.wk-ref{top:0;bottom:0;width:1px;background:var(--color-ink-subtle)}
.wk-range{top:13px;height:2px;background:var(--color-ink-subtle)}
.wk-dot{top:8px;width:12px;height:12px;margin-left:-6px;border-radius:50%}
.wk-axis{position:relative;height:24px;font-family:var(--font-mono);font-size:.75rem;color:var(--color-ink-muted)}
.wk-dumb .wk-axis{margin-right:12px}
.wk-axis span{position:absolute;top:6px;transform:translateX(-50%)}
.wk-swarm .wk-axis{border-top:1px solid var(--color-border)}
.wk-swarm .wk-axis span:first-child{transform:none}
.wk-swarm .wk-axis span:last-child{transform:translateX(-100%)}
.wk svg{display:block;width:100%;height:auto;overflow:visible}
.wk .wk-lane{font-size:.875rem;line-height:1.4;color:var(--color-ink-muted);margin:var(--space-2) 0 var(--space-1)}
.wk .wk-lane strong{color:var(--color-ink);margin-right:var(--space-1)}
.wk-fill-accent{fill:var(--color-accent)}
.wk-fill-ink{fill:var(--color-ink-subtle)}
.wk-fill-empty{fill:var(--color-border)}
.wk circle:hover{stroke:var(--color-ink);stroke-width:4}
.wk-human{stroke:var(--color-ink);stroke-width:2;stroke-dasharray:8 6}
.wk-barrow{display:flex;align-items:center;gap:var(--space-1);min-height:36px}
.wk-bar{display:block;height:16px;background:var(--color-ink-subtle);border-radius:0 4px 4px 0;flex:none}
.wk-accentbar{background:var(--color-accent)}
.wk-barrow b{font-family:var(--font-mono);font-weight:500;font-size:.8125rem;color:var(--color-ink);white-space:nowrap}
#quarto-appendix.default{background:transparent}
@media (max-width:600px){.wk-bars{grid-template-columns:1fr}.wk-dumb{grid-template-columns:120px 1fr;column-gap:var(--space-2)}.wk-lab{font-size:.8125rem}}
</style>""")

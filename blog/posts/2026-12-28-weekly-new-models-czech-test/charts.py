"""Builds the post's charts as small HTML fragments. Standard library only.

Run `python charts.py` in this folder after changing anything in data/.
Colours come from the site's CSS variables (see _styles.html), so the charts
follow light and dark mode.
"""
import csv
import html
from datetime import date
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


def bars(items, scale):
    """items: (label, small print, value, text, accent)"""
    out = ['<div class="wk-bars">']
    for label, small, value, text, accent in items:
        small = f"<small>{html.escape(small)}</small>" if small else ""
        out.append(f'<div class="wk-lab">{html.escape(label)}{small}</div><div class="wk-barrow">'
                   f'<i class="wk-bar{" wk-accentbar" if accent else ""}" style="width:{value*scale:.1f}%"></i>'
                   f'<b>{text}</b></div>')
    return "\n".join(out + ["</div>"])


# 1. When models disappear -----------------------------------------------------
START, END = date(2026, 10, 1), date(2028, 1, 1)
pos = lambda d: (d - START).days / (END - START).days * 100
WHAT = {"gone": "shut down", "announced": "shutdown announced for", "earliest": "will not retire before"}
DOT = {"gone": "wk-accent", "announced": "wk-hollow", "earliest": "wk-muted"}
body = ['<div class="wk-dumb wk-time">']
for r in rows("retirement.csv"):
    d = date.fromisoformat(r["date"])
    when = f"{d.day} {d:%b %Y}"
    tip = f'{r["model"]}: {WHAT[r["kind"]]} {when}'
    body.append(f'<div class="wk-lab">{r["model"]}<small>{when}</small></div>'
                f'<div class="wk-track" role="img" aria-label="{tip}" title="{tip}">'
                f'<i class="wk-ref" style="left:{pos(date(2026, 12, 28)):.1f}%"></i>'
                f'<i class="wk-dot {DOT[r["kind"]]}" style="left:{pos(d):.1f}%"></i></div>')
ticks = [(date(2027, 1, 1), "Jan 2027", ""), (date(2027, 4, 1), "Apr", "wk-opt"), (date(2027, 7, 1), "Jul", ""),
         (date(2027, 10, 1), "Oct", "wk-opt"), (date(2027, 12, 20), "Dec", "")]
body.append('<div></div><div class="wk-axis">' + "".join(
    f'<span class="{c}" style="left:{pos(d):.1f}%">{t}</span>' for d, t, c in ticks) + "</div></div>")
save("_fig-retire.html", figure(
    "GPT-3.5 and GPT-4 are gone, and GPT-4o is next", "\n".join(body),
    'The vertical line is the date of this post. Dates from the '
    '<a href="https://developers.openai.com/api/docs/deprecations">OpenAI</a> and '
    '<a href="https://platform.claude.com/docs/en/about-claude/model-deprecations">Anthropic</a> '
    "deprecation pages, read on 28 December 2026. They cover the companies’ own APIs; "
    "cloud resellers can keep other dates. Chart: this blog.",
    '<p class="wk-legend"><span><i class="wk-key wk-accent"></i>shut down</span>'
    '<span><i class="wk-key wk-hollow"></i>shutdown date announced</span>'
    '<span><i class="wk-key wk-muted"></i>earliest possible retirement</span></p>\n'))

# 2. Czech sentences: match with the human label ---------------------------------
summary = rows("czech_summary.csv")
CODERS = 75
body = ['<div class="wk-dumb">']
for r in summary:
    v, lo, hi = (float(r[k]) for k in ("match", "low", "high"))
    tip = f'{r["model"]}: {v:.0f} of 100 match the human label, 95% interval {lo:.0f} to {hi:.0f}'
    body.append(f'<div class="wk-lab">{html.escape(r["model"])}<small>{html.escape(r["detail"])}</small></div>'
                f'<div class="wk-track" role="img" aria-label="{tip}" title="{tip}">'
                f'<i class="wk-ref" style="left:{CODERS}%"></i>'
                f'<i class="wk-range" style="left:{lo:.1f}%;width:{hi-lo:.1f}%"></i>'
                f'<i class="wk-dot {"wk-muted" if r["kind"] == "baseline" else "wk-accent"}" style="left:{v:.1f}%"></i></div>')
body.append('<div></div><div class="wk-axis">' + "".join(
    f'<span style="left:{v}%">{v}</span>' for v in (0, 20, 40, 60, 80, 100)) + "</div></div>")
save("_fig-czech.html", figure(
    "Three small models match the human label on 70 to 77 of 100 Czech sentences", "\n".join(body),
    "100 sentences from the Czech parliament; labels are negative, neutral or positive. Bars are 95% Wilson intervals. "
    f"The vertical line marks {CODERS}: how often the two human coders agreed with each other on these sentences before "
    'they talked it over. Human labels: <a href="https://huggingface.co/datasets/classla/ParlaSent">ParlaSent</a>. '
    "Model labels and chart: this blog."))

# 3. Cost of a million sentences -------------------------------------------------
TOKENS_IN, TOKENS_OUT = 101, 2          # measured: average per sentence, prompt included, Gemma 4 tokenizer
items = []
for r in rows("prices.csv"):
    usd = TOKENS_IN * float(r["batch_input"]) + TOKENS_OUT * float(r["batch_output"])   # per million sentences
    items.append((r["model"], r["maker"], usd, f"${usd:,.0f}", usd < 10))
top = max(i[2] for i in items)
save("_fig-cost.html", figure(
    "Labelling a million short sentences costs from about $6 to about $440", bars(items, 78 / top),
    "Batch prices on 28 December 2026 from the "
    '<a href="https://developers.openai.com/api/docs/pricing">OpenAI</a>, '
    '<a href="https://platform.claude.com/docs/en/about-claude/pricing">Anthropic</a> and '
    '<a href="https://cloud.google.com/vertex-ai/generative-ai/pricing">Google</a> price pages, times '
    f"{TOKENS_IN} input and {TOKENS_OUT} output tokens per sentence, as measured in our test with Gemma 4. "
    "Each company counts tokens in its own way, and models that reason before they answer bill for that text too, "
    "so real bills can be much higher. Calculation: this blog."))

# 4. BenCzechMark ----------------------------------------------------------------
items = [(r["model"], "", float(r["score"]), f'{float(r["score"]):.0f}', "E4B" in r["model"])
         for r in rows("benczechmark.csv")]
save("_fig-benczech.html", figure(
    "On a broad Czech benchmark, the small models fall far behind", bars(items, .86),
    'BenCzechMark overall Duel Win Score: the average share of pairwise comparisons a model wins. Selected models. '
    'Leaderboard scores as republished by '
    '<a href="https://www.benchmarkalmanac.com/benchmarks/benczechmark/">Benchmark Almanac</a>, 26 December 2026. '
    "The highlighted model matched 77 of 100 labels in our test. Chart: this blog."))

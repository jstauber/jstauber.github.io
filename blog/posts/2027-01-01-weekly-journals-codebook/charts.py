"""Builds the post's charts as small HTML fragments. Standard library only.

Run `Rscript simulation.R`, then `python charts.py`, after changing anything.
Colours come from the site's CSS variables, so the charts follow light and dark mode.
data/f1.csv is copied by hand from Tables 3 and 6 of Halterman & Keith (Political Analysis).
"""
import csv
from pathlib import Path

HERE = Path(__file__).parent


def rows(name):
    with open(HERE / "data" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save(name, title, body, source, legend=""):
    (HERE / name).write_text(
        f'```{{=html}}\n<figure class="wk">\n<p class="wk-title">{title}</p>\n{legend}{body}\n'
        f'<figcaption>{source}</figcaption>\n</figure>\n```\n', encoding="utf-8")


# 1. Zero-shot against fine-tuned F1 -------------------------------------------
TOPIC = {"BFRS": "political violence", "CCC": "US protest events", "Manifestos": "party manifestos"}
body = ['<div class="wk-dumb">']
for r in rows("f1.csv"):
    zero, base = float(r["zero_shot"]) * 100, float(r["majority"]) * 100
    tuned = float(r["fine_tuned"]) * 100 if r["fine_tuned"] else None
    tip = (f'{r["dataset"]}, {r["model"]}. Zero-shot {zero/100:.2f}; '
           + (f"fine-tuned {tuned/100:.2f}" if tuned else "fine-tuned not reported")
           + f"; largest class {base/100:.2f}")
    marks = f'<i class="wk-ref" style="left:{base:.0f}%"></i>'
    if tuned:
        marks += (f'<i class="wk-range" style="left:{zero:.0f}%;width:{tuned-zero:.0f}%"></i>'
                  f'<i class="wk-dot wk-accent" style="left:{tuned:.0f}%"></i>')
    marks += f'<i class="wk-dot wk-open" style="left:{zero:.0f}%"></i>'
    body.append(f'<div class="wk-lab">{r["dataset"]}, {r["model"]}<small>{TOPIC[r["dataset"]]}</small></div>'
                f'<div class="wk-track" role="img" aria-label="{tip}" title="{tip}">{marks}</div>')
body.append('<div></div><div class="wk-axis">' + "".join(
    f'<span style="left:{v}%">{v/100:g}</span>' for v in (0, 20, 40, 60, 80, 100)) + "</div></div>")
save("_fig-f1.html", "Fine-tuning helps most on political violence and least on US protests",
     "\n".join(body),
     "Weighted F1 on the development sets, with the authors’ restructured codebooks. The vertical line is the score "
     "for always guessing the largest class. Fine-tuned Llama-8B on manifestos is missing because the authors ran out "
     "of GPU memory. Data: Tables 3 and 6 of Halterman and Keith (2026), <em>Political Analysis</em>. Chart: this blog.",
     '<p class="wk-legend"><span><i class="wk-key wk-open"></i>zero-shot</span>'
     '<span><i class="wk-key wk-accent"></i>fine-tuned</span></p>\n')

# 2. The regional gap in the toy simulation ------------------------------------
LABEL = {"codebook": ("Codebook definition", "strikes excluded"),
         "llm_90": ("LLM, 90% accurate", "on its own, vague concept"),
         "llm_98": ("LLM, 98% accurate", "on its own, vague concept"),
         "llm_100": ("LLM, 100% accurate", "on its own, vague concept")}
gaps = {r["labels"]: float(r["gap"]) for r in rows("gap.csv")}
top = max(gaps.values())
body = ['<div class="wk-bars">'] + [
    f'<div class="wk-lab">{LABEL[k][0]}<small>{LABEL[k][1]}</small></div><div class="wk-barrow">'
    f'<i class="wk-bar{"" if k == "codebook" else " wk-accentbar"}" style="width:{v/top*70:.1f}%"></i>'
    f"<b>{v:.1f} points</b></div>" for k, v in gaps.items()] + ["</div>"]
save("_fig-gap.html",
     f"Even a perfect classifier finds a gap of {gaps['llm_100']:.1f} points that is not there",
     "\n".join(body),
     "Difference in the share of “protests” between regions B and A, in percentage points. The simulation gives both "
     f"regions the same protest rate; the {gaps['codebook']:.1f} points under the codebook definition are chance. "
     "Simulated data, 20,000 reports. Chart: this blog.")

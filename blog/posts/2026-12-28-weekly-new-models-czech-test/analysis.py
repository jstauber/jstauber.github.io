"""Compares model labels with human labels for 100 Czech parliamentary sentences.

Run: pip install polars && python analysis.py
Reads data/czech_labels.csv (made with label.py), writes data/czech_summary.csv.
"""
from pathlib import Path

import polars as pl

HERE = Path(__file__).parent
labels = pl.read_csv(HERE / "data" / "czech_labels.csv")
print(labels["human"].value_counts(sort=True))


def match(a, b):
    """How many of the 100 sentences get the same label in both columns."""
    return (labels[a] == labels[b]).sum()


def alpha(a, b):
    """Krippendorff's alpha for two raters: 1 = full agreement, 0 = chance."""
    n = len(labels) * 2
    disagree = (labels[a] != labels[b]).sum() * 2 / n
    totals = pl.concat([labels[a], labels[b].alias(a)]).value_counts()["count"]
    expected = 1 - (totals * (totals - 1)).sum() / (n * (n - 1))
    return 1 - disagree / expected


def recall(model, value):
    """Of the sentences humans gave this label, the share the model also gave it."""
    return (labels.filter(pl.col("human") == value)[model] == value).mean()


def wilson(k, n=100, z=1.96):
    mid, half = (k + z * z / 2) / (n + z * z), z / (n + z * z) * (k * (n - k) / n + z * z / 4) ** 0.5
    return round(100 * (mid - half), 1), round(100 * (mid + half), 1)


print("coder 1 vs coder 2:", match("coder1", "coder2"), "of 100, alpha", round(alpha("coder1", "coder2"), 2))

models = [c for c in labels.columns if c not in ("row", "human", "coder1", "coder2")]
print(pl.DataFrame([{
    "model": m, "match": match(m, "human"), "alpha": round(alpha(m, "human"), 2),
    **{v: round(recall(m, v), 2) for v in ("negative", "neutral", "positive")},
} for m in models]))

NAMES = {
    "gemma4_e4b": ("Gemma 4 E4B", "5 GB file"),
    "gemma4_e4b_czech_prompt": ("Gemma 4 E4B", "prompt in Czech"),
    "ministral3_8b": ("Ministral 3 8B", "5 GB file"),
    "ministral3_8b_czech_prompt": ("Ministral 3 8B", "prompt in Czech"),
    "gemma4_12b": ("Gemma 4 12B", "7 GB file"),
}
out = []
for m in models:
    low, high = wilson(match(m, "human"))
    name, detail = NAMES[m]
    out.append({"model": name, "detail": detail, "kind": "model", "match": match(m, "human"), "low": low, "high": high})
k = (labels["human"] == "negative").sum()
low, high = wilson(k)
out.append({"model": "Always “negative”", "detail": "no model at all", "kind": "baseline", "match": k, "low": low, "high": high})
pl.DataFrame(out).write_csv(HERE / "data" / "czech_summary.csv")

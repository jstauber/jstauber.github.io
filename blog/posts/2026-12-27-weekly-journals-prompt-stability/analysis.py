"""Reanalysis behind the post. Needs only polars (tested with 2.2.0).

Data: C. Barrie, E. Palaiologou and P. Törnberg, public repository
github.com/cjbarrie/promptstability_analysis, pinned to one commit.
"""
import polars as pl

BASE = ("https://raw.githubusercontent.com/cjbarrie/promptstability_analysis/"
        "4e23ba9f96528400f934b636d18ec4d0a88dd814/data/")

runs   = pl.read_csv(BASE + "annotated/stance_within.csv")    # same prompt, 20 runs
reword = pl.read_csv(BASE + "annotated/stance_between.csv")   # many wordings
human  = pl.read_csv(BASE + "stance.csv").select(
    text="Tweet", human=(pl.col("Stance") == "FAVOR").cast(pl.Int64))

print(reword["text"].n_unique(), "tweets,", reword["prompt"].n_unique(), "wordings")


def alpha(df, coder):
    """Krippendorff's alpha for categories: 1 = full agreement, 0 = chance."""
    counts = (df.unique(["text", coder])
                .group_by("text", "annotation").len()
                .with_columns(n=pl.col("len").sum().over("text")))
    disagree = counts.select(
        (pl.col("len") * (pl.col("n") - pl.col("len")) / (pl.col("n") - 1)).sum()).item()
    totals = counts.group_by("annotation").agg(pl.col("len").sum())["len"]
    N = totals.sum()
    expected = (N**2 - (totals**2).sum()) / (N - 1)
    return 1 - disagree / expected


# A rough rule: the wording still asks for the stance towards Trump, with no added slant
keeps = (pl.col("prompt").str.contains(r"(?i)stance.*towards? (donald )?trump")
         & ~pl.col("prompt").str.contains(r"(?i)detractors"))

print("same prompt, 20 runs:   ", round(alpha(runs, "iteration"), 2))
print("29 wordings, same task: ", round(alpha(reword.filter(keeps), "prompt"), 2))
print("all 72 wordings:        ", round(alpha(reword, "prompt"), 2))

by_wording = (
    reword.unique(["text", "prompt"], keep="first", maintain_order=True)
    .join(human, on="text")
    .group_by("prompt", maintain_order=True)
    .agg(pro_trump=pl.col("annotation").mean() * 100,
         match_human=(pl.col("annotation") == pl.col("human")).mean() * 100)
    .with_columns(same_task=keeps)
)

print(by_wording.group_by("same_task").agg(
    wordings=pl.len(),
    lowest=pl.col("pro_trump").min(),
    median=pl.col("pro_trump").median(),
    highest=pl.col("pro_trump").max()).sort("same_task", descending=True))

original = by_wording.row(0, named=True)
sample = reword.unique("text").join(human, on="text")
print("original prompt:", original["pro_trump"], "% pro-Trump,",
      original["match_human"], "% match with human labels")
print("human labels:   ", round(sample["human"].mean() * 100, 1), "% pro-Trump")

# Original prompt and human labels, treated as two coders
first = (reword.filter(pl.col("prompt") == original["prompt"])
         .unique("text").join(human, on="text"))
pair = pl.concat([first.select("text", "annotation", coder=pl.lit("model")),
                  first.select("text", annotation="human", coder=pl.lit("human"))])
print("original prompt and human labels, alpha:", round(alpha(pair, "coder"), 2))

if __name__ == "__main__":
    import pathlib
    out = pathlib.Path(__file__).parent / "data" / "stance_by_wording.csv"
    (by_wording.with_columns(prompt=pl.col("prompt").str.replace(r" \[Respond.*$", ""))
     .with_columns(pl.col("pro_trump", "match_human").round(1)).write_csv(out))

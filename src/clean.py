"""Data quality step: make a messy raw file, clean it, and count every fix.

Real exports contain mistakes, so problems are added to the 1-million-row file
on purpose (data/ads_raw.csv). The cleaning code then has to find them by itself.

Usage:  python src/clean.py
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from generate_data import DATA, HERE, path_for

RAW, CLEAN = os.path.join(DATA, "ads_raw.csv"), os.path.join(DATA, "ads_clean.csv")
TEXT = ["campaign", "platform", "age", "gender", "city", "device"]
NUMBERS = ["impressions", "clicks", "spend", "conversions", "revenue"]


def add_problems(df, seed=7):
    """Damage separate groups of rows. Returns (messy data, what was added)."""
    r = np.random.default_rng(seed)
    n = len(df)
    df = df.copy()
    order, k = r.permutation(n), max(1, n // 200)          # 0.5% each
    take = lambda i: order[i * k:(i + 1) * k]              # noqa: E731
    col = df.columns.get_loc
    df["spend"] = df["spend"].astype(float)
    df.iloc[take(0), col("platform")] = (
        "  " + df.iloc[take(0), col("platform")].str.upper() + " ").to_numpy()
    df.iloc[take(1), col("city")] = None
    df.iloc[take(2), col("spend")] = np.nan
    df.iloc[take(3), col("spend")] = -df.iloc[take(3), col("spend")].to_numpy() - 1
    df.iloc[take(4), col("clicks")] = df.iloc[take(4), col("impressions")].to_numpy() + 5
    dup = df.iloc[take(5)]
    messy = pd.concat([df, dup]).sample(frac=1, random_state=seed)
    return messy.reset_index(drop=True), dict(
        badly_written_names=k, missing_text=k, missing_numbers=k,
        negative_values=k, impossible_counts=k, duplicate_rows=k)


def clean(df):
    """Returns (clean data, count of each problem)."""
    from generate_data import CAMPAIGNS, CITIES, DEVICES, GENDERS, PLATFORMS
    log = {}
    df = df.copy()
    proper = {v.lower(): v for v in [*CAMPAIGNS, *PLATFORMS, *CITIES, *DEVICES, *GENDERS]}
    wrong = pd.Series(False, index=df.index)
    missing = pd.Series(False, index=df.index)
    for c in TEXT:
        old = df[c]
        missing |= old.isna()
        # fix each distinct spelling once, which is far quicker than row by row
        fix = {v: proper.get(v.strip().lower(), v.strip()) for v in old.dropna().unique()}
        new = old.map(fix)
        wrong |= old.notna() & (new != old)
        df[c] = new.fillna("Unknown")
    log["badly_written_names"] = int(wrong.sum())
    log["missing_text"] = int(missing.sum())
    dup = df.duplicated()
    log["duplicate_rows"] = int(dup.sum())
    df = df[~dup]
    for name, rule in [
            ("missing_numbers", lambda d: d[NUMBERS].isna().any(axis=1)),
            ("negative_values", lambda d: (d[NUMBERS] < 0).any(axis=1)),
            ("impossible_counts", lambda d: (d.clicks > d.impressions)
                                            | (d.conversions > d.clicks))]:
        bad = rule(df)
        log[name] = int(bad.sum())
        df = df[~bad]
    return df.reset_index(drop=True), log


ACTION = dict(badly_written_names="corrected", missing_text='set to "Unknown"',
              duplicate_rows="extra copy removed", missing_numbers="row removed",
              negative_values="row removed", impossible_counts="row removed")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=1_000_000)
    a = ap.parse_args()
    messy, added = add_problems(pd.read_csv(path_for(a.rows)))
    messy.to_csv(RAW, index=False)
    raw = pd.read_csv(RAW)
    good, log = clean(raw)
    good.to_csv(CLEAN, index=False)
    print(f"{'Problem':<22}{'Added':>8}{'Found':>8}   Action")
    for k, v in log.items():
        print(f"{k.replace('_', ' '):<22}{added[k]:>8,}{v:>8,}   {ACTION[k]}")
    print(f"\nRaw rows   {len(raw):>10,}\nClean rows {len(good):>10,}")
    json.dump(dict(raw=len(raw), clean=len(good), added=added, found=log, action=ACTION),
              open(os.path.join(HERE, "results", "cleaning.json"), "w"), indent=1)

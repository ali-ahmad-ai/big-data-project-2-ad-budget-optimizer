"""Generate simulated digital advertising data (12 columns, as in the brief).

Usage:  python src/generate_data.py                      # all four sizes
        python src/generate_data.py --sizes 10000 100000 # chosen sizes

Rows are made in chunks of 10,000, each with its own random seed, so every run
gives the same data and the small files are exactly the first rows of the big one.
"""
import argparse
import os
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
CHUNK = 10_000
SEED = 2025

# ASSUMPTIONS of the simulation (not real market figures).
# share = share of rows, ctr = clicks/impressions, cpc = Rs. per click,
# cvr = conversions/clicks, aov = average Rs. per conversion
# power = diminishing returns: revenue grows like spend ** power, so with 0.60
#         doubling the spend gives about 1.5 times the revenue, not 2 times
PLATFORMS = {
    "Facebook":  dict(share=0.28, ctr=0.014, cpc=22.0, cvr=0.027, aov=3200, power=0.78),
    "Instagram": dict(share=0.22, ctr=0.012, cpc=21.0, cvr=0.028, aov=3300, power=0.80),
    "Google":    dict(share=0.22, ctr=0.032, cpc=34.0, cvr=0.046, aov=3500, power=0.60),
    "TikTok":    dict(share=0.16, ctr=0.017, cpc=13.0, cvr=0.014, aov=2500, power=0.72),
    "YouTube":   dict(share=0.12, ctr=0.008, cpc=17.0, cvr=0.016, aov=2900, power=0.75),
}
CAMPAIGNS = {  # effect on conversion rate
    "Brand Awareness": 0.70, "New Arrivals": 0.95, "Ramadan Offer": 1.15,
    "Eid Sale": 1.30, "Independence Day Sale": 1.10, "Winter Collection": 1.00,
    "11.11 Sale": 1.35, "Retargeting": 1.45,
}
ALWAYS = [("01-01", "12-31")]
SEASONS = {  # when each campaign runs in 2025 (month-day)
    "Brand Awareness": ALWAYS, "New Arrivals": ALWAYS, "Retargeting": ALWAYS,
    "Ramadan Offer": [("02-20", "03-25")],
    "Eid Sale": [("03-20", "04-05"), ("05-25", "06-10")],
    "Independence Day Sale": [("08-01", "08-16")],
    "Winter Collection": [("01-01", "01-31"), ("11-10", "12-31")],
    "11.11 Sale": [("11-01", "11-14")],
}
AGES = ["18-24", "25-34", "35-44", "45-54", "55+"]
AGE_P = [0.30, 0.34, 0.20, 0.10, 0.06]
AGE_CVR = np.array([0.80, 1.15, 1.10, 0.95, 0.80])
# click-rate effect of age, per platform (TikTok is younger, Facebook is older)
AGE_CTR = np.array([
    [0.85, 1.00, 1.10, 1.15, 1.10],  # Facebook
    [1.15, 1.10, 0.90, 0.75, 0.60],  # Instagram
    [0.95, 1.05, 1.05, 1.00, 0.95],  # Google
    [1.30, 1.00, 0.75, 0.55, 0.45],  # TikTok
    [1.05, 1.00, 1.00, 0.95, 0.90],  # YouTube
])
GENDERS = ["Male", "Female"]
CITIES = ["Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad",
          "Multan", "Peshawar", "Quetta"]
CITY_P = [0.27, 0.23, 0.12, 0.10, 0.10, 0.08, 0.06, 0.04]
CITY_CPC = np.array([1.12, 1.08, 1.15, 1.00, 0.92, 0.88, 0.88, 0.85])
CITY_CVR = np.array([1.08, 1.06, 1.12, 1.00, 0.95, 0.90, 0.88, 0.82])
DEVICES = ["Mobile", "Desktop", "Tablet"]
DEVICE_P = [0.78, 0.17, 0.05]
DEVICE_CVR = np.array([0.95, 1.25, 1.05])
DATES = pd.date_range("2025-01-01", "2025-12-31").strftime("%Y-%m-%d").to_numpy()


def season_table():
    """Cumulative chance of each campaign on each day. Seasonal ones weigh double."""
    md = np.array([d[5:] for d in DATES])
    w = np.column_stack([
        np.any([(md >= a) & (md <= b) for a, b in SEASONS[c]], axis=0)
        * (1.0 if SEASONS[c] is ALWAYS else 2.0) for c in CAMPAIGNS])
    return np.cumsum(w / w.sum(axis=1, keepdims=True), axis=1)


def weekly_spend_level():
    """How hard each platform is pushed each week (1 = normal), shape (5, 53)."""
    r = np.random.default_rng([SEED, 999_999_999])
    return r.lognormal(0, 0.45, (len(PLATFORMS), 53))


SEASON = season_table()
LEVEL = weekly_spend_level()


def make_chunk(i, n):
    """Return n rows of data for chunk number i."""
    r = np.random.default_rng([SEED, i])
    names = np.array(list(PLATFORMS))
    par = {k: np.array([p[k] for p in PLATFORMS.values()])
           for k in ("share", "ctr", "cpc", "cvr", "aov", "power")}
    # always draw a full chunk, then cut, so that prefixes match
    m = CHUNK
    p = r.choice(len(names), m, p=par["share"])
    day = r.integers(0, len(DATES), m)
    c = np.minimum((r.random(m)[:, None] > SEASON[day]).sum(axis=1), len(CAMPAIGNS) - 1)
    a = r.choice(len(AGES), m, p=AGE_P)
    g = r.integers(0, 2, m)
    t = r.choice(len(CITIES), m, p=CITY_P)
    d = r.choice(len(DEVICES), m, p=DEVICE_P)
    level = LEVEL[p, day // 7]

    impressions = (r.lognormal(8.0, 0.6, m) * level).astype(int) + 100
    ctr = par["ctr"][p] * AGE_CTR[p, a] * r.lognormal(0, 0.15, m)
    clicks = r.binomial(impressions, np.clip(ctr, 0, 0.5))
    spend = np.round(clicks * par["cpc"][p] * CITY_CPC[t] * r.lognormal(0, 0.12, m), 2)
    cvr = (par["cvr"][p] * np.array(list(CAMPAIGNS.values()))[c] * AGE_CVR[a]
           * CITY_CVR[t] * DEVICE_CVR[d]
           * level ** (par["power"][p] - 1))         # diminishing returns
    conversions = r.binomial(clicks, np.clip(cvr, 0, 0.9))
    revenue = np.round(conversions * par["aov"][p] * r.lognormal(0, 0.20, m), 2)

    return pd.DataFrame({
        "date": DATES[day], "campaign": np.array(list(CAMPAIGNS))[c],
        "platform": names[p], "impressions": impressions, "clicks": clicks,
        "spend": spend, "conversions": conversions, "revenue": revenue,
        "age": np.array(AGES)[a], "gender": np.array(GENDERS)[g],
        "city": np.array(CITIES)[t], "device": np.array(DEVICES)[d],
    }).iloc[:n]


def path_for(rows):
    return os.path.join(DATA, f"ads_{rows}.csv")


def generate(rows):
    os.makedirs(DATA, exist_ok=True)
    start = time.time()
    with open(path_for(rows), "w", newline="", encoding="utf-8") as f:
        for i, first in enumerate(range(0, rows, CHUNK)):
            make_chunk(i, min(CHUNK, rows - first)).to_csv(
                f, index=False, header=(i == 0), lineterminator="\n")
    mb = os.path.getsize(path_for(rows)) / 1e6
    print(f"{rows:>10,} rows  {mb:8.1f} MB  {time.time() - start:6.1f} s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+",
                    default=[10_000, 100_000, 1_000_000, 10_000_000])
    for size in ap.parse_args().sizes:
        generate(size)

"""The same job in three engines: total impressions, clicks, spend, conversions
and revenue for every (campaign, platform) pair.

Each function takes a CSV path and returns
    {(campaign, platform): [impressions, clicks, spend, conversions, revenue]}
"""
import os
from collections import defaultdict
from multiprocessing import Pool

METRICS = ["impressions", "clicks", "spend", "conversions", "revenue"]
KEYS = ["campaign", "platform"]


# ---------------------------------------------------------------- 1. Pandas
def run_pandas(path):
    import pandas as pd
    df = pd.read_csv(path, usecols=KEYS + METRICS)
    out = df.groupby(KEYS)[METRICS].sum()
    return {k: list(v) for k, v in zip(out.index, out.to_numpy())}


# ------------------------------------------------------------- 2. MapReduce
# Column positions: 0 date, 1 campaign, 2 platform, 3 impressions, 4 clicks,
#                   5 spend, 6 conversions, 7 revenue, 8 age ...
def split_file(path, parts):
    """INPUT SPLIT: byte ranges that begin and end on whole lines."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.readline()                       # skip the header
        cuts = [f.tell()]
        for i in range(1, parts):
            f.seek(max(size * i // parts, cuts[-1]))
            f.readline()
            cuts.append(f.tell())
    cuts.append(size)
    return [(path, a, b) for a, b in zip(cuts, cuts[1:]) if b > a]


def mapper(split):
    """MAP + COMBINE: read one split, emit (key, partial totals)."""
    path, pos, end = split
    totals = {}
    with open(path, "rb") as f:
        f.seek(pos)
        for line in f:
            if pos >= end:
                break
            pos += len(line)
            c = line.split(b",", 8)
            key = (c[1], c[2])
            t = totals.get(key)
            if t is None:
                t = totals[key] = [0, 0, 0.0, 0, 0.0]
            t[0] += int(c[3])
            t[1] += int(c[4])
            t[2] += float(c[5])
            t[3] += int(c[6])
            t[4] += float(c[7])
    return list(totals.items())


def shuffle(mapped):
    """SHUFFLE: bring all values of the same key together."""
    groups = defaultdict(list)
    for pairs in mapped:
        for key, value in pairs:
            groups[key].append(value)
    return groups


def reducer(item):
    """REDUCE: add up the partial totals of one key."""
    key, values = item
    return tuple(k.decode() for k in key), [sum(v) for v in zip(*values)]


def run_mapreduce(path, workers=None):
    workers = workers or os.cpu_count()
    parts = max(workers, os.path.getsize(path) // (64 * 1024 * 1024))  # 64 MB blocks
    with Pool(workers) as pool:
        groups = shuffle(pool.map(mapper, split_file(path, parts), chunksize=1))
        return dict(pool.map(reducer, groups.items()))


# ----------------------------------------------------------------- 3. Spark
def spark_session():
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder.master("local[*]").appName("AdBudget")
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.driver.memory", "4g")
             .config("spark.ui.enabled", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark


SPARK_SCHEMA = ("date STRING, campaign STRING, platform STRING, impressions LONG, "
                "clicks LONG, spend DOUBLE, conversions LONG, revenue DOUBLE, "
                "age STRING, gender STRING, city STRING, device STRING")


def run_spark(path, spark=None):
    from pyspark.sql import functions as F
    spark = spark or spark_session()
    df = spark.read.csv(path, header=True, schema=SPARK_SCHEMA)
    rows = df.groupBy(*KEYS).agg(*[F.sum(m).alias(m) for m in METRICS]).collect()
    return {(r["campaign"], r["platform"]): [r[m] for m in METRICS] for r in rows}

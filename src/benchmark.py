"""Time Pandas, MapReduce and Spark on the same job and the same files.

Usage:  python src/benchmark.py [--sizes ...] [--repeats 3]

Each engine runs in its own fresh process. Timing covers reading the CSV and
aggregating it. The median of the repeats is saved to results/benchmark.csv.
Spark start-up is timed separately. If PySpark is missing, Spark is skipped and
nothing is written for it.
"""
import argparse
import json
import os
import resource  # Linux, Mac and Colab only
import statistics
import subprocess
import sys
import time

import pandas as pd

import engines
from generate_data import HERE, path_for

ENGINES = {"Pandas": engines.run_pandas, "MapReduce": engines.run_mapreduce,
           "Spark": engines.run_spark}


def worker(engine, rows, repeats):
    startup, kwargs = 0.0, {}
    if engine == "Spark":
        t = time.perf_counter()
        kwargs["spark"] = engines.spark_session()
        startup = time.perf_counter() - t
    if engine == "Pandas":
        import pandas  # noqa: F401  (keep import time out of the timing)
    times = []
    for _ in range(repeats):
        t = time.perf_counter()
        result = ENGINES[engine](path_for(rows), **kwargs)
        times.append(time.perf_counter() - t)
    # peak memory of the largest single process (Spark's Java process is not covered)
    kb = max(resource.getrusage(w).ru_maxrss
             for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    print("RESULT" + json.dumps(dict(
        times=times, mb=None if engine == "Spark" else kb / 1024, startup=startup,
        result=[[*k, *map(float, v)] for k, v in sorted(result.items())])))


def same(a, b):
    return len(a) == len(b) and all(
        x[:2] == y[:2] and all(abs(p - q) <= 1e-6 * max(1, abs(p))
                               for p, q in zip(x[2:], y[2:])) for x, y in zip(a, b))


def main(sizes, repeats):
    try:
        import pyspark  # noqa: F401
        names = list(ENGINES)
    except ImportError:
        names = ["Pandas", "MapReduce"]
        print("PySpark is not installed: Spark skipped.")
    rows_out = []
    for rows in sizes:
        reference = None
        for name in names:
            p = subprocess.run([sys.executable, __file__, "--worker", name,
                                "--sizes", str(rows), "--repeats", str(repeats)],
                               capture_output=True, text=True)
            line = [x for x in p.stdout.splitlines() if x.startswith("RESULT")]
            if not line:
                print(f"{rows:>10,} {name:<10} FAILED\n{p.stderr[-800:]}")
                continue
            r = json.loads(line[0][6:])
            reference = reference or r["result"]
            ok = same(reference, r["result"])
            sec = statistics.median(r["times"])
            rows_out.append(dict(rows=rows, engine=name, seconds=round(sec, 4),
                                 rows_per_second=round(rows / sec),
                                 peak_mb=r["mb"] and round(r["mb"]),
                                 startup_seconds=round(r["startup"], 2),
                                 repeats=repeats, same_answer=ok))
            print(f"{rows:>10,} {name:<10} {sec:9.3f} s   {r['mb'] or 0:6.0f} MB   same answer: {ok}", flush=True)
    if "Spark" in names:
        print("(Spark memory is not measured, so it shows 0.)")
    out = os.path.join(HERE, "results", "benchmark.csv")
    pd.DataFrame(rows_out).to_csv(out, index=False)
    json.dump(dict(cpu_cores=os.cpu_count(), python=sys.version.split()[0]),
              open(os.path.join(HERE, "results", "machine.json"), "w"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+",
                    default=[10_000, 100_000, 1_000_000, 10_000_000])
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--worker")
    a = ap.parse_args()
    worker(a.worker, a.sizes[0], a.repeats) if a.worker else main(a.sizes, a.repeats)

"""Automated tests.   Run:  python -m pytest tests -v"""
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))

import engines  # noqa: E402
from analysis import kpis  # noqa: E402
from clean import add_problems, clean  # noqa: E402
from generate_data import PLATFORMS, SEASONS, generate, make_chunk, path_for  # noqa: E402
from recommend import fit_curves, optimise, revenue_of, whole_percent  # noqa: E402


@pytest.fixture(scope="session")
def small():
    if not os.path.exists(path_for(10_000)):
        generate(10_000)
    return pd.read_csv(path_for(10_000))


def test_data_has_the_12_columns_in_the_brief(small):
    assert list(small) == ["date", "campaign", "platform", "impressions", "clicks", "spend",
                           "conversions", "revenue", "age", "gender", "city", "device"]
    assert len(small) == 10_000 and set(small.platform) == set(PLATFORMS)


def test_data_is_possible(small):
    assert (small.clicks <= small.impressions).all()
    assert (small.conversions <= small.clicks).all()
    assert (small[["spend", "revenue"]] >= 0).all().all()


def test_same_seed_gives_same_data():
    pd.testing.assert_frame_equal(make_chunk(3, 500), make_chunk(3, 10_000).iloc[:500])


def test_eid_sale_only_runs_in_its_season(small):
    days = small[small.campaign == "Eid Sale"].date.str[5:]
    assert len(days) and all(any(a <= d <= b for a, b in SEASONS["Eid Sale"]) for d in days)


def test_kpi_formulas_by_hand():
    df = pd.DataFrame(dict(g=["x", "x"], impressions=[1000, 3000], clicks=[10, 30],
                           spend=[100.0, 300.0], conversions=[1, 3], revenue=[500.0, 1500.0]))
    k = kpis(df, "g").loc["x"]
    assert (k["CTR_%"], k.CPC, k.CPA, k["CVR_%"], k.ROAS) == (1.0, 10.0, 100.0, 10.0, 5.0)


def test_cleaning_finds_every_problem(small):
    messy, added = add_problems(small)
    good, found = clean(messy)
    assert found == added
    assert not good.isna().any().any() and (good.clicks <= good.impressions).all()


def test_cleaning_leaves_good_data_alone(small):
    good, found = clean(small)
    assert sum(found.values()) == 0
    pd.testing.assert_frame_equal(good, small)


def test_mapreduce_equals_pandas(small):
    a = engines.run_pandas(path_for(10_000))
    for workers in (1, 2, 3):
        b = engines.run_mapreduce(path_for(10_000), workers)
        assert a.keys() == b.keys()
        assert all(np.allclose(a[k], b[k]) for k in a)


def test_hadoop_scripts_equal_pandas(small):
    src = os.path.join(HERE, "src")
    with open(path_for(10_000)) as f:
        mapped = subprocess.run([sys.executable, os.path.join(src, "hadoop_mapper.py")],
                                stdin=f, capture_output=True, text=True, check=True).stdout
    out = subprocess.run([sys.executable, os.path.join(src, "hadoop_reducer.py")],
                         input="\n".join(sorted(mapped.splitlines())) + "\n",
                         capture_output=True, text=True, check=True).stdout
    got = {tuple(x.split("\t")[0].split("|")): [float(v) for v in x.split("\t")[1:]]
           for x in out.splitlines()}
    a = engines.run_pandas(path_for(10_000))
    assert a.keys() == got.keys() and all(np.allclose(a[k], got[k], atol=0.01) for k in a)


def test_spark_equals_pandas(small):
    pytest.importorskip("pyspark", reason="PySpark is not installed")
    a, b = engines.run_pandas(path_for(10_000)), engines.run_spark(path_for(10_000))
    assert a.keys() == b.keys() and all(np.allclose(a[k], b[k]) for k in a)


CURVES = pd.DataFrame(dict(a=[800.0, 80, 90, 60, 50], b=[0.6, 0.8, 0.78, 0.72, 0.75]),
                      index=["Google", "Instagram", "Facebook", "TikTok", "YouTube"])


def test_engine_learns_the_right_curves():
    r = np.random.default_rng(0)
    s = pd.DataFrame(r.lognormal(12, 0.4, (52, 5)), columns=CURVES.index)
    week = r.lognormal(0, 0.3, (52, 1))
    got = fit_curves(s, CURVES.a * s ** CURVES.b * week)
    assert np.allclose(got.b, CURVES.b)


@pytest.mark.parametrize("budget,lo,hi", [(1e6, .05, .4), (5e5, 0, 1), (3e6, .1, .3), (1e6, .2, .2)])
def test_budget_adds_up_and_respects_limits(budget, lo, hi):
    x = optimise(CURVES, budget, lo, hi)
    assert abs(x.sum() - budget) < 1
    assert (x >= lo * budget - 1).all() and (x <= hi * budget + 1).all()
    assert whole_percent(x / budget).sum() == 100


def test_no_random_plan_beats_the_engine():
    best = revenue_of(CURVES, optimise(CURVES, 1e6, 0, 1)).sum()
    r = np.random.default_rng(1)
    assert all(revenue_of(CURVES, p * 1e6).sum() <= best + 1 for p in r.dirichlet(np.ones(5), 5000))


def test_impossible_limits_are_refused():
    with pytest.raises(ValueError):
        optimise(CURVES, 1e6, 0.05, 0.10)


def test_saved_curves_give_the_saved_plan():
    """The dashboard uses the saved curves, so they must lead to the same split."""
    path = os.path.join(HERE, "results", "recommendation.csv")
    if not os.path.exists(path):
        pytest.skip("run src/recommend.py first")
    saved = pd.read_csv(path, index_col=0)
    budget = saved.budget_rs.sum()
    again = whole_percent(optimise(saved[["a", "b"]], budget) / budget)
    assert (again == saved["share_%"]).all()

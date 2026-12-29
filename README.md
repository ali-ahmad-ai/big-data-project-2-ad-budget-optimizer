# Big Data Analytics, Project 2: Digital Advertising Budget Optimizer

Where should a company spend its next Rs. 1 million: Facebook, Instagram, Google,
TikTok or YouTube?

This project simulates advertising data, cleans it, calculates the KPIs, compares
Pandas, MapReduce and Spark on up to 10 million records, and recommends a budget
split. All data is simulated.

![Budget planner](screenshots/7_dashboard_planner.png)

## Result

| Platform | Recommended share | Old share |
|---|---|---|
| Google | 40% | 55% |
| Instagram | 28% | 14% |
| Facebook | 22% | 20% |
| TikTok | 5% | 8% |
| YouTube | 5% | 4% |

In a back-test on October to December, this plan earned 1.0% more than the old
spending pattern and 14.6% more than an equal split.

## Run it in Google Colab

1. Download `ad_budget_optimizer.zip`, which holds the full project.
2. Open https://colab.research.google.com and upload `Budget_Optimizer_Colab.ipynb`.
3. Choose **Runtime > Run all** and upload the ZIP file when asked.
4. The last cell downloads the report with your results.

## Run it on a computer

You need Python 3.10 or later on Linux or Mac. Spark also needs Java 17 or later.
On Windows, use Colab or WSL. Unzip `ad_budget_optimizer.zip`, then:

    pip install -r requirements.txt
    python run_all.py

This needs about 1.2 GB of disk space. Without Spark installed, the Spark parts are
skipped. For another budget: `python src/recommend.py --budget 2000000`

## Steps

| Step | File | What it does |
|---|---|---|
| 1 | `src/generate_data.py` | 10,000 to 10 million records, 12 columns |
| 2 | `src/clean.py` | Finds and fixes six kinds of data problem |
| 3, 4 | `src/analysis.py` | CTR, CPC, CPA, conversion rate, ROAS, revenue, campaigns |
| 5 | `src/engines.py`, `src/benchmark.py` | Pandas vs MapReduce vs Spark |
| 5 | `src/hadoop_mapper.py`, `src/hadoop_reducer.py` | The same job for a Hadoop cluster |
| 6 | `src/recommend.py` | Budget Recommendation Engine |
| 7 | `src/make_dashboard.py` | Builds `dashboard.html` |
| 8 | `tests/test_project.py` | Automated tests |

`Project_Report.pdf` explains the method and the results.

![ROAS by campaign and platform](charts/campaign_platform.png)

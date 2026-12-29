"""Run the whole project, step by step.

Usage:  python run_all.py          (about 5 minutes; needs about 1.2 GB of disk)

The output of the main steps is also saved as a picture in screenshots/.
"""
import os
import subprocess
import sys
import time

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [  # (title, command, picture name)
    ("Generate data", ["src/generate_data.py"], "1_generate"),
    ("Clean data", ["src/clean.py"], "2_clean"),
    ("Calculate KPIs", ["src/analysis.py"], "3_kpis"),
    ("Recommend a budget", ["src/recommend.py"], "4_recommend"),
    ("Compare Pandas, MapReduce and Spark", ["src/benchmark.py"], "5_benchmark"),
    ("Run the tests", ["-m", "pytest", "tests", "-v", "--no-header", "-p", "no:cacheprovider",
                       "--color=no", "-rs", "-W", "ignore"], "6_tests"),
    ("Draw the charts", ["src/make_charts.py"], None),
    ("Build the dashboard", ["src/make_dashboard.py"], None),
    ("Write the report", ["src/make_report.py"], None),
]


def picture(text, name):
    """Draw a command and its real output in a terminal style."""
    font = ImageFont.truetype(font_manager.findfont("DejaVu Sans Mono"), 22)
    lines = text.rstrip().splitlines()
    w = int(max(font.getlength(x) for x in lines)) + 56
    img = Image.new("RGB", (w, 30 * len(lines) + 48), "#1e1e1e")
    d = ImageDraw.Draw(img)
    for i, x in enumerate(lines):
        color = "#7fc8ff" if x.startswith("$ ") else "#efefef"
        d.text((28, 24 + 30 * i), x, font=font, fill=color)
    img.save(os.path.join(HERE, "screenshots", name + ".png"))


if __name__ == "__main__":
    for d in ("data", "results", "charts", "screenshots"):
        os.makedirs(os.path.join(HERE, d), exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", COLUMNS="100")
    for n, (title, cmd, name) in enumerate(STEPS, 1):
        print(f"\n=== Step {n} of {len(STEPS)}: {title} ===", flush=True)
        t = time.time()
        p = subprocess.run([sys.executable, *cmd], cwd=HERE, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(p.stdout, flush=True)
        if name:
            picture("$ python " + " ".join(c for c in cmd if not c.startswith(("--", "no:", "-p", "-r", "-W", "ignore"))
                                           ) + "\n" + p.stdout, name)
        if p.returncode:
            sys.exit(f"Step {n} failed, so the run stopped here.")
        print(f"({time.time() - t:.0f} s)")

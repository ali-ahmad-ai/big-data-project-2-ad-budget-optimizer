"""Build Project_Report.docx from the files in results/ and charts/.

Run it again after a benchmark: the Spark column fills itself in.
"""
import json
import os

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from generate_data import HERE, PLATFORMS


REPO = "https://github.com/ali-ahmad-ai/big-data-project-2-ad-budget-optimizer"


def res(name, **kw):
    return pd.read_csv(os.path.join(HERE, "results", name), **kw)


doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Inches(8.27), Inches(11.69)
s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1)
for style, size in [("Normal", 11), ("Title", 24), ("Heading 1", 15), ("Heading 2", 12)]:
    f = doc.styles[style].font
    f.name, f.size, f.color.rgb = "Calibri", Pt(size), RGBColor(0x19, 0x19, 0x19)
    rf = doc.styles[style].element.get_or_add_rPr().get_or_add_rFonts()
    for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rf.attrib.pop(qn("w:" + a), None)
doc.styles["Normal"].paragraph_format.space_after = Pt(8)


def para(text, style=None):
    return doc.add_paragraph(text, style)


def table(head, rows, widths, text_cols=()):
    t = doc.add_table(rows=0, cols=len(head), style="Table Grid")
    t.autofit = False
    for col, w in zip(t.columns, widths):
        col.width = Inches(w)
    for n, row in enumerate([head] + rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Inches(widths[i])
            q = cells[i].paragraphs[0]
            q.paragraph_format.space_after = Pt(2)
            q.paragraph_format.space_before = Pt(2)
            run = q.add_run(str(v))
            run.font.size, run.bold = Pt(10), n == 0
            if i and i not in text_cols:
                q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if n == 0:
                sh = OxmlElement("w:shd")
                for k, val in (("val", "clear"), ("color", "auto"), ("fill", "E3EEFB")):
                    sh.set(qn("w:" + k), val)
                cells[i]._tc.get_or_add_tcPr().append(sh)
        trp = t.rows[-1]._tr.get_or_add_trPr()
        trp.append(OxmlElement("w:cantSplit"))
        if n == 0:
            trp.append(OxmlElement("w:tblHeader"))
        if n < len(rows):
            for cell in cells:
                cell.paragraphs[0].paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


FIG = [0]


def picture(name, caption, width=6.1, folder="charts"):
    if not os.path.exists(os.path.join(HERE, folder, name)):
        return
    q = doc.add_paragraph()
    q.paragraph_format.keep_with_next = True
    q.add_run().add_picture(os.path.join(HERE, folder, name), width=Inches(width))
    FIG[0] += 1
    r = para(f"Figure {FIG[0]}. {caption}").runs[0]
    r.italic, r.font.size = True, Pt(10)


def h1(text):
    doc.add_heading(text, 1)


def h2(text):
    doc.add_heading(text, 2)


def points(*items, style="List Bullet"):
    for t in items:
        para(t, style)


p, c = res("kpi_platform.csv", index_col=0), res("kpi_campaign.csv", index_col=0)
rec, bt = res("recommendation.csv", index_col=0), res("backtest.csv", index_col=0)
b, sc = res("benchmark.csv"), res("scenarios.csv")
pc = res("kpi_platform_campaign.csv")
month = res("kpi_month.csv", index_col=0)
seg = {k: res(f"kpi_{k}.csv", index_col=0) for k in ("age", "gender", "city", "device")}


def load_json(name):
    with open(os.path.join(HERE, "results", name)) as f:
        return json.load(f)


machine, cl, plan = (load_json(n) for n in
                     ("machine.json", "cleaning.json", "recommendation.json"))
budget = plan["budget"]
has_spark = (b.engine == "Spark").any()
split = ", ".join(f"{n} {v:.0f}%" for n, v in rec["share_%"].items())
new, old, eq, simple = (bt.loc[n] for n in
                        ("Engine", "Old spending pattern", "Equal split", "Simple KPI score"))


def versus(x, y):
    d = 100 * (x / y - 1)
    return f"{abs(d):.1f}% {'more' if d >= 0 else 'less'}"


# ------------------------------------------------------------------ first page
doc.add_paragraph("Digital Advertising Budget Optimizer", "Title")
para("Project 2, Big Data Analytics")
para("Name: Ali Ahmad     Roll no.: F2023376095     Date: 29 December 2026")
q = doc.add_paragraph("GitHub: ")
link = OxmlElement("w:hyperlink")
link.set(qn("r:id"), doc.part.relate_to(
    REPO, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
    is_external=True))
run = q.add_run(REPO)
run.font.color.rgb, run.underline = RGBColor(0x17, 0x57, 0xAC), True
link.append(run._r)
q._p.append(link)

h1("1. Summary")
para(f"A company advertises on Facebook, Instagram, Google, TikTok and YouTube. Management "
     f"asks where to spend the next Rs. {budget:,.0f}. This project simulates the company's "
     f"advertising data, cleans it, measures every platform and campaign, compares three "
     f"ways to process up to 10 million records, and recommends a split.")
para(f"Recommended split: {split}.").runs[0].bold = True
para(f"Expected revenue is Rs. {plan['new_revenue']:,.0f}. When the engine was tested on "
     f"October to December, months it had not seen, its plan earned "
     f"{versus(new.revenue_rs, old.revenue_rs)} than the old spending pattern and "
     f"{versus(new.revenue_rs, eq.revenue_rs)} than an equal split.")
para("All data is simulated. The results show that the method works. They are not real "
     "market figures.")

h2("Requirements checklist")
table(["Requirement in the brief", "Where it is done", "Status"], [
    ["Five platforms, 12 data fields", "Step 1", "Done"],
    ["CTR, CPC, CPA, conversion rate, ROAS, revenue", "Step 3", "Done"],
    ["Campaign performance", "Step 4", "Done"],
    ["10,000 to 10 million records", "Steps 1 and 5", "Done"],
    ["Pandas vs MapReduce vs Spark", "Step 5",
     "Done" if has_spark else "Spark not run yet"],
    ["Marketing Budget Recommendation Engine", "Step 6", "Done"],
    ["Where to spend the next Rs. 1 million", "Step 6", "Done"]],
    [3.3, 1.5, 1.45], text_cols=(1, 2))
para("Added beyond the brief: a data cleaning step, an interactive dashboard, automated "
     "tests and a back-test of the recommendation.")

# ---------------------------------------------------------------------- step 1
h1("2. Step 1: Generate the data")
para("Each record has the 12 fields in the brief: date, campaign, platform, impressions, "
     "clicks, spend, conversions, revenue, age, gender, city and device. Files are made "
     "with 10,000, 100,000, 1 million and 10 million records. A fixed random seed gives "
     "the same data every time.")
picture("1_generate.png", "Output of the data generator.", 4.2, "screenshots")
para("The simulation starts from the assumptions below. Effects for campaign, age, city "
     "and device, and random variation, are then added.")
table(["Platform", "Click rate", "Cost per click", "Conv. rate", "Rs. per conversion", "Power"],
      [[n, f"{v['ctr']:.1%}", f"Rs. {v['cpc']:.0f}", f"{v['cvr']:.1%}", f"{v['aov']:,}",
        f"{v['power']:.2f}"] for n, v in PLATFORMS.items()], [1.2, 0.95, 1.1, 0.95, 1.3, 0.75])
para("Two features make the data more realistic:")
points("Seasons. Ramadan Offer, Eid Sale, Independence Day Sale, 11.11 Sale and Winter "
       "Collection run only in their own weeks. The other three campaigns run all year.",
       "Diminishing returns. The first rupees on a platform reach the best customers and later "
       "rupees earn less. Power sets how fast this happens: with 0.60, doubling the spend "
       "gives about 1.5 times the revenue.")

# ---------------------------------------------------------------------- step 2
h1("3. Step 2: Clean the data")
para("Real advertising exports contain mistakes. To show cleaning, six kinds of problem "
     "were added to the 1 million row file on purpose. The cleaning code then had to find "
     "them without being told where they were.")
table(["Problem", "Added", "Found", "Action"],
      [[k.replace("_", " ").capitalize(), f"{cl['added'][k]:,}", f"{v:,}", cl["action"][k]]
       for k, v in cl["found"].items()], [2.1, 0.9, 0.9, 2.35], text_cols=(3,))
para(f"The raw file had {cl['raw']:,} rows and the clean file has {cl['clean']:,}. All "
     f"results in Steps 3, 4 and 6 use the clean file." if cl["added"] == cl["found"] else
     "WARNING: some problems were not found.")
picture("2_clean.png", "Output of the cleaning step.", 5.0, "screenshots")

# ---------------------------------------------------------------------- step 3
h1("4. Step 3: Calculate the KPIs")
table(["KPI", "Formula", "Meaning"], [
    ["CTR", "clicks ÷ impressions × 100", "How often people click"],
    ["CPC", "spend ÷ clicks", "Cost of one click"],
    ["CPA", "spend ÷ conversions", "Cost of one conversion"],
    ["Conversion rate", "conversions ÷ clicks × 100", "How many clicks become sales"],
    ["ROAS", "revenue ÷ spend", "Revenue for each rupee spent"]], [1.4, 2.3, 2.55],
    text_cols=(1, 2))
para("Totals are added up first and then divided. Averaging the ratio of every row would "
     "give small ads the same weight as large ones.")
h2("Platform results")
table(["Platform", "Spend, Rs. m", "Revenue, Rs. m", "CTR", "CPC", "CPA", "Conv. rate", "ROAS"],
      [[n, f"{r.spend/1e6:,.1f}", f"{r.revenue/1e6:,.1f}", f"{r['CTR_%']:.2f}%", f"{r.CPC:.2f}",
        f"{r.CPA:,.0f}", f"{r['CVR_%']:.2f}%", f"{r.ROAS:.2f}"] for n, r in p.iterrows()],
      [0.95, 0.8, 0.9, 0.7, 0.65, 0.65, 0.8, 0.8])
cheap = p.CPC.idxmin()
para(f"{p.index[0]} has the best ROAS ({p.ROAS.iloc[0]:.2f}) and {p.index[-1]} the lowest "
     f"({p.ROAS.iloc[-1]:.2f}). {cheap} has the cheapest clicks (Rs. {p.CPC[cheap]:.2f}), but "
     f"only {p['CVR_%'][cheap]:.2f}% of them convert. Cheap clicks alone are not a good reason "
     f"to spend more.")
picture("platform_kpis.png", "Main KPIs by platform.", 5.6)
h2("Audience results")
table(["Group", "Best", "ROAS", "Lowest", "ROAS"],
      [[k.title(), t.index[0], f"{t.ROAS.iloc[0]:.2f}", t.index[-1], f"{t.ROAS.iloc[-1]:.2f}"]
       for k, t in ((k, t.drop("Unknown", errors="ignore")) for k, t in seg.items())],
      [1.25, 1.3, 1.1, 1.3, 1.1], text_cols=(1, 3))
para("Men and women behave the same in the simulation, so the small gender difference is "
     "only chance.")
picture("3_kpis.png", "Output of the KPI step.", 5.0, "screenshots")

# ---------------------------------------------------------------------- step 4
h1("5. Step 4: Campaign performance")
table(["Campaign", "Spend, Rs. m", "Revenue, Rs. m", "CPA", "Conv. rate", "ROAS"],
      [[n, f"{r.spend/1e6:,.1f}", f"{r.revenue/1e6:,.1f}", f"{r.CPA:,.0f}",
        f"{r['CVR_%']:.2f}%", f"{r.ROAS:.2f}"] for n, r in c.iterrows()],
      [1.85, 0.95, 1.05, 0.75, 0.9, 0.75])
top = pc.loc[pc.ROAS.idxmax()]
low = pc.loc[pc.ROAS.idxmin()]
para(f"{c.index[0]} is the best campaign, with a ROAS of {c.ROAS.iloc[0]:.2f}. "
     f"{c.index[-1]} is the lowest at {c.ROAS.iloc[-1]:.2f}. Its purpose is to reach new "
     f"people, so it should not be judged on immediate sales alone.")
picture("campaign_platform.png", "ROAS for every campaign on every platform.", 5.7)
para(f"The best combination is {top.campaign} on {top.platform} ({top.ROAS:.2f}). The weakest "
     f"is {low.campaign} on {low.platform} ({low.ROAS:.2f}).")
picture("month_roas.png", "ROAS by month.", 5.6)
names = pd.to_datetime(month.index + "-01").strftime("%B")
para(f"ROAS was highest in {names[month.ROAS.argmax()]} and lowest in "
     f"{names[month.ROAS.argmin()]}. Months with sale campaigns tend to do better. How much "
     f"was spent in each week also matters.")

# ---------------------------------------------------------------------- step 5
h1("6. Step 5: Pandas, MapReduce and Spark")
para("Every engine did the same job: read the CSV file and total impressions, clicks, "
     "spend, conversions and revenue for each campaign and platform. Every engine that ran "
     "gave the same totals." if b.same_answer.all() else
     "WARNING: the engines' totals differ.")
piv = b.pivot(index="rows", columns="engine", values="seconds")
engines = ["Pandas", "MapReduce", "Spark"]
table(["Rows"] + [f"{n} (s)" for n in engines],
      [[f"{n:,}"] + [f"{r[e]:.3f}" if e in r and pd.notna(r[e]) else "Not run yet"
                     for e in engines] for n, r in piv.iterrows()], [1.6, 1.5, 1.5, 1.5])
para(f"Times are the median of {b.repeats.iloc[0]} runs on a computer with "
     f"{machine['cpu_cores']} CPU cores.")
picture("benchmark.png", "Time by number of rows.", 5.6)
big = piv.iloc[-1].dropna().sort_values()
mem = b[b.rows == b.rows.max()].set_index("engine").peak_mb
para(f"At {piv.index[-1]:,} rows, {big.index[0]} was fastest ({big.iloc[0]:.1f} s) and "
     f"{big.index[-1]} slowest ({big.iloc[-1]:.1f} s). Pandas needed {mem['Pandas']:,.0f} MB "
     f"of memory. The largest MapReduce process needed {mem['MapReduce']:,.0f} MB.")
points("Pandas is the simplest. It uses one CPU core, and its memory use grows with the file.",
       "MapReduce splits the file, totals each part in parallel (map), groups the parts by key "
       "(shuffle) and adds them up (reduce). It reads line by line, so its memory use stays "
       "almost the same. Here it runs as Python processes on one computer. Mapper and reducer "
       "scripts for a Hadoop cluster are also included and tested.",
       "Spark runs in parallel and can spread a job over many computers. It has a start-up "
       "cost, so it is most useful for data too large for one machine.")
if has_spark:
    st = b[b.engine == "Spark"].startup_seconds.median()
    para(f"Spark start-up took about {st:.1f} s and is not included in the table.")
else:
    para("Spark has not been run yet. Run the notebook in Google Colab to fill in this "
         "column.").runs[0].bold = True
picture("5_benchmark.png", "Output of the speed test.", 5.4, "screenshots")

# ---------------------------------------------------------------------- step 6
h1("7. Step 6: Budget Recommendation Engine")
para("The average ROAS does not say where the next rupee should go. A platform can have a "
     "high average and still be full, so that extra money earns little. The engine works "
     "in four steps:")
points("Add up spend and revenue for each platform and week.",
       "Learn a response curve for each platform: revenue = a × spend^b. The effect of "
       "each week, such as Eid, is removed first.",
       "Move money to the platform where the next rupee earns the most, until no move helps.",
       f"Keep every platform between {plan['min_share']:.0%} and {plan['max_share']:.0%}, so "
       f"the company does not depend on one platform.", style="List Number")
picture("response_curves.png",
        "Response curves. Each dot is one week. The lines bend because returns fall.", 6.2)
err = (rec.b - rec.true_b).abs().max()
para(f"The learned values of b are within {err:.2f} of the true values used in the "
     f"simulation, so the engine learned the curves correctly.")
h2("Recommendation")
table(["Platform", "Share", "90% range", "Budget (Rs.)", "Expected revenue (Rs.)", "Old share"],
      [[n, f"{r['share_%']:.0f}%", f"{r['low_%']:.0f} to {r['high_%']:.0f}%",
        f"{r.budget_rs:,.0f}", f"{r.expected_revenue_rs:,.0f}", f"{r['old_share_%']:.0f}%"]
       for n, r in rec.iterrows()]
      + [["Total", "100%", "", f"{budget:,.0f}", f"{rec.expected_revenue_rs.sum():,.0f}", ""]],
      [1.1, 0.7, 1.05, 1.1, 1.5, 0.8])
para("The 90% range shows how much the share moves when the weeks are resampled 300 times. "
     "Platforms at the minimum or maximum do not move.")
picture("recommendation.png", "Recommended and old shares.", 5.4)
up, down = (rec["share_%"] - rec["old_share_%"]).idxmax(), (rec["share_%"] - rec["old_share_%"]).idxmin()
para(f"The main change is less money on {down} and more on {up}. {down} still has a high "
     f"average ROAS, but it already receives {rec['old_share_%'][down]:.0f}% of the spending "
     f"and its returns fall fastest.")
picture("4_recommend.png", "Output of the engine.", 6.1, "screenshots")
h2("Back-test")
para("The engine learned from January to September. Its plan was then checked on October to "
     "December. The past cannot be replayed with a different budget, so this check uses the "
     "simulation's true curves, set to the revenue level seen in those months.")
table(["Plan", "Revenue (Rs.)", "ROAS", "Largest platform share"],
      [[n, f"{r.revenue_rs:,.0f}", f"{r.ROAS:.2f}", f"{r.biggest_platform_pct:.0f}%"]
       for n, r in bt.sort_values("revenue_rs", ascending=False).iterrows()],
      [2.2, 1.4, 0.9, 1.75])
para(f"The engine earned {versus(new.revenue_rs, old.revenue_rs)} than the old pattern, "
     f"{versus(new.revenue_rs, simple.revenue_rs)} than a simple KPI score and "
     f"{versus(new.revenue_rs, eq.revenue_rs)} than an equal split. The gain over the old "
     f"pattern is small. The new plan also depends less on one platform: its largest share is "
     f"{new.biggest_platform_pct:.0f}% instead of {old.biggest_platform_pct:.0f}%.")
h2("What if the budget changes?")
table(["Budget (Rs.)", "Expected revenue (Rs.)", "ROAS"],
      [[f"{r.budget_rs:,.0f}", f"{r.revenue_rs:,.0f}", f"{r.ROAS:.2f}"]
       for r in sc.itertuples()], [1.8, 2.2, 1.2])
para("Revenue rises with the budget, but ROAS falls. This is the effect of diminishing "
     "returns.")

# ---------------------------------------------------------------------- step 7
h1("8. Step 7: Interactive dashboard")
para("dashboard.html opens in any browser and works without internet. The budget planner "
     "changes the split as the sliders move. The performance section can be filtered by "
     "platform, campaign and month.")
picture("7_dashboard_planner.png", "Budget planner.", 6.1, "screenshots")
picture("8_dashboard_filtered.png", "Performance section filtered to Instagram and Eid Sale.",
        5.6, "screenshots")

# ---------------------------------------------------------------------- step 8
h1("9. Step 8: Testing")
para("Automated tests check the parts where a mistake would change the results.")
table(["Area", "What is tested"], [
    ["Data", "12 columns, possible values, same seed gives same data, seasons"],
    ["KPIs", "Every formula against an example worked out by hand"],
    ["Cleaning", "Every added problem is found and good data is left alone"],
    ["Engines", "MapReduce, Hadoop scripts and Spark give the same totals as Pandas"],
    ["Budget", "Adds up to 100%, respects the limits, beats 5,000 random plans, refuses "
               "impossible limits"],
    ["Curves", "The engine finds the right curves in data where the answer is known"]],
    [1.2, 5.05], text_cols=(1,))
picture("6_tests.png", "Output of the test run.", 5.5, "screenshots")
if not has_spark:
    para("The Spark test is skipped in this run because Spark was not installed.")

h1("10. How to run the project")
points("Open Budget_Optimizer_Colab.ipynb in Google Colab.",
       "Choose Runtime > Run all and upload the project ZIP file when asked.",
       "Every step runs in order. The last cell downloads this report with the new results.",
       style="List Number 2")
para("On a computer with Python, install the packages with pip install -r requirements.txt "
     "and run python run_all.py.")

h1("11. Limitations")
points("The data is simulated. Real platform performance will be different.",
       "The simulation uses the same curve shape that the engine looks for. Real data will "
       "fit less neatly.",
       "Rs. 1 million stands for one average week. A company of another size "
       "would need its own weekly figures.",
       "The model does not include effects between platforms, such as a YouTube ad that leads "
       "to a Google search.",
       "The 5% and 40% limits are management choices and can be changed.")

h1("12. Conclusion")
para(f"For the next Rs. {budget:,.0f}, the recommendation is {split}. It is expected to earn "
     f"Rs. {plan['new_revenue']:,.0f}. {c.index[0]} campaigns and the "
     f"{seg['age'].index[0]} age group gave the best returns. The same method can be used on "
     f"real data that has the same 12 columns.")

foot = s.footer.paragraphs[0]
foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
    run = foot.add_run()
    if kind:
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
    else:
        el = OxmlElement("w:instrText")
        el.text = text
    run._r.append(el)

out = os.path.join(HERE, "Project_Report.docx")
doc.save(out)
print("Saved Project_Report.docx")

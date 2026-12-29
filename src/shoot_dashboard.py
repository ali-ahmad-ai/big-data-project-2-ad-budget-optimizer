"""Take the two dashboard screenshots for the report. Needs playwright."""
import os

from playwright.sync_api import sync_playwright

from generate_data import HERE

OUT = os.path.join(HERE, "screenshots")
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport=dict(width=1160, height=800), device_scale_factor=1.5)
    page.goto("file://" + os.path.join(HERE, "dashboard.html"))
    page.screenshot(path=os.path.join(OUT, "7_dashboard_planner.png"),
                    clip=dict(x=0, y=0, width=1160, height=690))
    page.select_option("#fp", "1")
    page.select_option("#fc", "3")
    top = page.locator(".tiles").bounding_box()["y"] - 130 + page.evaluate("scrollY")
    page.screenshot(path=os.path.join(OUT, "8_dashboard_filtered.png"), full_page=True,
                    clip=dict(x=0, y=top, width=1160, height=880))
    browser.close()
print("Dashboard screenshots saved.")

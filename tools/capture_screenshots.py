"""Capture REAL screenshots of the running dashboard for the README.
1) start the app:   run.bat  /  ./run.sh
2) pip install playwright && python -m playwright install chromium
3) python -m tools.capture_screenshots
Images are written to docs/images/screen_<page>.png (light & dark)."""
from __future__ import annotations

import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
URL = "http://127.0.0.1:8501"
PAGES = ["نمای کلی", "تحلیل جدید", "پردازش تصویر", "دیجیتالیسازی", "کاوش دادهها", "تحلیل ریاضی",
         "تحلیل آماری", "مصورسازی", "گزارشها", "تاریخچه پروژهها"]
SLUG = ["overview", "new", "processing", "digitization", "explorer", "math", "stats", "viz", "reports", "history"]


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("pip install playwright && python -m playwright install chromium")
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1500, "height": 900}, device_scale_factor=1.5)
        pg.goto(URL, wait_until="networkidle"); pg.wait_for_timeout(2500)
        for label, slug in zip(PAGES, SLUG):
            pg.get_by_text(label, exact=False).first.click()
            pg.wait_for_timeout(2500)
            pg.screenshot(path=str(OUT / f"screen_{slug}.png"), full_page=True)
            print("saved", slug)
        pg.get_by_text("حالت تیره").first.click(); pg.wait_for_timeout(2000)
        pg.screenshot(path=str(OUT / "screen_dark.png"), full_page=True)
        b.close()
    print("Done. Replace the preview images in README.md / README_FA.md with docs/images/screen_*.png")


if __name__ == "__main__":
    main()

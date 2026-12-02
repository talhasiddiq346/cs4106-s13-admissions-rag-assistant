"""Captures the report screenshots from the running Streamlit app.

  streamlit run app.py --server.port 8765        # in another terminal
  pip install playwright pillow                   # uses the installed Google Chrome
  python report/take_screenshots.py
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
OUT = Path(__file__).resolve().parent / "screenshots"
ANSWER_TIMEOUT = 300_000  # ms; CPU-only answers can take a minute or more


def main_area(page):
    loc = page.locator('[data-testid="stMainBlockContainer"]')
    return loc if loc.count() else page.locator("section.main")


def ask(page, question):
    page.goto(URL)
    box = page.locator('[data-testid="stChatInputTextArea"]')
    box.wait_for(timeout=60_000)
    box.fill(question)
    box.press("Enter")
    page.get_by_text(re.compile(r"Done in \d")).wait_for(timeout=ANSWER_TIMEOUT)
    page.wait_for_timeout(800)


def expand(page, label):
    summary = page.locator("summary", has_text=label).last
    if summary.count():
        summary.click()
        page.wait_for_timeout(600)


def trim(path: Path) -> None:
    """Crop the empty white space Streamlit leaves below the content."""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255)))
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        pad = 30
        im.crop((0, max(box[1] - pad, 0), im.width, min(box[3] + pad, im.height))).save(path)


def shot(page, name, locator=None):
    path = OUT / name
    (locator or page).screenshot(path=str(path))
    trim(path)
    print("saved", path.name, flush=True)


def run():
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2)

        page.goto(URL)
        page.get_by_text("CUT Admissions AI Assistant").first.wait_for(timeout=60_000)
        page.wait_for_timeout(1500)
        shot(page, "01_home.png")
        page.set_viewport_size({"width": 1360, "height": 1700})  # tall enough for open panels

        ask(page, "What is the tuition fee for BS Computer Science?")
        expand(page, "Sources")
        shot(page, "02_english.png", main_area(page))
        page.locator("summary", has_text="Sources").last.click()
        expand(page, "Agent trace")
        shot(page, "05_trace.png", main_area(page))

        ask(page, "بی ایس کمپیوٹر سائنس کی فیس کتنی ہے؟")
        expand(page, "Verified English answer")
        expand(page, "Sources")
        shot(page, "03_urdu.png", main_area(page))

        ask(page, "BBA ke liye eligibility kya hai?")
        expand(page, "Sources")
        shot(page, "04_roman_urdu.png", main_area(page))

        ask(page, "Who won the cricket match yesterday?")
        shot(page, "06_out_of_scope.png", main_area(page))

        ask(page, "Does CUT offer an MBBS program?")
        shot(page, "07_not_found.png", main_area(page))

        page.get_by_role("tab", name=re.compile("Staff review queue")).click()
        page.wait_for_timeout(800)
        page.locator("summary", has_text="MBBS").last.click()
        page.wait_for_timeout(800)
        shot(page, "08_staff_queue.png", main_area(page))
        browser.close()


if __name__ == "__main__":
    run()

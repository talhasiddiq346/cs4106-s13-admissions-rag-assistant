"""Records a 3-5 minute screen demo of the running app (WebM video).

  streamlit run app.py --server.port 8765        # in another terminal
  pip install playwright                          # uses the installed Google Chrome
  python report/record_demo.py
"""
import re
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
OUT = Path(__file__).resolve().parent / "demo"
SIZE = {"width": 1366, "height": 768}
ANSWER_TIMEOUT = 300_000

CAPTION_JS = """(text) => {
  let el = document.getElementById('demo-caption');
  if (!el) {
    el = document.createElement('div');
    el.id = 'demo-caption';
    el.style.cssText = 'position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:99999;'
      + 'background:rgba(29,63,94,.93);color:#fff;font:600 17px -apple-system,Helvetica,sans-serif;'
      + 'padding:10px 20px;border-radius:8px;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:80%;'
      + 'text-align:center;pointer-events:none';
    document.body.appendChild(el);
  }
  el.textContent = text;
  el.style.display = text ? 'block' : 'none';
}"""


SHOW_CAPTIONS = False   # on-screen subtitles off; the pauses are kept so each step stays visible


def caption(page, text, hold_ms=0):
    if SHOW_CAPTIONS:
        page.evaluate(CAPTION_JS, text)
    if hold_ms:
        page.wait_for_timeout(hold_ms)


def scroll_main(page, pixels):
    page.mouse.move(800, 400)
    page.mouse.wheel(0, pixels)
    page.wait_for_timeout(900)


def ask(page, question, note):
    caption(page, note, 1500)
    box = page.locator('[data-testid="stChatInputTextArea"]')
    box.click()
    box.type(question, delay=45)
    page.wait_for_timeout(600)
    box.press("Enter")
    page.wait_for_timeout(1500)
    caption(page, "Pipeline running locally: language detection → coordinator → specialist agent → "
                  "retrieval → Ollama → validation")
    page.get_by_text(re.compile(r"Done in \d")).last.wait_for(timeout=ANSWER_TIMEOUT)
    page.wait_for_timeout(1200)


def open_panel(page, label, note, hold_ms=3500):
    summary = page.locator("summary", has_text=label).last
    if summary.count():
        summary.scroll_into_view_if_needed()
        summary.click()
        caption(page, note)
        page.wait_for_timeout(700)
        scroll_main(page, 350)
        page.wait_for_timeout(hold_ms)


def run():
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport=SIZE, record_video_dir=str(OUT), record_video_size=SIZE)
        page = context.new_page()

        # --- intro
        page.goto(URL)
        page.get_by_text("CUT Admissions AI Assistant").first.wait_for(timeout=60_000)
        page.wait_for_timeout(1500)
        caption(page, "Local Multilingual RAG-Based Multi-Agent Admissions AI Assistant", 4000)
        caption(page, "CS4106 · Session 13 · Talha Siddiq (b04-0923-000038) & "
                      "Ajwad Muhammad Waseem (b04-0923-000004)", 5000)
        caption(page, "Runs fully offline: Ollama (qwen2.5:3b + nomic-embed-text), Qdrant vector DB, Streamlit UI", 4500)
        caption(page, "Sidebar: local models, knowledge base status (8 documents, 54 chunks), example questions", 4500)

        # --- 1. English
        ask(page, "What is the tuition fee for BS Computer Science?",
            "1 / 5 · English question → Fees & Scholarships Agent")
        caption(page, "Grounded answer with a numbered citation [1]", 3000)
        open_panel(page, "Sources", "Source attribution: document, section, file name and similarity score")
        open_panel(page, "Agent trace", "Agent trace: language, routing decision, validation result and timings", 5000)

        # --- 2. Urdu
        page.goto(URL)
        page.locator('[data-testid="stChatInputTextArea"]').wait_for(timeout=60_000)
        ask(page, "داخلہ ٹیسٹ میں کتنے سوالات ہوتے ہیں؟",
            "2 / 5 · Urdu question: “How many questions are in the admission test?”")
        caption(page, "Answer returned in Urdu (right-to-left)", 3000)
        open_panel(page, "Verified English answer", "The validated English answer is always available")
        open_panel(page, "Sources", "Cited source: Admission Test Guidelines")

        # --- 3. Roman Urdu
        page.goto(URL)
        page.locator('[data-testid="stChatInputTextArea"]').wait_for(timeout=60_000)
        ask(page, "BBA ke liye eligibility kya hai?",
            "3 / 5 · Roman Urdu question → Undergraduate Admissions Agent")
        caption(page, "Answer returned in Roman Urdu", 3000)
        open_panel(page, "Sources", "Cited source: Undergraduate Prospectus › Eligibility Criteria for BBA")

        # --- 4. Two agents
        page.goto(URL)
        page.locator('[data-testid="stChatInputTextArea"]').wait_for(timeout=60_000)
        ask(page, "What is the fee for BS Electrical Engineering and when is the entry test held?",
            "4 / 5 · Two-topic question → coordinator routes to TWO specialist agents")
        caption(page, "Combined answer from the Admission Test Agent and the Fees & Scholarships Agent", 3500)
        open_panel(page, "Sources", "Each part cites its own source document")
        open_panel(page, "Agent trace", "Routing shows both agents were used", 4000)

        # --- 5. Not in documents -> escalation
        page.goto(URL)
        page.locator('[data-testid="stChatInputTextArea"]').wait_for(timeout=60_000)
        ask(page, "Does CUT offer an MBBS program?",
            "5 / 5 · A question the documents cannot answer")
        caption(page, "No answer is invented: the question is escalated to admissions staff with a ticket", 5000)
        page.get_by_role("tab", name=re.compile("Staff review queue")).click()
        caption(page, "Staff review queue (human escalation)", 2000)
        page.locator("summary", has_text="MBBS").last.click()
        page.wait_for_timeout(1500)
        caption(page, "Staff see the question, routing and reason, and can reply", 3000)
        reply = page.locator("textarea").last
        reply.click()
        reply.type("CUT does not offer MBBS. Please see the undergraduate programs list.", delay=35)
        page.wait_for_timeout(800)
        page.get_by_role("button", name="Mark resolved").last.click()
        page.wait_for_timeout(2500)
        caption(page, "Ticket resolved by staff", 3000)

        # --- outro
        page.get_by_role("tab", name=re.compile("Ask Admissions")).click()
        caption(page, "Evaluation (25 queries): 100% routing · 100% retrieval Hit@4 · 0 hallucinated answers", 6000)
        caption(page, "", 500)

        video = page.video.path()
        context.close()
        browser.close()
        final = OUT / "demo_admissions_assistant.webm"
        shutil.move(video, final)
        print("saved", final)


if __name__ == "__main__":
    run()

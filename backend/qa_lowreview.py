import time
from playwright.sync_api import sync_playwright

from qa_config import QA_BASE_URL, QA_COMPANY, QA_EMAIL, QA_PASSWORD

URL = QA_BASE_URL
console_msgs = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.on("console", lambda m: console_msgs.append({"type": m.type, "text": m.text}))
    page.on("pageerror", lambda e: console_msgs.append({"type": "pageerror", "text": str(e)}))

    page.goto(URL + "/login")
    page.fill("#company", QA_COMPANY)
    page.fill("#email", QA_EMAIL)
    page.fill("#password", QA_PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard", timeout=20000)
    time.sleep(1)
    page.goto(URL + "/dashboard/tickets")
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    btn = page.get_by_role("button", name="Classify Audit log export for 2025 with AI")
    btn.click()
    page.wait_for_selector("text=No changes saved yet", timeout=20000)
    time.sleep(1)
    text = page.inner_text("body")
    idx = text.find("AI classification suggestion")
    # find the review block
    print(text[text.find("Audit log export for 2025"):][:1400])
    print("\n===== CONSOLE =====")
    for m in console_msgs:
        if m["type"] in ("error","pageerror","warning"):
            print(m["type"], "|", m["text"])
    page.screenshot(path="qa-screenshots/lowreview_desktop.png", full_page=True)
    browser.close()

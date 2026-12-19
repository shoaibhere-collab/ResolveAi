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

    # classify first ticket
    btn = page.get_by_role("button", name="Classify Refund approval for duplicate charge on INV-20418 with AI")
    btn.click()
    page.wait_for_selector("text=No changes saved yet", timeout=20000)
    time.sleep(1)
    text = page.inner_text("body")
    print("===== AFTER CLASSIFY =====")
    # print relevant section
    idx = text.find("AI classification suggestion")
    print(text[idx:idx+1200])
    page.screenshot(path="qa-screenshots/classify_desktop.png", full_page=True)

    # classify low? none low maybe. Let's classify production email delivery outage (urgent)
    # Click maybe second? We'll just test one more if exists
    print("\n===== CONSOLE ERRORS =====")
    for m in console_msgs:
        if m["type"] in ("error", "pageerror", "warning"):
            print(m["type"], "|", m["text"])
    browser.close()

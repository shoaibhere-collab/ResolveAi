import json, time
from playwright.sync_api import sync_playwright

from qa_config import QA_BASE_URL, QA_COMPANY, QA_EMAIL, QA_PASSWORD

URL = QA_BASE_URL
console_msgs = []
network = []

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.on("console", lambda m: console_msgs.append({"type": m.type, "text": m.text}))
    page.on("pageerror", lambda e: console_msgs.append({"type": "pageerror", "text": str(e)}))
    page.on("requestfailed", lambda r: network.append({"failed": r.url, "err": r.failure}))

    page.goto(URL + "/login")
    page.wait_for_load_state("networkidle")
    page.fill("#company", QA_COMPANY)
    page.fill("#email", QA_EMAIL)
    page.fill("#password", QA_PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard", timeout=20000)
    time.sleep(2)

    # navigate tickets
    page.goto(URL + "/dashboard/tickets")
    page.wait_for_load_state("networkidle")
    time.sleep(3)
    page.screenshot(path="qa-screenshots/tickets_desktop.png", full_page=True)
    html = page.content()
    with open("qa_tickets_desktop.html", "w", encoding="utf-8") as f:
        f.write(html)
    text = page.inner_text("body")
    with open("qa_tickets_text.txt", "w", encoding="utf-8") as f:
        f.write(text)

    print("=== CONSOLE ===")
    for m in console_msgs:
        print(m["type"], "|", m["text"])
    print("=== NETWORK FAILURES ===")
    for n in network:
        print(n)
    print("=== BODY TEXT (first 4000) ===")
    print(text[:4000])

    browser.close()

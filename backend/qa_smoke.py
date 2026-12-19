import time
from playwright.sync_api import sync_playwright

from qa_config import QA_BASE_URL, QA_COMPANY, QA_EMAIL, QA_PASSWORD

URL = QA_BASE_URL
pages = ["/dashboard", "/dashboard/inbox", "/dashboard/conversations", "/dashboard/tickets", "/dashboard/knowledge-base", "/dashboard/settings"]
console = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.on("console", lambda m: console.append((m.type, m.text)))
    page.on("pageerror", lambda e: console.append(("pageerror", str(e))))
    page.goto(URL + "/login")
    page.fill("#company", QA_COMPANY)
    page.fill("#email", QA_EMAIL)
    page.fill("#password", QA_PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard", timeout=20000)
    time.sleep(1)
    for path in pages:
        page.goto(URL + path)
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        print(path, "OK", "overflow=", page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"))
    errs = [c for c in console if c[0] in ("error", "pageerror")]
    print("console errors:", len(errs))
    for e in errs:
        print(e)
    browser.close()

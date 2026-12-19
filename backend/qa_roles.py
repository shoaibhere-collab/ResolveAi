import time
from playwright.sync_api import sync_playwright

from qa_config import (
    QA_BASE_URL,
    QA_COMPANY,
    QA_ADMIN_EMAIL,
    QA_AGENT_EMAIL,
    QA_VIEWER_EMAIL,
    QA_PASSWORD,
    QA_VIEWER_PASSWORD,
)

URL = QA_BASE_URL
accounts = [
    (QA_ADMIN_EMAIL, "admin"),
    (QA_AGENT_EMAIL, "agent"),
    ("viewer? ", None),
]
# viewer account from customers: amelia.hart@brightpath.test is viewer, password demo? Customers created with DEMO_PASSWORD too.
accounts = [
    (QA_ADMIN_EMAIL, "admin"),
    (QA_AGENT_EMAIL, "agent"),
    (QA_VIEWER_EMAIL, "viewer"),
]

for email, role in accounts:
    console_msgs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on("console", lambda m: console_msgs.append({"type": m.type, "text": m.text}))

        page.goto(URL + "/login")
        page.fill("#company", QA_COMPANY)
        page.fill("#email", email)
        page.fill("#password", QA_PASSWORD if email != QA_VIEWER_EMAIL else QA_VIEWER_PASSWORD)
        page.click('button[type="submit"]')
        try:
            page.wait_for_url("**/dashboard", timeout=20000)
        except Exception as e:
            print(role, "LOGIN FAILED", e)
            browser.close()
            continue
        time.sleep(1)
        page.goto(URL + "/dashboard/tickets")
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        # classify a ticket that has priority change: first ticket priority high, suggested high => no change. Need one with change. Use SSO onboarding? priority normal, suggested normal? Let's pick Audit? Actually for approval test need changesPriority true. Let's classify "Production email delivery outage": ticket urgent, suggested urgent => no change. Hmm many suggested same? Check "Refund..." ticket high vs suggested high no change. Let's find ticket where suggested differs from current.
        # We'll just classify first and inspect
        btns = page.get_by_role("button", name="Classify")
        # click first classify button
        first_btn = page.get_by_role("button", name="Classify Zendesk migration attachment limit with AI")
        first_btn.click()
        try:
            page.wait_for_selector("text=No changes saved yet", timeout=20000)
        except Exception:
            pass
        time.sleep(1)
        text = page.inner_text("body")
        has_approve = "Approve changes" in text
        has_readonly = "Read only" in text
        print(f"role={role} email={email} approve_button={has_approve} read_only_badge={has_readonly}")
        # show any console errors
        errs = [m for m in console_msgs if m["type"] in ("error","pageerror")]
        if errs:
            print("  console errors:", errs)
        browser.close()

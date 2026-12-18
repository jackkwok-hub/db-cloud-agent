from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://my.schooltracs.com/ntkhk/app/home?o=ntkhk&b=3#timetable-panel")
    print("Log into SchoolTracs in the browser window, then press ENTER here in PowerShell...")
    input()
    context.storage_state(path="st_auth.json")
    print("Session saved to st_auth.json!")
    browser.close()

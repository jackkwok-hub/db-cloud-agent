from playwright.sync_api import sync_playwright

BROWSER_CHANNEL = "chrome"
PROFILE_DIR = r".\chrome_google_profile"
SHEET_URL = "https://docs.google.com/spreadsheets/d/140OLf100WWx6FwapY0V64RnECkipn3gbhLjDBraG9kA/edit?gid=21750718#gid=21750718"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE_DIR,
        headless=False,
        channel=BROWSER_CHANNEL,
    )
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(SHEET_URL)
    print("Click 'Jack Kwok' and finish signing in until KLN Student Base loads, then press ENTER here...")
    input()
    context.close()
    print("Persistent Chrome profile saved to ./chrome_google_profile!")

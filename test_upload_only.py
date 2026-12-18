import os
import glob
from datetime import date
from playwright.sync_api import sync_playwright

SHEET_URL = "https://docs.google.com/spreadsheets/d/140OLf100WWx6FwapY0V64RnECkipn3gbhLjDBraG9kA/edit?gid=21750718#gid=21750718"

def get_latest_downloaded_file():
    today_str = date.today().strftime("%Y-%m-%d")
    folder = os.path.join(r"C:\Users\jackk\Desktop\NTK_Downloads", today_str)
    files = glob.glob(os.path.join(folder, "*.xlsx"))
    if not files:
        raise FileNotFoundError(f"No .xlsx files found in {folder}")
    return max(files, key=os.path.getmtime)

def main():
    save_path = get_latest_downloaded_file()
    print("Testing upload with existing file:", save_path)

    with sync_playwright() as p:
        gs_browser = p.chromium.launch(headless=False, channel="chrome")
        gs_context = gs_browser.new_context(storage_state="google_auth.json")
        gs_page = gs_context.new_page()

        gs_page.goto(SHEET_URL)
        gs_page.wait_for_timeout(3000)

        if "accounts.google.com" in gs_page.url:
            raise RuntimeError("Google session expired or not logged in. Run 'python save_google_login.py' first.")

        # Match menu button containing 'Arrival Importer' (ignoring leading emoji/icon)
        importer_menu = gs_page.locator(".menu-button", has_text="Arrival Importer")
        importer_menu.wait_for(state="visible", timeout=60000)
        gs_page.wait_for_timeout(1000)

        importer_menu.click()
        gs_page.locator(".goog-menuitem", has_text="Upload Monthly Arrivals").click()

        # Locate the file input inside the Apps Script modal iframe
        print("Waiting for Upload Monthly Arrival Reports dialog...")
        gs_page.wait_for_timeout(3000)
        file_input = None
        target_frame = None
        for frame in gs_page.frames:
            loc = frame.locator("input[type='file']")
            if loc.count() > 0:
                file_input = loc.first
                target_frame = frame
                break

        if not file_input:
            raise RuntimeError("Could not find file upload input inside the Apps Script dialog.")

        file_input.set_input_files(save_path)
        print("Attached file:", save_path)

        # Wait for 'Refresh Selected Tabs' button to enable after file parsing
        refresh_btn = target_frame.get_by_role("button", name="Refresh Selected Tabs")
        refresh_btn.wait_for(state="visible", timeout=30000)
        gs_page.wait_for_timeout(2000)
        refresh_btn.click()
        print("Clicked 'Refresh Selected Tabs' — waiting 30 seconds for sheet update to finish...")
        gs_page.wait_for_timeout(30000)

        print("Upload test complete! Check KLN Student Base to confirm the timestamp updated.")
        gs_browser.close()

if __name__ == "__main__":
    main()

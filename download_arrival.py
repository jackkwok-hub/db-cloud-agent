import os
import calendar
from datetime import date
from playwright.sync_api import sync_playwright

def get_target_date_range():
    today = date.today()
    start_date = today.replace(day=1).strftime("%Y-%m-%d")
    target_month = today.month + 2
    target_year = today.year + (target_month - 1) // 12
    target_month = (target_month - 1) % 12 + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    end_date = date(target_year, target_month, last_day).strftime("%Y-%m-%d")
    return start_date, end_date

def get_dated_download_dir():
    today_str = date.today().strftime("%Y-%m-%d")
    folder = os.path.join(r"C:\Users\jackk\Desktop\NTK_Downloads", today_str)
    os.makedirs(folder, exist_ok=True)
    return folder

start_date, end_date = get_target_date_range()
download_dir = get_dated_download_dir()
print(f"Downloading NTK - Arrival Report ({start_date} to {end_date})...")
print(f"Target folder: {download_dir}")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(storage_state="st_auth.json", accept_downloads=True)
    page = context.new_page()

    page.goto("https://my.schooltracs.com/ntkhk/app/home?o=ntkhk&b=3#timetable-panel")
    page.wait_for_timeout(2000)

    # Dismiss occasional modal popup (e.g., Payment Reminder) if it appears
    ok_btn = page.get_by_text("OK", exact=True)
    if ok_btn.count() > 0 and ok_btn.first.is_visible():
        print("Dismissing popup dialog...")
        ok_btn.first.click()
        page.wait_for_timeout(500)

    page.get_by_text("Report", exact=True).click()
    page.wait_for_timeout(1000)
    page.get_by_text("NTK - Arrival Report", exact=True).click()
    page.wait_for_timeout(1000)

    # Visible inputs order: [0] Header Campus, [1] Center ('KLN Campus'), [2] Start Date, [3] End Date
    visible_inputs = page.locator("input:visible")
    start_box = visible_inputs.nth(2)
    end_box = visible_inputs.nth(3)

    start_box.click()
    start_box.fill(start_date)
    start_box.press("Tab")

    end_box.click()
    end_box.fill(end_date)
    end_box.press("Tab")
    page.wait_for_timeout(500)

    print("Clicked Excel — waiting up to 5 minutes for SchoolTracs to generate the file...")
    with page.expect_download(timeout=300000) as download_info:
        page.get_by_text("Excel", exact=True).click()
    download = download_info.value

    save_path = os.path.join(download_dir, f"NTK_Arrival_Report_{start_date}_to_{end_date}.xlsx")
    download.save_as(save_path)
    print("Saved successfully to:", save_path)

    browser.close()

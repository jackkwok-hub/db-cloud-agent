import asyncio
import calendar
from datetime import date
from browser_use import Agent, Browser

# Store credentials locally here (never sent to the LLM prompt)
SCHOOLTRACS_CREDENTIALS = {
    "https://my.schooltracs.com": {
        "st_login_id": "jack.kwok@ntkhk",
        "st_password": "Ntk855613!",
    }
}

def get_target_date_range():
    today = date.today()
    start_date = today.replace(day=1).strftime("%Y-%m-%d")
    target_month = today.month + 2
    target_year = today.year + (target_month - 1) // 12
    target_month = (target_month - 1) % 12 + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    end_date = date(target_year, target_month, last_day).strftime("%Y-%m-%d")
    return start_date, end_date

async def main():
    start_date, end_date = get_target_date_range()
    print(f"Target Date Range: {start_date} to {end_date}")

    browser = Browser(
        cloud_profile_id="f6ed808a-7498-440f-9882-fbd27777ea1b",
        cloud_proxy_country_code="hk",
        live_view=True,
    )

    task_prompt = (
        f"1. Go to https://my.schooltracs.com/ntkhk/app/home?o=ntkhk&b=3#timetable-panel. "
        f"2. If redirected to the SchoolTracs login page, type st_login_id into 'Login ID', type st_password into 'Password', and click 'Login'. "
        f"3. Once logged in, click the 'Report' tab in the top bar (next to 'Timetable' and 'My Account'). "
        f"4. Under 'Operational Reports' in the left 'Report List', click 'NTK - Arrival Report'. "
        f"5. Ensure 'Center' is 'KLN Campus', set the first Date Range box to '{start_date}' and the 'To' box to '{end_date}'. "
        f"6. Click 'Excel' and wait for the file download to finish."
    )

    agent = Agent(
        task=task_prompt,
        browser=browser,
        sensitive_data=SCHOOLTRACS_CREDENTIALS,
        workspace="./workspace",
        llm="bu-4.0",
    )

    result = await agent.run()
    print("Downloaded files:", result.downloads)
    print("Final summary:", result.final_result())

if __name__ == "__main__":
    asyncio.run(main())

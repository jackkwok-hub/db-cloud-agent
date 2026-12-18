import os
import sys
import json
import base64
import socket
import ctypes
import getpass
import calendar
import http.client
import urllib.request
import urllib.error
from ctypes import wintypes
from datetime import date
from playwright.sync_api import sync_playwright

BROWSER_CHANNEL = "chrome"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ST_AUTH_PATH = os.path.join(BASE_DIR, "st_auth.json")
ST_CREDS_PATH = os.path.join(BASE_DIR, "st_creds.dpapi")
CONFIG_PATH = os.path.join(BASE_DIR, "webapp_config.json")
ST_HOME_URL = "https://my.schooltracs.com/ntkhk/app/home?o=ntkhk&b=3#timetable-panel"


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


_crypt32 = ctypes.windll.crypt32
_kernel32 = ctypes.windll.kernel32

_crypt32.CryptProtectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_DATA_BLOB),
    ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptProtectData.restype = wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB), ctypes.c_void_p, ctypes.POINTER(_DATA_BLOB),
    ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL

_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p


def dpapi_protect(data: bytes) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    if not _crypt32.CryptProtectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        _kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def dpapi_unprotect(data: bytes) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    if not _crypt32.CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        _kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def save_st_credentials(username: str, password: str):
    if not username or not password:
        raise ValueError("Username and password cannot be empty.")
    payload = json.dumps({"username": username, "password": password}).encode("utf-8")
    encrypted = dpapi_protect(payload)
    with open(ST_CREDS_PATH, "wb") as f:
        f.write(encrypted)
    check_u, check_p = load_st_credentials()
    if check_u != username or check_p != password:
        raise RuntimeError("Credential verification failed after encryption.")


def load_st_credentials():
    if not os.path.exists(ST_CREDS_PATH):
        return None, None
    try:
        with open(ST_CREDS_PATH, "rb") as f:
            decrypted = dpapi_unprotect(f.read())
        cfg = json.loads(decrypted.decode("utf-8"))
        return (cfg.get("username") or "").strip(), (cfg.get("password") or "")
    except Exception as e:
        print(f"Warning: could not decrypt st_creds.dpapi ({e}). Re-save credentials on this PC.")
        return None, None


def load_webapp_config():
    if not os.path.exists(CONFIG_PATH):
        raise RuntimeError(f"Missing {CONFIG_PATH}. Re-run the setup to save your Web App URL and token.")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    url = (cfg.get("webapp_url") or "").strip()
    token = (cfg.get("token") or "").strip()
    if not url or not token:
        raise RuntimeError("webapp_config.json is missing 'webapp_url' or 'token'.")
    return url, token


def get_rolling_months(count=3):
    today = date.today()
    months = []
    for offset in range(count):
        m = today.month + offset
        y = today.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        last_day = calendar.monthrange(y, m)[1]
        months.append((
            f"{y:04d}-{m:02d}",
            f"{y:04d}-{m:02d}-01",
            f"{y:04d}-{m:02d}-{last_day:02d}",
        ))
    return months


def get_dated_download_dir():
    today_str = date.today().strftime("%Y-%m-%d")
    base_dir = os.path.join(os.path.expanduser("~"), "Desktop", "NTK_Downloads")
    folder = os.path.join(base_dir, today_str)
    os.makedirs(folder, exist_ok=True)
    return folder, today_str


def encode_file_b64(file_path):
    with open(file_path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def post_json_to_webapp(webapp_url, payload_dict, timeout_msg):
    payload = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(
        webapp_url,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw_body = resp.read().decode("utf-8", errors="replace")
    except (http.client.RemoteDisconnected, TimeoutError, socket.timeout):
        return {"ok": True, "message": timeout_msg}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Web App HTTP {e.code}: {err_body}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error contacting Web App: {e.reason}")

    try:
        result = json.loads(raw_body)
    except json.JSONDecodeError:
        snippet = raw_body[:300].replace("\n", " ")
        raise RuntimeError(f"Web App returned non-JSON response (check deployment access): {snippet}")

    if not result.get("ok"):
        raise RuntimeError(f"Web App import failed: {result.get('error', 'Unknown error')}")

    return result


def upload_arrival_via_webapp(webapp_url, token, file_path, upload_filename):
    return post_json_to_webapp(
        webapp_url,
        {
            "token": token,
            "reportType": "arrival",
            "filename": upload_filename,
            "contentBase64": encode_file_b64(file_path),
        },
        timeout_msg=(
            "Arrival upload sent! Google's proxy closed the idle connection while Apps Script was still "
            "processing in the background. Check your jack.kwok@ntk.edu.hk inbox in ~1 minute."
        ),
    )


def upload_sales_db_via_webapp(webapp_url, token, ts_items, sales_items):
    ts_payload = [
        {"targetMonth": ym, "filename": os.path.basename(fp), "contentBase64": encode_file_b64(fp)}
        for ym, fp in ts_items
    ]
    sales_payload = [
        {"targetMonth": ym, "filename": os.path.basename(fp), "contentBase64": encode_file_b64(fp)}
        for ym, fp in sales_items
    ]
    return post_json_to_webapp(
        webapp_url,
        {
            "token": token,
            "reportType": "sales_db_sync",
            "teachingScoreFiles": ts_payload,
            "salesFiles": sales_payload,
        },
        timeout_msg=(
            "Sales Data Base upload sent! Check your jack.kwok@ntk.edu.hk inbox in ~1 minute "
            "for the confirmation email."
        ),
    )


def upload_sales_backfill(xlsx_path):
    if not os.path.exists(xlsx_path):
        raise RuntimeError(f"Backfill file not found: {xlsx_path}")
    webapp_url, token = load_webapp_config()
    print(f"Uploading historical Daily OS change 2026-27 backfill from: {xlsx_path} ...")
    res = post_json_to_webapp(
        webapp_url,
        {
            "token": token,
            "reportType": "sales_backfill",
            "filename": os.path.basename(xlsx_path),
            "contentBase64": encode_file_b64(xlsx_path),
        },
        timeout_msg="Backfill sent! Check Daily OS change 2026-27 in Sales Data Base in ~30 seconds.",
    )
    print("BACKFILL SUCCESS:", res.get("message", "Completed."))


def click_visible_text(page, text):
    loc = page.get_by_text(text, exact=True)
    for i in range(loc.count()):
        el = loc.nth(i)
        if el.is_visible():
            el.click()
            return
    loc.first.click()


def ensure_logged_in(st_context, st_page):
    st_page.goto(ST_HOME_URL)
    st_page.wait_for_timeout(2500)

    needs_login = "login" in st_page.url.lower() or (
        st_page.locator("#username").count() > 0 and st_page.locator("#username").first.is_visible()
    )
    if not needs_login:
        return

    username, password = load_st_credentials()
    auto_ok = False

    if username and password:
        print("SchoolTracs session expired. Auto-signing in with saved encrypted credentials...")
        try:
            st_page.locator("#username").wait_for(state="visible", timeout=15000)
            st_page.locator("#username").fill(username)
            st_page.locator("#password").fill(password)
            st_page.locator("#login-btn").click()
            st_page.wait_for_url(lambda url: "login" not in url.lower(), timeout=30000)
            st_page.wait_for_timeout(2500)
            st_context.storage_state(path=ST_AUTH_PATH)
            print("Auto-login succeeded and refreshed st_auth.json.")
            auto_ok = True
        except Exception as e:
            print(f"Auto-login did not complete ({e}). Falling back to manual sign-in...")

    if not auto_ok:
        print("\n[ACTION REQUIRED] Please sign in inside the Chrome window (waiting up to 5 minutes)...")
        st_page.wait_for_url(lambda url: "login" not in url.lower(), timeout=300000)
        st_page.wait_for_timeout(2500)
        st_context.storage_state(path=ST_AUTH_PATH)
        print("Refreshed and saved st_auth.json.\n")

    if "o=ntkhk" not in st_page.url.lower() or "b=3" not in st_page.url.lower():
        st_page.goto(ST_HOME_URL)
        st_page.wait_for_timeout(2000)


def download_monthly_reports(st_page, report_name, start_field, end_field, file_prefix, months, download_dir):
    click_visible_text(st_page, report_name)
    st_page.wait_for_timeout(1200)

    start_loc = st_page.locator(f"input[name='{start_field}']:visible").first
    end_loc = st_page.locator(f"input[name='{end_field}']:visible").first
    start_loc.wait_for(state="visible", timeout=15000)

    center_loc = st_page.locator("input[name='centerId']:visible")
    if center_loc.count() > 0:
        center_val = center_loc.first.input_value().strip()
        if center_val and center_val != "KLN Campus":
            print(f"  Warning: Center is '{center_val}' (expected 'KLN Campus').")

    saved_items = []
    for ym_str, m_start, m_end in months:
        start_loc.click()
        start_loc.fill(m_start)
        start_loc.press("Tab")

        end_loc.click()
        end_loc.fill(m_end)
        end_loc.press("Tab")
        st_page.wait_for_timeout(500)

        print(f"  Exporting {report_name} ({m_start} to {m_end})...")
        with st_page.expect_download(timeout=300000) as download_info:
            click_visible_text(st_page, "Excel")
        download = download_info.value
        ext = os.path.splitext(download.suggested_filename)[1] or ".xls"
        save_path = os.path.join(download_dir, f"{file_prefix}_{ym_str}{ext}")
        download.save_as(save_path)
        print(f"  Saved: {save_path}")
        saved_items.append((ym_str, save_path))
        st_page.wait_for_timeout(800)

    return saved_items


def main(mode="both"):
    run_arrival = mode in ("both", "arrival")
    run_sales = mode in ("both", "sales")
    webapp_url, token = load_webapp_config()

    months = get_rolling_months(3)
    arrival_start = months[0][1]
    arrival_end = months[-1][2]
    download_dir, today_str = get_dated_download_dir()

    arrival_base_filename = f"NTK_Arrival_Report_{arrival_start}_to_{arrival_end}.xlsx"
    arrival_local_path = os.path.join(download_dir, arrival_base_filename)
    arrival_upload_filename = f"{today_str}_{arrival_base_filename}"

    print(f"=== SYNC MODE: {mode.upper()} ===\n")

    with sync_playwright() as p:
        st_browser = p.chromium.launch(headless=False, channel=BROWSER_CHANNEL)

        context_kwargs = {"accept_downloads": True}
        if os.path.exists(ST_AUTH_PATH):
            context_kwargs["storage_state"] = ST_AUTH_PATH
        st_context = st_browser.new_context(**context_kwargs)
        st_page = st_context.new_page()

        ensure_logged_in(st_context, st_page)

        ok_btn = st_page.get_by_text("OK", exact=True)
        if ok_btn.count() > 0 and ok_btn.first.is_visible():
            ok_btn.first.click()
            st_page.wait_for_timeout(500)

        click_visible_text(st_page, "Report")
        st_page.wait_for_timeout(1200)

        if run_arrival:
            print(f"[Arrival] Downloading NTK - Arrival Report ({arrival_start} to {arrival_end})...")
            click_visible_text(st_page, "NTK - Arrival Report")
            st_page.wait_for_timeout(1200)

            visible_inputs = st_page.locator("input:visible")
            start_box = visible_inputs.nth(2)
            end_box = visible_inputs.nth(3)

            start_box.click()
            start_box.fill(arrival_start)
            start_box.press("Tab")

            end_box.click()
            end_box.fill(arrival_end)
            end_box.press("Tab")
            st_page.wait_for_timeout(500)

            print("  Waiting for SchoolTracs Excel export...")
            with st_page.expect_download(timeout=300000) as download_info:
                click_visible_text(st_page, "Excel")
            download = download_info.value
            download.save_as(arrival_local_path)
            print(f"  Saved: {arrival_local_path}")
            st_page.wait_for_timeout(800)

        ts_items, sales_items = [], []
        if run_sales:
            print(f"\n[Teaching Score] Downloading ({', '.join(m[0] for m in months)})...")
            ts_items = download_monthly_reports(
                st_page,
                report_name="NTK - Teaching Score",
                start_field="startDate",
                end_field="endDate",
                file_prefix="NTK_Teaching_Score",
                months=months,
                download_dir=download_dir,
            )

            print(f"\n[Sales Report] Downloading ({', '.join(m[0] for m in months)})...")
            sales_items = download_monthly_reports(
                st_page,
                report_name="NTK - Sales Report (General)",
                start_field="start",
                end_field="end",
                file_prefix="NTK_Sales_Report",
                months=months,
                download_dir=download_dir,
            )

        st_browser.close()

    if run_arrival:
        print(f"\n[Upload 1] Uploading {arrival_upload_filename} to KLN Student Base...")
        arrival_res = upload_arrival_via_webapp(webapp_url, token, arrival_local_path, arrival_upload_filename)
        print("ARRIVAL SUCCESS:", arrival_res.get("message", "Import completed."))

    if run_sales:
        print(f"\n[Upload] Uploading {len(ts_items)} Teaching Score + {len(sales_items)} Sales files to Sales Data Base...")
        sdb_res = upload_sales_db_via_webapp(webapp_url, token, ts_items, sales_items)
        print("SALES DATA BASE SUCCESS:", sdb_res.get("message", "Import completed."))
    print(f"\nLocal archive folder: {download_dir}")


if __name__ == "__main__":
    if "--save-creds-from-env" in sys.argv:
        u = (os.environ.get("TEMP_ST_USER") or "").strip()
        p = os.environ.get("TEMP_ST_PASS") or ""
        save_st_credentials(u, p)
        print(f"Saved and verified Windows-encrypted credentials in {ST_CREDS_PATH} for user: {u}")
    elif "--save-creds" in sys.argv:
        u = input("SchoolTracs username: ").strip()
        p = getpass.getpass("SchoolTracs password (hidden): ")
        save_st_credentials(u, p)
        print(f"Saved and verified Windows-encrypted credentials in {ST_CREDS_PATH} for user: {u}")
    elif "--backfill-sales" in sys.argv:
        idx = sys.argv.index("--backfill-sales")
        if idx + 1 >= len(sys.argv):
            raise RuntimeError("Provide the path to the Excel file after --backfill-sales.")
        upload_sales_backfill(sys.argv[idx + 1])
    else:
        if "--mode" in sys.argv:
            idx = sys.argv.index("--mode")
            mode_val = (sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "both").strip().lower()
            if mode_val not in ("both", "arrival", "sales"):
                raise RuntimeError("Invalid --mode. Use: both, arrival, or sales.")
            main(mode=mode_val)
        else:
            main(mode="sales" if "--skip-arrival" in sys.argv else "both")
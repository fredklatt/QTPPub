
import os
import time
from dataclasses import dataclass
from typing import List, Optional

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from wakepy import keep

MIN_PRESENTING_SECONDS = 60 * 60  # keep screen awake up to 1h (optional)


@dataclass
class Credential:
    username: str
    password: str


class AuthError(Exception):
    """Raised when authentication fails due to invalid credentials or ID format."""
    pass


def build_story_url(base_story_url: str, profitcenter: Optional[str] = None, month: Optional[str] = None) -> str:
    url = base_story_url
    if profitcenter:
        url += f"&p_profitcenter={profitcenter}"
    if month:
        url += f"&p_fiscalyearperiod={month}"
    return url


def is_adfs_login_page(driver) -> bool:
    try:
        if "/adfs/" in (driver.current_url or ""):
            return True
        driver.find_element(By.CSS_SELECTOR, "#loginForm, #userNameInput, #passwordInput, #submitButton")
        return True
    except Exception:
        return False


def wait_until_not_adfs(driver, timeout: int = 120) -> None:
    WebDriverWait(driver, timeout).until(lambda d: not is_adfs_login_page(d))


def do_login_adfs(driver, cred: Credential, timeout: int = 30) -> None:
    wait = WebDriverWait(driver, timeout)
    username_field = wait.until(EC.visibility_of_element_located(
        (By.CSS_SELECTOR, "#userNameInput, input[name='UserName'], input[type='email']")))
    password_field = wait.until(EC.visibility_of_element_located(
        (By.CSS_SELECTOR, "#passwordInput, input[name='Password'], input[type='password']")))

    username_field.clear()
    username_field.send_keys(cred.username)
    password_field.clear()
    password_field.send_keys(cred.password)

    try:
        submit_span = wait.until(EC.element_to_be_clickable((By.ID, "submitButton")))
        driver.execute_script("arguments[0].click();", submit_span)
        return
    except Exception:
        pass

    try:
        password_field.send_keys(Keys.ENTER)
        return
    except Exception:
        pass

    btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")))
    driver.execute_script("arguments[0].click();", btn)


def maybe_handle_kmsi_or_prompts(driver, timeout: int = 8) -> None:
    wait = WebDriverWait(driver, timeout)
    candidates = [
        (By.ID, "submitButton"),
        (By.CSS_SELECTOR, "input[type='submit'], button[type='submit']"),
        (By.XPATH, "//button[contains(., 'Yes') or contains(., 'Continue') or contains(., 'Next')]"),
        (By.XPATH, "//input[@type='submit' and (@value='Yes' or @value='Continue' or @value='Next')]"),
    ]
    for by, sel in candidates:
        try:
            el = wait.until(EC.element_to_be_clickable((by, sel)))
            driver.execute_script("arguments[0].click();", el)
            time.sleep(1)
            return
        except Exception:
            continue


def wait_for_sac_to_render(driver, timeout: int = 120) -> None:
    wait = WebDriverWait(driver, timeout)
    wait.until(EC.any_of(
        EC.presence_of_element_located((By.CSS_SELECTOR, "body.sapUiBody")),
        EC.presence_of_element_located((By.CSS_SELECTOR, "iframe")),
        EC.presence_of_element_located((By.CSS_SELECTOR, "[data-sap-widget-id]")),
    ))


def make_driver(download_dir: str, headless: bool = False) -> webdriver.Chrome:
    options = Options()
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    if headless:
        options.add_argument("--headless=new")
    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "download.keep_dangerous_downloads": True,
        "safebrowsing.enabled": True,
    }
    options.add_experimental_option("prefs", prefs)
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(0)
    return driver


def read_adfs_error_text(driver) -> str:
    """Return text from <span id="errorText"> if present; else ''."""
    try:
        el = driver.find_element(By.ID, "errorText")
        return (el.text or "").strip()
    except Exception:
        return ""


def run_pdf_helper(
    base_url: str,
    base_story_url: str,
    groups: List[str],
    month: str,
    credential: Credential,
    headless: bool = False,
) -> None:
    start_ts = time.time()

    with keep.presenting() as m:
        _ = getattr(m, "active", getattr(m, "success", True))

    download_dir = os.path.join(os.getcwd(), "pdf_download")
    os.makedirs(download_dir, exist_ok=True)

    driver = make_driver(download_dir, headless=headless)
    try:
        # Initial handshake (triggers ADFS if required)
        driver.get(base_url)
        time.sleep(1)

        # Login if on ADFS
        if is_adfs_login_page(driver):
            do_login_adfs(driver, credential, timeout=30)
            time.sleep(1)
            maybe_handle_kmsi_or_prompts(driver, timeout=6)

            # Immediate error check
            if is_adfs_login_page(driver):
                err_txt = read_adfs_error_text(driver)
                if err_txt:
                    raise AuthError(err_txt)

            # Redirect away from ADFS
            try:
                wait_until_not_adfs(driver, timeout=120)
            except TimeoutException:
                err_txt = read_adfs_error_text(driver)
                if err_txt:
                    raise AuthError(err_txt)
                ts = int(time.time())
                driver.save_screenshot(os.path.join(download_dir, f"adfs_stuck_{ts}.png"))
                with open(os.path.join(download_dir, f"adfs_stuck_{ts}.html"), "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
                raise RuntimeError(f"Login did not complete. Saved artifacts in {download_dir}")

        wait_for_sac_to_render(driver, timeout=180)

        # Navigate each group
        for group in groups:
            url = build_story_url(base_story_url, profitcenter=group, month=month)
            driver.get(url)

            # Session relogin if ADFS reappears
            if is_adfs_login_page(driver):
                do_login_adfs(driver, credential, timeout=30)
                maybe_handle_kmsi_or_prompts(driver, timeout=6)
                if is_adfs_login_page(driver):
                    err_txt = read_adfs_error_text(driver)
                    if err_txt:
                        raise AuthError(err_txt)
                wait_until_not_adfs(driver, timeout=120)
                wait_for_sac_to_render(driver, timeout=180)

            time.sleep(2)

    except WebDriverException:
        raise
    finally:
        # Keep browser open if you prefer to observe; otherwise uncomment:
        # driver.quit()
        pass

    elapsed = time.time() - start_ts
    remaining = MIN_PRESENTING_SECONDS - elapsed
    if remaining > 0:
        time.sleep(remaining)

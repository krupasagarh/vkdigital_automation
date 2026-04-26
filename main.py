import os
import pytesseract
from PIL import Image, ImageEnhance
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# --- 1. INITIALIZATION ---
load_dotenv()
# Path to Tesseract - adjust if installed in a different directory
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def solve_captcha(element, length=6):
    """Universal OCR solver for both portals."""
    try:
        img_path = "temp_captcha.png"
        element.screenshot(path=img_path)
        img = Image.open(img_path).convert('L')
        img = ImageEnhance.Contrast(img).enhance(3.0) 
        config = r'--psm 6 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        text = pytesseract.image_to_string(img, config=config).strip()
        return "".join(filter(str.isalnum, text))[:length]
    except Exception as e:
        print(f"OCR Error: {e}")
        return ""

# --- 2. HATHWAY PORTAL LOGIC ---

def cleanup_hathway_banners(page):
    """Handles Hathway Banner Stack: Update Skip -> Ad X -> Final Skip."""
    print("🧹 Cleaning Hathway banners...")
    page.wait_for_timeout(4000)
    try:
        # 1. Skip Update Details
        update_skip = page.locator("input[value='Skip'], button:has-text('Skip')").first
        if update_skip.is_visible(timeout=5000):
            update_skip.click()
            print("✅ Clicked: Update Details Skip")
            page.wait_for_timeout(2000)

        # 2. Close Ad (Circular X)
        top_x = page.locator("img[src*='close'], .close-btn, text=×, text=X").first
        if top_x.is_visible(timeout=5000):
            top_x.click()
            print("✅ Clicked: Ad X")
            page.wait_for_timeout(2000)
    except:
        print("ℹ️ Hathway banners skipped.")

def login_hathway(page, max_retries=3):
    for attempt in range(1, max_retries + 1):
        print(f"\n[Hathway] Attempt {attempt} of {max_retries}...")
        try:
            page.goto("https://partners.hathway-connect.com/Login.aspx", wait_until="networkidle")
            
            # Frame detection
            target = page
            for frame in page.frames:
                if frame.locator("#imgCaptcha").count() > 0:
                    target = frame
                    break
            
            target.locator("input[id*='txtUser']").first.fill(os.getenv("HATHWAY_USER"))
            target.locator("input[id*='txtPass']").first.fill(os.getenv("HATHWAY_PASS"))
            
            # Checkbox search
            for frame in page.frames:
                chk = frame.locator("#chkTerms")
                if chk.count() > 0: chk.click(force=True); break
            
            captcha_val = solve_captcha(target.locator("#imgCaptcha"), 6)
            target.locator("#txtcaptcha").fill(captcha_val)
            
            # Login Dispatch
            target.locator("#ibtLogIn").dispatch_event("click")
            page.wait_for_url("**/Dashboard.aspx", timeout=12000)
            
            if "Dashboard" in page.url:
                cleanup_hathway_banners(page)
                return True
        except: continue
    return False

# --- 3. RAILWIRE PORTAL LOGIC ---

def cleanup_railtel_banners(page):
    """Handles Railwire Banner Stack: #closeBtn Scroll -> Notice Modal X."""
    print("🧹 Cleaning Railtel banners...")
    page.wait_for_timeout(4000)
    try:
        # 1. Marketing Banner Close (#closeBtn)
        m_close = page.locator("#closeBtn")
        if m_close.count() > 0:
            m_close.scroll_into_view_if_needed()
            page.wait_for_timeout(1000)
            m_close.click(force=True)
            print("✅ Marketing Banner Closed.")
            page.wait_for_timeout(2000)

        # 2. Notice Modal (×)
        n_x = page.locator("button.close[data-dismiss='modal']").first
        if n_x.is_visible(timeout=5000):
            n_x.click()
            print("✅ Notice Modal Closed.")
            page.wait_for_timeout(2000)
    except:
        print("ℹ️ Railtel banners skipped.")

def login_railwire(page, max_retries=3):
    for attempt in range(1, max_retries + 1):
        print(f"\n[Railwire] Attempt {attempt} of {max_retries}...")
        try:
            page.goto("https://ka.railwire.co.in/rlogin", wait_until="networkidle")
            page.locator("#username").fill(os.getenv("RAILWIRE_USER"))
            page.locator("#password").fill(os.getenv("RAILWIRE_PASS"))
            
            captcha_val = solve_captcha(page.locator("#captcha_code"), 6)
            page.locator("#code").fill(captcha_val)
            page.locator("#btn_rlogin").click()

            page.wait_for_selector(".kt-header__topbar", timeout=12000)
            if "rlogin" not in page.url:
                cleanup_railtel_banners(page)
                return True
        except: continue
    return False

# --- 4. MASTER RUNNER ---

def run_vk_digital_hub():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=800)
        # 1280x800 viewport helps ensure 'scroll-into-view' logic works perfectly
        context = browser.new_context(viewport={'width': 1280, 'height': 800})
        
        # Test Hathway
        h_page = context.new_page()
        if login_hathway(h_page):
            print("🎉 HATHWAY: Dashboard Clear")
            h_page.wait_for_timeout(5000)
        h_page.close()
        
        # Test Railwire
        r_page = context.new_page()
        if login_railwire(r_page):
            print("🎉 RAILWIRE: Dashboard Clear")
            r_page.wait_for_timeout(10000) # Give you time to see your expiries
            
        print("\n--- VK Digital Agent Finished All Tasks ---")
        browser.close()

if __name__ == "__main__":
    run_vk_digital_hub()
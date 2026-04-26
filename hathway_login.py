import os
import re
import pytesseract
from PIL import Image, ImageEnhance
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# --- INITIALIZATION ---
load_dotenv()
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def solve_captcha(element, length=6):
    try:
        img_path = "temp_captcha.png"
        element.screenshot(path=img_path)
        img = Image.open(img_path).convert('L')
        img = ImageEnhance.Contrast(img).enhance(3.0) 
        config = r'--psm 6 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        text = pytesseract.image_to_string(img, config=config).strip()
        return "".join(filter(str.isalnum, text))[:length]
    except: return ""

# --- NAVIGATION LOGIC ---

def navigate_to_pack_management(page):
    """Surgically clicks the Pack Management cell on the Dashboard table."""
    print("🖱️ Navigating to Pack Management...")
    try:
        # Selector for the 2nd cell in the top row of the dashboard table
        selector = "#td1 > div > center > table > tbody > tr:nth-child(1) > td:nth-child(2)"
        
        # Wait for the table to render post-redirect
        page.wait_for_selector(selector, timeout=10000)
        page.locator(selector).click()
        
        page.wait_for_timeout(2000)
        print("✅ Arrived at Pack Management.")
        return True
    except Exception as e:
        print(f"⚠️ Navigation Error: {e}")
        return False

# --- MASTER LOGIN FUNCTION ---

def login_hathway(page):
    """
    Login with Instant Bypass: 
    Detects login success and jumps directly to Home.aspx, skipping all banners.
    """
    for attempt in range(1, 4):
        print(f"\n[Hathway] Attempt {attempt} of 3...")
        try:
            page.goto("https://partners.hathway-connect.com/Login.aspx", wait_until="networkidle")
            
            # 1. Identify CAPTCHA Frame
            target = page
            for f in page.frames:
                if f.locator("#imgCaptcha").count() > 0: target = f; break
            
            # 2. Fill Credentials
            target.locator("input[id*='txtUser']").first.fill(os.getenv("HATHWAY_USER"))
            target.locator("input[id*='txtPass']").first.fill(os.getenv("HATHWAY_PASS"))
            
            # 3. Handle Terms Checkbox
            for f in page.frames:
                if f.locator("#chkTerms").count() > 0: 
                    f.locator("#chkTerms").click(force=True)
                    break
            
            # 4. Solve Captcha and Login
            captcha_text = solve_captcha(target.locator("#imgCaptcha"), 6)
            print(f"🤖 OCR Detected: {captcha_text}")
            target.locator("#txtcaptcha").fill(captcha_text)
            target.locator("#ibtLogIn").click()
            
            # 5. THE BYPASS: Monitor for URL change and force Home.aspx
            print("⏳ Monitoring for Authentication...")
            for _ in range(12): # 24 second total window
                current_url = page.url
                
                # If we are no longer on the Login page, we have authenticated
                if "Login.aspx" not in current_url and "hathway" in current_url:
                    print(f"🎉 Login Successful. Bypassing banners...")
                    
                    # Regex to capture the base (e.g., https://.../hathway5)
                    base_match = re.search(r'(https://.*?/hathway\d+)', current_url)
                    if base_match:
                        base_url = base_match.group(1)
                        home_url = f"{base_url}/Transaction/Home.aspx"
                        
                        print(f"🚀 Forcing jump to Dashboard: {home_url}")
                        page.goto(home_url, wait_until="networkidle")
                        
                        # Proceed directly to Pack Management
                        if navigate_to_pack_management(page):
                            return True
                    
                page.wait_for_timeout(2000)
                
            print("⚠️ Timeout waiting for redirect. OCR may have failed.")
        except Exception as e:
            print(f"⚠️ Attempt Error: {e}")
            continue
    return False

# --- RUNNER ---

if __name__ == "__main__":
    with sync_playwright() as p:
        # slow_mo=800 helps visualize the jump; reduce for production speed
        browser = p.chromium.launch(headless=False, slow_mo=500)
        context = browser.new_context(viewport={'width': 1280, 'height': 800})
        
        h_page = context.new_page()
        if login_hathway(h_page): 
            print("\n✅ VK Digital Automation: In Pack Management.")
            # Keep browser open for verification
            h_page.wait_for_timeout(10000)
        else:
            print("\n❌ Automation failed to reach target.")
            
        browser.close()
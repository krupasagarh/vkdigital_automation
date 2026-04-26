import os
import re
import pytesseract
from PIL import Image, ImageEnhance
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# --- 1. INITIALIZATION ---
load_dotenv()
# Ensure Tesseract path is correct for your Windows setup
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def solve_captcha(element, length=6):
    """Captures, enhances, and solves the Railtel CAPTCHA."""
    try:
        img_path = "railtel_captcha.png"
        element.screenshot(path=img_path)
        img = Image.open(img_path).convert('L')
        img = ImageEnhance.Contrast(img).enhance(2.5) 
        config = r'--psm 6 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        text = pytesseract.image_to_string(img, config=config).strip()
        return "".join(filter(str.isalnum, text))[:length]
    except Exception as e:
        print(f"OCR Error: {e}")
        return ""

# --- 2. CLEANUP & NAVIGATION SKILLS ---

def cleanup_railtel_banners(page):
    """Surgically dismisses marketing and notice banners."""
    print("🧹 Starting Banner Cleanup...")
    page.wait_for_timeout(5000)
    try:
        # 1. Marketing Banner
        marketing_sel = "#closeBtn"
        if page.locator(marketing_sel).count() > 0:
            page.evaluate(f"document.querySelector('{marketing_sel}').scrollIntoView({{block: 'center'}})")
            page.wait_for_timeout(1000)
            page.evaluate(f"document.querySelector('{marketing_sel}').click()")
            print("✅ Marketing Banner Closed.")
            page.wait_for_timeout(2000)

        # 2. Notice Modal
        notice_x_sel = "#modal-anp > div.modal-dialog > div > div.modal-header > button"
        if page.locator(notice_x_sel).count() > 0:
            page.evaluate(f"document.querySelector('{notice_x_sel}').click()")
            print("✅ Notice Modal Closed.")
            page.wait_for_timeout(2000)
    except Exception as e:
        print(f"ℹ️ Cleanup Note: {e}")

def navigate_to_subscriber_list(page):
    """Navigates to the subscriber list via the 4th navbar item."""
    print("🖱️ Navigating to Subscriber List (Navbar Item 4)...")
    try:
        nav_selector = "#navbar-container > div.navbar-buttons.navbar-header.pull-right > ul > li:nth-child(4) > a"
        page.wait_for_selector(nav_selector, timeout=10000)
        page.locator(nav_selector).click()
        page.wait_for_timeout(3000) 
        return True
    except Exception as e:
        print(f"⚠️ Navigation Error: {e}")
        return False

# --- 3. AUDITOR SKILL (LEARNED WORKFLOW) ---
def audit_subscriber_status(page, subscriber_id):
    """
    Hardened Workflow:
    1. Search -> 2. Details -> 3. Smart Session Link -> 4. Extraction
    """
    print(f"\n🔎 --- Starting Audit for: {subscriber_id} ---")
    try:
        # 1. Search via the Dynamic Table filter
        search_input = "#dynamic-table_filter > label > input"
        page.wait_for_selector(search_input, timeout=10000)
        page.fill(search_input, subscriber_id)
        page.wait_for_timeout(2000) 

        # 2. Click Customer details (2nd column)
        customer_link = "#dynamic-table > tbody > tr > td:nth-child(2)"
        if page.locator(customer_link).count() > 0:
            page.locator(customer_link).first.click()
            page.wait_for_timeout(2000)
        else:
            print(f"❌ Subscriber {subscriber_id} not found.")
            return None

        # 3. Smart Jump to Session Details (Targeting the 1st Click Here)
        print("🔍 Locating Session Details link...")
        try:
            row_locator = page.locator("tr:has-text('View Data usage')")
            session_link = row_locator.locator("u:has-text('Click Here')").first
            session_link.wait_for(state="visible", timeout=10000)
            session_link.click(force=True)
            print("✅ Clicked the 1st 'Click Here' link.")
        except Exception:
            print(f"⚠️ Direct click failed, trying row-based JS fallback...")
            page.evaluate("""() => {
                const rows = [...document.querySelectorAll('tr')];
                const targetRow = rows.find(r => r.innerText.includes('View Data usage'));
                if (targetRow) {
                    const link = targetRow.querySelector('u');
                    if (link) link.click();
                }
            }""")
        
        try:
            page.wait_for_selector("#aaa_sessions", timeout=10000)
            print("✅ Entered Session Details Page.")
        except:
            print(f"❌ Failed to reach session table for {subscriber_id}.")
            return None

        # 4. Extract Data from Row 2
        status_sel = "#aaa_sessions > table > tbody > tr:nth-child(1) > td:nth-child(2) > a"
        time_sel   = "#aaa_sessions > table > tbody > tr:nth-child(1) > td:nth-child(3)"
        mac_sel    = "#aaa_sessions > table > tbody > tr:nth-child(1) > td:nth-child(7)"

        status_loc = page.locator(status_sel).first
        time_loc   = page.locator(time_sel).first
        mac_loc    = page.locator(mac_sel).first

        status_raw = status_loc.inner_text() if status_loc.count() > 0 else "OFFLINE"
        session_dur = time_loc.inner_text() if time_loc.count() > 0 else "N/A"
        mac_address = mac_loc.inner_text() if mac_loc.count() > 0 else "N/A"

        final_status = "🟢 ACTIVE" if "Disconnect/End-Session" in status_raw else "🔴 INACTIVE"

        print(f"📊 REPORT FOR {subscriber_id}:")
        print(f"   - Status: {final_status}")
        print(f"   - Online For: {session_dur}")
        print(f"   - Device MAC: {mac_address}")

        # 🟢 THE FIX: RETURN THE DATA SO THE SUMMARY CAN PICK IT UP
        return {
            "id": subscriber_id,
            "status": final_status,
            "mac": mac_address,
            "time": session_dur
        }

    except Exception as e:
        print(f"⚠️ Audit Critical Error: {e}")
        page.goto("https://ka.railwire.co.in/subscriber/list")
        return {"id": subscriber_id, "status": "⚠️ ERROR", "mac": "N/A", "time": "N/A"}


def login_railwire(page, max_retries=3):
    """Core login sequence with recognition."""
    for attempt in range(1, max_retries + 1):
        print(f"\n[Railwire] Login Attempt {attempt}...")
        try:
            page.goto("https://ka.railwire.co.in/rlogin", wait_until="networkidle")
            page.locator("#username").fill(os.getenv("RAILWIRE_USER"))
            page.locator("#password").fill(os.getenv("RAILWIRE_PASS"))
            captcha_val = solve_captcha(page.locator("#captcha_code"), 6)
            page.locator("#code").fill(captcha_val)
            page.locator("#btn_rlogin").click()
            try:
                page.wait_for_selector(".kt-header__topbar", timeout=15000)
                print("🎉 Login Recognized.")
                cleanup_railtel_banners(page)
                if navigate_to_subscriber_list(page):
                    return True
            except:
                if "rlogin" not in page.url:
                    print("🎉 Login Recognized (URL Redirect).")
                    cleanup_railtel_banners(page)
                    if navigate_to_subscriber_list(page):
                        return True
            print("⚠️ Dashboard not reached. Retrying...")
        except Exception as e:
            print(f"⚠️ Attempt Error: {e}")
    return False

# --- 5. MAIN EXECUTION ---
customers_to_check = [
    "ka.hemantgk", "ka.shashank12", "ka.varun12", "ka.salma", "ka.yogeshp",
    "ka.muralidaarac", "ka.meghadivakar", "ka.yashwanthhr", "ka.arihant", "ka.nischalyr12",
    "ka.bratna", "ka.akashts", "ka.girishgs", "ka.amaanulla", "ka.syedkhalander",
    "ka.rajashekarhs", "ka.shashishekar", "ka.sreedharrb", "ka.bharatheesha", "ka.krishnaprasadgn",
    "ka.krupah", "ka.nararajua", "ka.keerthanag", "ka.umasn", "ka.kirankumarb",
    "ka.dadapeer123", "ka.zahidulla", "ka.vishwanathsp", "ka.merchants", "ka.imranpasha",
    "ka.mohan.ks", "ka.swapnas", "ka.mohammed12", "ka.abhishekpateltr", "ka.buddiprasad.bs",
    "ka.sagartv", "ka.prajwalr2", "ka.akrampasha", "ka.ravishmp2", "ka.leelavathim",
    "ka.ravindrareddy5", "ka.shashikirands", "ka.spoorthik", "ka.lokeshaar", "ka.tktanveer",
    "ka.prabhuswamybc", "ka.bescom.om3", "ka.tipturbescom.om1", "ka.kishorms", "ka.chidanandaswamysp",
    "ka.spoorthim123", "ka.manojkumartg", "ka.sampathkumarl", "ka.hsparamesh", "ka.chethanhb",
    "ka.sreedhar2", "ka.ramachandragupta", "ka.bharathev2", "ka.lakshminarayanhr", "ka.reshmabanu123",
    "ka.naresha", "ka.danishpasha", "ka.pradeepkumarts", "ka.govind.kumar", "ka.manjunathatr",
    "ka.maheshs123", "ka.bharath1234", "ka.shanmukhamp", "ka.srilakshmisr", "ka.halepalyaclub",
    "ka.mohammedriyaz", "ka.prasadmp", "ka.narenkv", "ka.madhukumarmg", "ka.kusumaj",
    "ka.umeshbc", "ka.vindhuraj", "ka.nagarathna13", "ka.suhaskashyap", "ka.brajesh",
    "ka.binduty", "ka.hemabn", "ka.bharath.shop", "ka.bharath.shop2", "ka.zakirahmed",
    "ka.archanatm", "ka.sangeethadk", "ka.nikithal", "ka.chethansp", "ka.basalingaiah",
    "ka.neelakantappa", "ka.sathyanarayanak", "ka.chaithanyad", "ka.akshatha123", "ka.supreeth123",
    "ka.meghanahp", "ka.sudarshang12", "ka.suresh75", "ka.anikumar21", "ka.marula",
    "ka.maheshkumarml", "ka.murarin", "ka.kavitha.123", "ka.sharooq", "ka.paramesh.t",
    "ka.abhijith.c", "ka.ramamohan123", "ka.balaganesh", "ka.marjeena2", "ka.rekha12",
    "ka.yukthiprasad", "ka.kumaraswamyat", "ka.sharvankumar", "ka.abhishekh12", "ka.krishnadogra",
    "ka.krishnabr", "ka.sujithcm", "ka.ramamohan.p.j", "ka.harshadbhyratae", "ka.koushal",
    "ka.jayamma", "ka.sachinsp", "ka.jayachandratr", "ka.kalpanabs", "ka.virupakshappa.n",
    "ka.ravikumarv", "ka.sujith123", "ka.arunkumarr", "ka.sujithsb", "ka.shwethay",
    "ka.giridhar12", "ka.roopagc2", "ka.nandinikb3", "ka.poojatg", "ka.munovar",
    "ka.guruprasadtn", "ka.radhikabs", "ka.karanpgm", "ka.varshithatm", "ka.niranjan12",
    "ka.darshansp", "ka.dhruvi", "ka.firozpasha", "ka.pradeepsingh", "ka.shashankts",
    "ka.priyankar", "ka.hemanth.ha", "ka.akashhr", "ka.shamanth", "ka.avinash.k",
    "ka.vijaytc", "ka.supriyatk", "ka.mohankumarr", "ka.lingarajums", "ka.shabbirh",
    "ka.kishorb", "ka.rameshgs", "ka.namrathaoil", "ka.nagaprasad", "ka.rajeshkj",
    "ka.prasanna.smartpoint", "ka.inamulhaque", "ka.kavyael", "ka.gouthaml", "ka.umamahesh",
    "ka.ravica", "ka.satishrm", "ka.chandanahk", "ka.kavya123", "ka.bharathgr",
    "ka.lohith2", "ka.eshwarachandratp", "ka.kalleshr", "ka.sachin.k5", "ka.lokesh.kumar",
    "ka.manjunath308", "ka.suresht12", "ka.supriyaap", "ka.keerthihd", "ka.karantxt",
    "ka.bharath.shop3", "ka.shubhas", "ka.shankarpatel", "ka.namrathars", "ka.pushpaks",
    "ka.swamyt", "ka.waseemakram123", "ka.suneeltn", "ka.vyshak", "ka.harish123",
    "ka.ashwin.b", "ka.shashikiran12", "ka.umamaheshwaracs", "ka.shivakumar12", "ka.kannika",
    "ka.meenasuresh", "ka.apoorvat", "ka.fazalrehaman", "ka.bhanumathi", "ka.nehamk",
    "ka.marula", "ka.dhananjayam", "ka.rakeshchandra", "ka.lathasidram", "ka.vishnugt",
    "ka.yogeshay", "ka.basavalingappa12", "ka.sowmyaj", "ka.akbarpasha", "ka.nijagunam",
    "ka.akashhr2", "ka.asianinfotel1", "ka.varshitha123", "ka.gangaraju2", "ka.lokeshfactory",
    "ka.gowthamgowda", "ka.radhagc", "ka.srinivas.chik", "ka.shadaksharitm", "ka.prasannakumarks",
    "ka.dinesh.a", "ka.divyabc", "ka.sampathr", "ka.lokeshgs", "ka.meghak12",
    "ka.mallikarjun.1", "ka.shafeeq3", "ka.tammaiah2", "ka.shobhars", "ka.akashurs",
    "ka.ashokas", "ka.sridharm", "ka.sumaharibabu", "ka.rumanm", "ka.indumathi",
    "ka.mastermanju", "ka.nimmanapalli", "ka.meghashreehs", "ka.syedsuhail", "ka.naveenvm",
    "ka.hamsa", "ka.gautaminaveen", "ka.maria", "ka.dayasagarp", "ka.nishumohitha",
    "ka.sumanthtn", "ka.siddalingeshwarabakery", "ka.dheerajr", "ka.vanajakshik", "ka.sarojatiptur",
    "ka.aslampasha", "ka.ashokbn", "ka.panchaksharaiahas", "ka.ramya.ma", "ka.sureshbabu12",
    "ka.nischithhu", "ka.chethan22", "ka.ranga.ns", "ka.manjushree12", "ka.nagendrababugs",
    "ka.ravihome", "ka.sateeshhome", "ka.keerthanak", "ka.arjun.rk", "ka.ka.nishanthm13",
    "ka.sharanth.gr", "ka.thejeshwarams", "ka.tatatl", "ka.jeevithahm", "ka.girishhs",
    "ka.madnan", "ka.keerthanalg2", "ka.manishka", "ka.hemanthaha", "ka.ramachandrahc",
    "ka.shashikirants", "ka.avinashn", "ka.lavanyats", "ka.rajeshts", "ka.panchaksharitm",
    "ka.mukundbhargav", "ka.chidanandamk", "ka.prakashkr", "ka.punithss", "ka.abhijithcm",
    "ka.tasmiyasultana", "ka.krupasagar.h", "ka.mallikachar", "ka.goutham12", "ka.sateesh.g",
    "ka.aishwarya12", "ka.jayanthams", "ka.jayanthfarm", "ka.farooqpasha", "ka.amarkarthik",
    "ka.knswaroop", "ka.girirajck12", "ka.dileeptgk", "ka.prathibhacg", "ka.amruthm",
    "ka.yatishkb", "ka.marula", "ka.syedalfa", "ka.apoorvavk", "ka.shahbazkm",
    "ka.kmanjunath123", "ka.muthootfinance12", "ka.arun.kt", "ka.giriraj2", "ka.kushalgk",
    "ka.ashwinbk", "ka.suniltr2", "ka.amarnathrk", "ka.amitdev", "ka.nagarajhs",
    "ka.parashivamurthym", "ka.chidanandn", "ka.tejraj", "ka.vindhyas2", "ka.manjukarthik",
    "ka.hemanthkumartm", "ka.syedafiz", "ka.ashwini12", "ka.vaishnavin", "ka.nagarajus",
    "ka.jayaprakasha12", "ka.lokesh.halepalya", "ka.pavandk", "ka.sumanl", "ka.madhutr",
    "ka.gowthamgowda12", "ka.asifhussain", "ka.jagadeeshjs", "ka.raghuku", "ka.lokeshhl",
    "ka.sahanasd", "ka.bharathstores2", "ka.natharam", "ka.rajiver2", "ka.prakashk123"
]

def run_agent():
    master_results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=500)
        context = browser.new_context(viewport={'width': 1280, 'height': 800})
        page = context.new_page()
        
        if login_railwire(page):
            print(f"\n🚀 Starting Stabilized Bulk Audit...")
            for index, cid in enumerate(customers_to_check, 1):
                if navigate_to_subscriber_list(page):
                    result = audit_subscriber_status(page, cid)
                    if result:
                        master_results.append(result)
                page.wait_for_timeout(1000)

            # --- THE FINAL SUMMARY (TABULAR FORMAT) ---
            print("\n" + "="*85)
            print("📜 FINAL AUDIT SUMMARY (Copy Ready)")
            print("="*85)
            print(f"{'Sl.No':<6} | {'ID':<12} | {'Status':<12} | {'MAC':<18} | {'Session Time'}")
            print("-" * 85)

            for index, r in enumerate(master_results, 1):
                sl_no = str(index).ljust(5)
                cid   = str(r['id']).ljust(11)
                stat  = str(r['status']).ljust(11)
                mac   = str(r['mac']).ljust(17)
                time  = str(r['time'])
                print(f"{sl_no} | {cid} | {stat} | {mac} | {time}")

            print("="*85)
            
        browser.close()

if __name__ == "__main__":
    run_agent()
import pytesseract
from PIL import Image
import os

# 1. Point to your local tesseract.exe 
# (This is a safety step in case the Path variable didn't update yet)
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def test():
    try:
        # Check the version
        version = pytesseract.get_tesseract_version()
        print(f"✅ Tesseract is ready! Version: {version}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test()
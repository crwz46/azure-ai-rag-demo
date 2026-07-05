import os
from playwright.sync_api import sync_playwright

d = r'C:\Users\azizwrdn\AppData\Local\Temp\opencode\azure-ai-rag-demo\screenshots'
os.makedirs(d, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    page = b.new_page(viewport={"width":1440, "height":900})
    page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
    page.wait_for_timeout(3000)
    page.screenshot(path=d + "/dashboard-empty.jpg", full_page=True)
    print("Empty captured")

    # Upload doc
    upload_js = """
    const input = document.querySelector('input[type="file"]');
    const dt = new DataTransfer();
    const file = new File(['Test content for the RAG system.'], 'test_doc.txt', {type: 'text/plain'});
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event('change', {bubbles: true}));
    """
    page.evaluate(upload_js)
    page.wait_for_timeout(8000)
    page.screenshot(path=d + "/dashboard-with-doc.jpg", full_page=True)
    print("With doc captured")

    # Ask a question
    page.fill("#chatInput", "What is this document about?")
    page.keyboard.press("Enter")
    page.wait_for_timeout(20000)
    page.screenshot(path=d + "/dashboard-chat.jpg", full_page=True)
    print("Chat captured")

    b.close()
print("Done")

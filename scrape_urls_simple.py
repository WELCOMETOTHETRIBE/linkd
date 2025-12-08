#!/usr/bin/env python3
"""
Simple script to scrape LinkedIn URLs using the web API endpoint
This uses the existing server session
"""
import requests
import time
import sys

BASE_URL = "http://localhost:8000"
URLS = [
    "https://www.linkedin.com/in/asjqss",
    "https://www.linkedin.com/in/chunyansong",
    "https://www.linkedin.com/in/peterlidev",
    "https://www.linkedin.com/in/lhochstein"
]

def scrape_urls():
    """Scrape URLs using the web API"""
    print(f"Scraping {len(URLS)} LinkedIn profiles...")
    print("=" * 60)
    
    results = []
    for idx, url in enumerate(URLS, 1):
        try:
            print(f"\n[{idx}/{len(URLS)}] Scraping: {url}")
            
            # Use the scrape-url endpoint
            response = requests.get(
                f"{BASE_URL}/scrape-url",
                params={"url": url, "return_pdf": "false"},
                timeout=120
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("error"):
                    print(f"❌ Error: {data['error']}")
                    results.append({"url": url, "status": "error", "error": data["error"]})
                else:
                    print(f"✅ Success!")
                    print(f"   Candidate: {data.get('candidate_name', 'Unknown')}")
                    print(f"   PDF: {data.get('pdf_path', 'N/A')}")
                    print(f"   JSON: {data.get('json_path', 'N/A')}")
                    results.append({
                        "url": url,
                        "status": "success",
                        "pdf_path": data.get("pdf_path"),
                        "json_path": data.get("json_path"),
                        "candidate_name": data.get("candidate_name")
                    })
            else:
                error_msg = f"HTTP {response.status_code}: {response.text[:200]}"
                print(f"❌ Error: {error_msg}")
                results.append({"url": url, "status": "error", "error": error_msg})
            
            # Wait between requests
            if idx < len(URLS):
                print(f"Waiting 20 seconds before next URL...")
                time.sleep(20)
                
        except Exception as e:
            print(f"❌ Exception: {e}")
            results.append({"url": url, "status": "error", "error": str(e)})
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary:")
    print("=" * 60)
    success = sum(1 for r in results if r["status"] == "success")
    print(f"Success: {success}/{len(URLS)}")
    
    for result in results:
        if result["status"] == "success":
            print(f"✅ {result['url']} - {result.get('candidate_name', 'Unknown')}")
        else:
            print(f"❌ {result['url']} - {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/", timeout=5)
        if response.status_code != 200:
            print(f"⚠️  Server returned status {response.status_code}")
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to server at {BASE_URL}")
        print("Please make sure the server is running: python -m uvicorn app.main:app")
        sys.exit(1)
    
    scrape_urls()


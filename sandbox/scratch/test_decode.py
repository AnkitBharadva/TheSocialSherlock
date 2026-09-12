import httpx, re
from bs4 import BeautifulSoup

url = "https://news.google.com/rss/articles/CBMiVEFVX3lxTFAtcXhKRzFpVml2cXpHZDl5U2ZSd0tHRTZRN0FFV09zNkJYdmx4YzZPUkN0bWwzaEJZOFdfVFRnSF9yZlBCWHVGcjZFeHJsOWZmeGJkag?oc=5"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
r = httpx.get(url, headers=headers, follow_redirects=True, timeout=8.0)
soup = BeautifulSoup(r.text, "html.parser")
c_wiz = soup.find("c-wiz")
for a in soup.find_all("a", href=True):
    if "google" not in a["href"]:
        print("Found non-google a href:", a["href"])
for tag in soup.find_all(attrs={"data-n-au": True}):
    print("Found data-n-au:", tag["data-n-au"])

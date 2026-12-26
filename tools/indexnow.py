"""Tell Bing (and other IndexNow search engines) which pages changed.

Run by .github/workflows/indexnow.yml after each push to main.
  python3 tools/indexnow.py          pages changed in the last commit
  python3 tools/indexnow.py --all    every page in sitemap.xml
"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://letherhoop.com"
KEY = "373cf8dc8605842bc703e857311887cb"


def page_url(path):
    if not path.endswith(".html") or path.startswith((".github/", "tools/", "supabase/", "assets/")):
        return None
    if path == "index.html":
        return SITE + "/"
    return SITE + "/" + path[:-5]


def changed():
    out = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout
    files = out.split()
    urls = {u for u in map(page_url, files) if u}
    if any(f in ("llms.txt", "llms-full.txt", "sitemap.xml") for f in files):
        urls |= {SITE + "/llms.txt", SITE + "/llms-full.txt"}
    return sorted(urls)


def everything():
    return re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text()) + [SITE + "/llms.txt", SITE + "/llms-full.txt"]


def main():
    urls = everything() if "--all" in sys.argv else changed()
    if not urls:
        print("No page changes to report.")
        return
    for i in range(0, len(urls), 10000):
        body = json.dumps({"host": "letherhoop.com", "key": KEY, "keyLocation": f"{SITE}/{KEY}.txt",
                           "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"IndexNow: sent {len(urls[i:i + 10000])} URLs, response {r.status}")


if __name__ == "__main__":
    main()

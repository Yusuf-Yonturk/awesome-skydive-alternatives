#!/usr/bin/env python3
"""Refresh data.json from the GitHub search API (topics + search).

Unauthenticated GitHub API allows ~10 search requests/minute; this script
makes up to ~24. Set GITHUB_TOKEN in the environment to raise the limit.
The curated comparison table in README.md is edited by hand; this script
only refreshes the raw index data.
"""
import json, os, re, sys, urllib.request, urllib.parse

QUERIES = ["topic:skydive-alternative", "topic:openai-skydive",
           "topic:skydive", "topic:open-skydive",
           "topic:openai-skydive-alternative",
           '"alternative to OpenAI Skydive" in:name,description',
           '"Skydive alternative" in:name,description',
           '"OpenAI Skydive" in:name,description']

def search(query, page):
    url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
        {"q": query, "per_page": 30, "page": page})
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                "User-Agent": "awesome-skydive-alternatives"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["items"]

def main():
    repos = {}
    for query in QUERIES:
        for page in (1, 2, 3):
            items = search(query, page)
            for item in items:
                repos[item["full_name"]] = item
            if len(items) < 30:
                break
    items = sorted(repos.values(), key=lambda x: -x["stargazers_count"])
    out = os.path.join(os.path.dirname(__file__), "..", "data.json")
    json.dump(items, open(out, "w"), indent=1)
    print(f"{len(items)} repositories written to data.json")

def check_images():
    """Fail if any <img> or <source srcset> in README.md does not return an image.

    Run after every update: upstream repos rename or delete banners,
    and a 404 image is invisible in the Markdown source.
    """
    readme = os.path.join(os.path.dirname(__file__), "..", "README.md")
    text = open(readme).read()
    urls = sorted(set(re.findall(r'<img src="([^"]+)"', text))
                  | set(re.findall(r'<source[^>]+srcset="([^"]+)"', text)))
    broken = []
    for url in urls:
        req = urllib.request.Request(url, method="HEAD",
                                     headers={"User-Agent": "awesome-skydive-alternatives"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                ctype = resp.headers.get_content_type()
                if resp.status != 200 or not ctype.startswith("image/"):
                    broken.append((url, resp.status, ctype))
        except Exception as exc:
            broken.append((url, str(exc), ""))
    for url, status, ctype in broken:
        print(f"BROKEN {status} {ctype} {url}")
    print(f"{len(urls)} images checked, {len(broken)} broken")
    return 1 if broken else 0

if __name__ == "__main__":
    if "--check-images" in sys.argv:
        sys.exit(check_images())
    main()

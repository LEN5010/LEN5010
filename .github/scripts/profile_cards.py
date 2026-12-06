"""Render two public GitHub profile cards in light and dark variants."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html import escape
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = "LEN5010"
API = "https://api.github.com"
TOKEN = os.environ.get("GH_TOKEN")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "generated")
LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178C6", "JavaScript": "#f1e05a",
    "HTML": "#e34c26", "CSS": "#563d7c", "Vue": "#41b883", "Dart": "#00B4AB",
    "Rust": "#dea584", "Go": "#00ADD8", "Shell": "#89e051", "Java": "#b07219",
}

def get(path, **params):
    url = API + path + ("?" + urlencode(params) if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "LEN5010-profile-cards"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    try:
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        if not TOKEN or error.code not in (403, 404):
            raise
        # All requests here are to public GitHub resources.
        headers.pop("Authorization")
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            return json.load(response)

def repos():
    result = []
    for page in range(1, 20):
        current = get(f"/users/{USER}/repos", per_page=100, page=page, type="owner")
        result.extend(repo for repo in current if not repo["fork"])
        if len(current) < 100:
            return result
    raise RuntimeError("Repository listing was incomplete")

def card(title, dark, width, body):
    bg, border, ink, blue = ("#0d1117", "#30363d", "#c9d1d9", "#58a6ff") if dark else (
        "#ffffff", "#e4e2e2", "#434d58", "#2f80ed")
    safe = escape(title)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="165" viewBox="0 0 {width} 165" role="img" aria-label="{safe}"><title>{safe}</title><rect x=".5" y=".5" width="{width-1}" height="164" rx="5" fill="{bg}" stroke="{border}"/><g font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif" fill="{ink}"><text x="25" y="33" font-size="18" font-weight="600" fill="{blue}">{safe}</text>{body}</g></svg>\n'

def write(name, text):
    (OUT / (name + ".svg")).write_text(text, encoding="utf-8")

def main():
    public = repos()
    profile = get(f"/users/{USER}")
    prs = get("/search/issues", q=f"author:{USER} is:pr is:public", per_page=1)["total_count"]
    issues = get("/search/issues", q=f"author:{USER} is:issue is:public", per_page=1)["total_count"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        counts = Counter()
        for langs in pool.map(lambda r: get("/repos/" + r["full_name"] + "/languages"), public):
            counts.update(langs)
    total = sum(counts.values())
    if not total:
        raise RuntimeError("No public repository language data")
    top = counts.most_common(6)
    rows = [("Stars earned", sum(repo["stargazers_count"] for repo in public)),
            ("Public pull requests", prs), ("Public issues", issues),
            ("Public non-fork repos", len(public)), ("Followers", profile["followers"])]
    OUT.mkdir(parents=True, exist_ok=True)
    for dark in (False, True):
        suffix = "dark" if dark else "light"
        accent = "#8957e5" if dark else "#6f42c1"
        stat = "".join(f'<circle cx="29" cy="{y-4}" r="3.5" fill="{accent}"/><text x="43" y="{y}">{label}</text><text x="339" y="{y}" text-anchor="end" font-weight="600">{value:,}</text>' for (label,value),y in zip(rows,range(61,146,21)))
        write("stats-"+suffix, card("Lennard's GitHub Stats",dark,365,f'<g font-size="13">{stat}</g>'))
        bar = []
        legend = []
        x = 25.0
        for i,(lang,value) in enumerate(top):
            color = LANG_COLORS.get(lang, ("#89a0c1","#e7a75d","#77aa84")[i % 3])
            width = 300 * value / total
            bar.append(f'<rect x="{x:.2f}" y="52" width="{width:.2f}" height="8" fill="{color}"/>')
            x += width
            lx, ly = 25 + 150*(i%2), 84 + 25*(i//2)
            legend.append(f'<circle cx="{lx+5}" cy="{ly-4}" r="4.5" fill="{color}"/><text x="{lx+15}" y="{ly}">{escape(lang)} {100*value/total:.1f}%</text>')
        track = "#30363d" if dark else "#ededed"
        shape = f'<defs><clipPath id="bar"><rect x="25" y="52" width="300" height="8" rx="4"/></clipPath></defs><g clip-path="url(#bar)"><rect x="25" y="52" width="300" height="8" fill="{track}"/>{"".join(bar)}</g><g font-size="12">{"".join(legend)}</g>'
        write("languages-"+suffix, card("Most Used Languages",dark,350,shape))

if __name__ == "__main__":
    main()

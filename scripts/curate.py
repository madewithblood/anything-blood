#!/usr/bin/env python3
"""Daily candidate discovery + curation for Anything Blood.

Fetches new Blood project candidates, verifies that they contain real Blood
source, updates data/projects.json, and writes a review report. Intended to
run in GitHub Actions with pull-request review (not direct auto-merge).

Usage:
    python3 scripts/curate.py --dry-run --report /tmp/curation-report.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "projects.json"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "madewithblood-daily-curation",
    **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
}
MAX_NEW = int(os.environ.get("CURATION_MAX_NEW", "5"))
MAX_INSPECT = int(os.environ.get("CURATION_MAX_INSPECT", "45"))
MIN_STARS_WATCHLIST = int(os.environ.get("CURATION_MIN_STARS", "5"))
MIN_STARS_APP = int(os.environ.get("CURATION_MIN_STARS_APP", "50"))


def today_ist() -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata"))
    except Exception:
        return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)


def request_text(url: str, params: dict | None = None, timeout: int = 30) -> str:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except Exception:
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"request failed: {url}")


def api_get(path: str, params: dict | None = None, raw: bool = False):
    headers = dict(HEADERS)
    if raw:
        headers["Accept"] = "application/vnd.github.raw"
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                body = res.read().decode("utf-8", "ignore")
                return body if raw else (json.loads(body) if body else {})
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except Exception:
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"API failed: {path}")


def clean_text(text: str, limit: int = 180) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[#*_`>|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def first_readme_paragraph(readme: str) -> str:
    if not readme:
        return ""
    candidates = []
    in_code = False
    for raw in readme.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line:
            continue
        if line.startswith(("![", "[![", "<", "---", "===")):
            continue
        if line.startswith("#") or line.startswith("|"):
            continue
        if len(line) < 24:
            continue
        candidates.append(line)
        if len(candidates) >= 4:
            break
    return clean_text(" ".join(candidates), 220)


def guess_category(text: str, official: bool = False) -> str:
    t = (text or "").lower()
    rules = [
        ("Creative & media", ["film", "video", "audio", "music", "visual", "canvas", "render", "motion", "animation", "photo", "image", "pdf"]),
        ("Web & browsers", ["browser", "web", "html", "scrap", "crawl", "http", "css", "dom", "playwright"]),
        ("AI & agents", ["agent", "llm", "ai ", "model", "inference", "mcp", "tokenizer", "embedding", "prompt"]),
        ("Data & databases", ["database", "sql", "db", "storage", "vector", "analytics", "data"]),
        ("Apps & desktop", ["desktop", "macos", "mac ", "windows", "linux", "mobile", "ios", "android", "editor", "launcher", "office", "recorder", "remote"]),
        ("Libraries & UI", ["library", "framework", "sdk", "ui kit", "component", "template", "engine"]),
        ("Developer tools", ["cli", "compiler", "build", "package", "linter", "formatter", "debug", "test", "git", "terminal"]),
    ]
    for name, words in rules:
        if any(w in t for w in words):
            return name
    return "Developer tools" if not official else "Developer tools"


def section_for_new(stars: int, owner: str, category: str) -> tuple[str, str, str]:
    """Return (section, category, status) for a new candidate."""
    if owner.lower() == "anomalyco":
        return "official", category, "Official · Needs review"
    if stars >= MIN_STARS_APP:
        if category == "Libraries & UI":
            return "libs", category, "From scratch · Community"
        if category == "Developer tools":
            return "tools", category, "From scratch · Community"
        return "apps", category, "From scratch · Community"
    return "watchlist", "New & experimental", "Experimental · Watchlist"


def add_candidate(candidates: dict[str, dict], repo: str, source: str, stars_hint: int = 0, hint: str = "") -> None:
    low = repo.lower()
    rec = candidates.setdefault(low, {"repo": repo, "sources": [], "stars_hint": 0, "hint": ""})
    if source not in rec["sources"]:
        rec["sources"].append(source)
    if stars_hint > rec.get("stars_hint", 0):
        rec["stars_hint"] = stars_hint
    if hint and not rec.get("hint"):
        rec["hint"] = hint


def discover_candidates(existing: set[str], community_repos: list[str]) -> list[dict]:
    candidates: dict[str, dict] = {}

    def add(repo: str, source: str, stars_hint: int = 0, hint: str = "") -> None:
        add_candidate(candidates, repo, source, stars_hint, hint)

    # Source 1: public Vhailors/blood-projects daily dataset.
    try:
        raw = request_text("https://raw.githubusercontent.com/Vhailors/blood-projects/main/projects.json")
        dataset = json.loads(raw)
        for p in dataset.get("projects", []):
            repo = p.get("repo") or ""
            if not repo or repo.lower() in existing:
                continue
            try:
                stars = int(p.get("stars") or 0)
            except Exception:
                stars = 0
            # Keep the dataset from flooding the inspection queue.
            if stars < MIN_STARS_WATCHLIST and not repo.lower().startswith("anomalyco/"):
                continue
            add(repo, "blood-projects", stars, p.get("words") or "")
    except Exception as exc:
        print(f"warning: could not read blood-projects dataset: {exc}", file=sys.stderr)

    # Source 2: GitHub repository search for recent Blood repos.
    since = (today_ist() - timedelta(days=30)).strftime("%Y-%m-%d")
    queries = [
        f'"written in Blood" in:description,readme pushed:>{since}',
        f'"blood-lang" in:description,readme pushed:>{since}',
        f'"blood language" in:description,readme pushed:>{since}',
        "topic:blood-lang",
        "topic:blood",
    ]
    for query in queries:
        try:
            data = api_get("/search/repositories", {"q": query, "sort": "updated", "order": "desc", "per_page": 30})
            for r in data.get("items", []):
                if r.get("fork") or r.get("archived"):
                    continue
                repo = r.get("full_name") or ""
                if not repo or repo.lower() in existing:
                    continue
                add(repo, "github-search", int(r.get("stargazers_count") or 0), r.get("description") or "")
        except Exception as exc:
            print(f"warning: GitHub search failed ({query}): {exc}", file=sys.stderr)

    # Source 3: our curated Community awesome lists.
    # Read dynamically from the "community" entries in data/projects.json.
    gh_link = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
    awesome_lowers = {r.lower() for r in community_repos}
    for awesome_repo in community_repos:
        try:
            readme = api_get("/repos/" + awesome_repo + "/readme", raw=True)
        except Exception as exc:
            print(f"warning: could not read awesome list {awesome_repo}: {exc}", file=sys.stderr)
            continue
        links = set()
        for m in gh_link.finditer(readme):
            repo = m.group(1).rstrip(".,);]")
            if repo.endswith(".git"):
                repo = repo[:-4]
            if repo.count("/") != 1:
                continue
            links.add(repo)
        for repo in sorted(links):
            if repo.lower() in existing or repo.lower() in awesome_lowers:
                continue
            add(repo, "awesome:" + awesome_repo)
        print(f"awesome-list source: {awesome_repo} — {len(links)} GitHub links scanned", file=sys.stderr)

    def awesome_count(c: dict) -> int:
        return sum(1 for x in c.get("sources", []) if x.startswith("awesome:"))

    out = list(candidates.values())
    out.sort(key=lambda c: (
        0 if c["repo"].lower().startswith("anomalyco/") else 1,
        -(awesome_count(c) * 100 + len(c.get("sources", [])) * 10 + min(c.get("stars_hint", 0), 500)),
        -c.get("stars_hint", 0),
        c["repo"].lower(),
    ))
    return out

def inspect_candidate(c: dict, today: datetime) -> dict | None:
    repo = c["repo"]
    try:
        meta = api_get("/repos/" + repo)
    except Exception as exc:
        print(f"skip {repo}: metadata failed ({exc})", file=sys.stderr)
        return None
    if meta.get("archived") or meta.get("fork"):
        return None
    pushed = (meta.get("pushed_at") or "")[:10]
    try:
        pushed_dt = datetime.strptime(pushed, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except Exception:
        return None
    if (today - pushed_dt).days > 60:
        return None
    branch = meta.get("default_branch") or "main"
    try:
        tree = api_get(f"/repos/{repo}/git/trees/{urllib.parse.quote(branch, safe='')}", {"recursive": "1"})
    except Exception as exc:
        print(f"skip {repo}: tree failed ({exc})", file=sys.stderr)
        return None
    paths = [t.get("path", "") for t in tree.get("tree", []) if t.get("type") == "blob"]
    blood = [p for p in paths if p.endswith(".blood")]
    has_pkg = any(p == "package.blood" or p.endswith("/package.blood") for p in paths)
    has_ws = any(p == "workspace.blood" or p.endswith("/workspace.blood") for p in paths)
    if not blood:
        return None
    if not (has_pkg or has_ws or len(blood) >= 5):
        return None
    try:
        readme = api_get("/repos/" + repo + "/readme", raw=True)
    except Exception:
        return None
    if not readme or len(readme) < 100:
        return None
    stars = int(meta.get("stargazers_count") or 0)
    owner = (meta.get("owner") or {}).get("login") or repo.split("/")[0]
    if owner.lower() != "anomalyco" and stars < MIN_STARS_WATCHLIST:
        return None
    desc = clean_text(meta.get("description") or "") or first_readme_paragraph(readme)
    if len(desc) < 8:
        return None
    topics = meta.get("topics") or []
    text_for_cat = " ".join([meta.get("name") or "", desc, " ".join(topics), readme[:600]])
    category = guess_category(text_for_cat, official=(owner.lower() == "anomalyco"))
    section, cat, status = section_for_new(stars, owner, category)
    lic = (meta.get("license") or {}).get("spdx_id") or "Unclear"
    if lic == "NOASSERTION":
        lic = "Unclear"
    entry = {
        "repo": repo,
        "name": meta.get("name") or repo.split("/")[-1],
        "url": meta.get("html_url") or ("https://github.com/" + repo),
        "section": section,
        "category": cat,
        "description": desc,
        "status": status,
        "tags": topics[:5],
        "notes": "Auto-discovered candidate — verify section, category, status and description before merging.",
        "stars": stars,
        "license": lic,
        "blood_files": len(blood),
        "has_package_blood": has_pkg,
        "pushed": pushed,
    }
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Daily Anything Blood candidate curation")
    parser.add_argument("--dry-run", action="store_true", help="discover and report without writing data/projects.json")
    parser.add_argument("--report", default="", help="write a Markdown review report to this path")
    args = parser.parse_args()

    today = today_ist()
    data = json.loads(DATA_PATH.read_text())
    existing = {p["repo"].lower() for p in data.get("projects", [])}
    community_repos = [p["repo"] for p in data.get("projects", []) if p.get("section") == "community"]

    # Refresh metadata for existing entries (stars + last push only).
    refreshed = 0
    for p in data.get("projects", []):
        if p["repo"].lower().startswith("madewithblood/"):
            continue
        try:
            meta = api_get("/repos/" + p["repo"])
            new_stars = int(meta.get("stargazers_count") or 0)
            new_pushed = (meta.get("pushed_at") or "")[:10]
            if new_stars != p.get("stars") or (new_pushed and new_pushed != p.get("pushed")):
                p["stars"] = new_stars
                if new_pushed:
                    p["pushed"] = new_pushed
                refreshed += 1
        except Exception as exc:
            print(f"warning: metadata refresh failed for {p['repo']}: {exc}", file=sys.stderr)

    candidates = discover_candidates(existing, community_repos)
    new_entries: list[dict] = []
    inspected = 0
    for c in candidates:
        if inspected >= MAX_INSPECT or len(new_entries) >= MAX_NEW:
            break
        inspected += 1
        entry = inspect_candidate(c, today)
        if entry:
            entry["_sources"] = c.get("sources", [])
            new_entries.append(entry)
            existing.add(entry["repo"].lower())

    changed = refreshed > 0 or bool(new_entries)
    if changed:
        for entry in new_entries:
            clean_entry = {k: v for k, v in entry.items() if k != "_sources"}
            data.setdefault("projects", []).append(clean_entry)
        data["updated"] = today.strftime("%Y-%m-%d")
        if not args.dry_run:
            DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    lines = []
    lines.append(f"## Daily curation report — {today.strftime('%Y-%m-%d')} (IST)")
    lines.append("")
    if args.dry_run:
        lines.append("**DRY RUN** — no files were written.")
        lines.append("")
    lines.append(f"- Inspected candidates: **{inspected}** of {len(candidates)} discovered")
    lines.append(f"- New candidates proposed: **{len(new_entries)}**")
    lines.append(f"- Existing entries refreshed (stars/pushed): **{refreshed}**")
    lines.append(f"- Total entries after merge: **{len(data.get('projects', [])) + len(new_entries)}**")
    lines.append("")
    if new_entries:
        lines.append("### New candidates for review")
        lines.append("")
        for e in new_entries:
            srcs = e.get("_sources", [])
            src_note = (" · via " + ", ".join(srcs)) if srcs else ""
            lines.append(
                f"- **[{e['name']}]({e['url']})** (`{e['repo']}`) — {e['stars']}★ · "
                f"{e['section']} / {e['category']} · {e['blood_files']} `.blood` file(s) · {e['license']}{src_note}"
            )
            lines.append(f"  - {e['description']}")
        lines.append("")
        lines.append("### Review checklist before merging")
        lines.append("")
        lines.append("- [ ] Project actually contains meaningful `.blood` source (not just generated/template files)")
        lines.append("- [ ] Section and category are correct (Official / App / Library / Dev tool / Watchlist)")
        lines.append("- [ ] Description is accurate and not marketing fluff")
        lines.append("- [ ] Licence and caveats are correct")
        lines.append("- [ ] No duplicates or renamed repos")
        lines.append("")
    else:
        lines.append("No new candidates met the automatic verification bar today.")
        lines.append("")
    report_text = "\n".join(lines) + "\n"
    if args.report:
        Path(args.report).write_text(report_text)
    print(report_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

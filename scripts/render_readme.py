#!/usr/bin/env python3
"""Render README.md from data/projects.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
data = json.loads((ROOT / "data" / "projects.json").read_text())

def esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ").strip()

def stars(n):
    return "new" if not n else f"{n:,}"

def table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)

def project_row(p):
    name = f"**[{esc(p['name'])}]({p['url']})**<br>`{esc(p['repo'])}`"
    return [name, esc(p["description"]), stars(p["stars"]), esc(p["license"]), str(p["blood_files"]), esc(p["status"])]

def notes_list(items):
    lines = []
    for p in items:
        if p.get("notes"):
            lines.append(f"- **{p['name']}** — {esc(p['notes'])}")
    return lines

lines = []
lines.append("# Anything Blood")
lines.append("")
lines.append("**A curated index of apps, libraries, tools, and experiments actually built in [Blood](https://github.com/anomalyco/blood).**")
lines.append("")
lines.append("Blood is a fast, young language for building anything. There are already thousands of repos with “Blood” in the name — and plenty where the name is just a name. **Anything Blood** keeps a tighter list: projects with real `.blood` source, useful docs, and recent activity, plus clearly-labelled ecosystem tooling and a watchlist for promising new work.")
lines.append("")
lines.append("> Independent community project by [Made with Blood](https://madewithblood.dev). Not affiliated with or endorsed by anomalyco or the Blood project.")
lines.append("")
lines.append(f"**Snapshot:** {data["updated"]} · [Website](https://madewithblood.dev) · [Submit or correct a listing](https://github.com/madewithblood/anything-blood/issues/new/choose)")
lines.append("")
lines.append("## Start with Blood")
lines.append("")
lines.append("- [Blood language website](https://blood-lang.org/) — official docs, guides, and releases")
lines.append("- [anomalyco/blood](https://github.com/anomalyco/blood) — canonical compiler and standard library")
lines.append("- [Blood on X](https://x.com/blood_lang) — official account")
lines.append("- [Made with Blood](https://madewithblood.dev) — curated Blood builds with benchmarks and X posts")
lines.append("- [Built with Blood](https://buildwithblood.com/) — community build showcase")
lines.append("")
lines.append("## How projects get in")
lines.append("")
lines.append("1. **Actually written in Blood** — `.blood` source files and a `package.blood` / Blood workspace (platform glue such as a small Objective-C or C layer is noted).")
lines.append("2. **Usable** — a README that explains what it is and how to run it; a source repo or public demo.")
lines.append("3. **Active** — recently pushed and maintained at the snapshot date.")
lines.append("4. **Honest** — description, status, licence, and caveats are listed; unclear licences are marked.")
lines.append("")
lines.append("Ecosystem tools that are *for* Blood but written in another language live in a separate section. Only projects that meet the rules above are listed.")
lines.append("")
lines.append("## Official Blood projects")
lines.append("")
official = [p for p in data["projects"] if p["section"] == "official"]
lines.append(table([project_row(p) for p in official], ["Project", "What it is", "Stars", "License", ".blood", "Status"]))
lines.append("")
lines.extend(notes_list(official))
lines.append("")
lines.append("## Apps, libraries & tools")
lines.append("")
community = [p for p in data["projects"] if p["section"] in ("apps", "libs", "tools")]
cats = ["Creative & media", "Apps & desktop", "Web & browsers", "AI & agents", "Data & databases", "Libraries & UI", "Developer tools"]
for cat in cats:
    items = [p for p in community if p["category"] == cat]
    if not items:
        continue
    lines.append(f"### {cat}")
    lines.append("")
    lines.append(table([project_row(p) for p in items], ["Project", "What it is", "Stars", "License", ".blood", "Status"]))
    lines.append("")
    nts = notes_list(items)
    if nts:
        lines.extend(nts)
        lines.append("")
lines.append("## Ecosystem tooling (not pure Blood)")
lines.append("")
lines.append("These are useful tools built for Blood users, but the codebase itself is mostly or entirely another language. They are kept separate on purpose.")
lines.append("")
eco = [p for p in data["projects"] if p["section"] == "ecosystem"]
lines.append(table([project_row(p) for p in eco], ["Project", "What it is", "Stars", "License", ".blood", "Status"]))
lines.append("")
lines.extend(notes_list(eco))
lines.append("")
lines.append("## New & experimental")
lines.append("")
lines.append("Real Blood source, but very new at the last audit. Useful to watch; not battle-tested yet.")
lines.append("")
watch = [p for p in data["projects"] if p["section"] == "watchlist"]
lines.append(table([project_row(p) for p in watch], ["Project", "What it is", "Stars", "License", ".blood", "Status"]))
lines.append("")
lines.append("## Community awesome lists")
lines.append("")
lines.append("If you want breadth, these community lists cover far more than this curated page. **Awesome Blood by HOL** is the most complete.")
lines.append("")
community_lists = [p for p in data["projects"] if p["section"] == "community"]
lines.append(table([[f"**[{esc(p['name'])}]({p['url']})**<br>`{esc(p['repo'])}`", esc(p["description"]), stars(p["stars"]), esc(p["license"]), esc(p["notes"])] for p in community_lists], ["List", "What it is", "Stars", "License", "Notes"]))
lines.append("")
lines.append("## Daily curation")
lines.append("")
lines.append("A GitHub Actions workflow runs every day at **09:00 IST** to discover new Blood candidates from the public [Blood projects](https://github.com/Vhailors/blood-projects) dataset, GitHub search, and the curated **Community awesome lists** above. It verifies real Blood source, refreshes existing metadata, and opens a **pull request**. An AI reviewer (DeepSeek V4.1 Flash 1214 via OpenCode Go) plus strict deterministic checks auto-merge only clear updates; anything uncertain is labelled **needs-human** for review. Merging the PR updates the list; borderline projects stay in the watchlist until a human moves them.")
lines.append("")
lines.append("When the PR is merged, a `repository_dispatch` event triggers **madewithblood-site** to sync the data, rebuild, and deploy to Cloudflare Pages automatically.")
lines.append("")
lines.append("Manual run: **Actions → Daily curation (PR review) → Run workflow** (optionally with dry-run enabled).")
lines.append("")
lines.append("## Corrections & contributions")
lines.append("")
lines.append("Open an issue or PR. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the short rules. Maintainers can request correction or removal of their project at any time.")
lines.append("")
lines.append("## Credits & licence")
lines.append("")
lines.append("- List and README: MIT (see [LICENSE](LICENSE)).")
lines.append("- Each project belongs to its authors and keeps its own licence — check the linked repository before using it.")
lines.append(f"- Star counts, `.blood` file counts, last-push dates, and licences are a **snapshot** from the GitHub API on **{data["updated"]}**; verify before making decisions.")
lines.append("- Thanks to the maintainers of [Awesome Blood by HOL](https://github.com/hashgraph-online/awesome-blood), [Built with Blood](https://buildwithblood.com/), [Blood projects](https://github.com/Vhailors/blood-projects), and every builder listed here.")
lines.append("")

(ROOT / "README.md").write_text("\n".join(lines))
print(f"wrote README.md with {len(data['projects'])} projects")

#!/usr/bin/env python3
"""Check the contents of the two plugins.

    python3 tests/check_repo.py

The plugin directory accepts scripts only from verified organisations, so the
plugins hold text, JSON and one image. This check fails when another kind of
file slips in, when the text of a plugin names a script, when a manifest and the
marketplace disagree, or when SKILL.md names a file that is missing.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bad = []
listed = {p["name"]: p for p in json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))["plugins"]}
versions = set()
for lang in ("fr", "en"):
    name = f"unslop-{lang}"
    plugin = ROOT / "plugins" / name
    manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    versions.add(manifest["version"])
    entry = listed.get(name, {})
    if manifest["name"] != name or entry.get("source") != f"./plugins/{name}" or entry.get("description") != manifest["description"]:
        bad.append(f"{name}: the manifest and the marketplace disagree")
    if (plugin / "LICENSE").read_bytes() != (ROOT / "LICENSE").read_bytes():
        bad.append(f"{name}: its licence differs from the one of the repository")
    for f in (f for f in plugin.rglob("*") if f.is_file()):
        rel = f.relative_to(ROOT)
        if f.name != "LICENSE" and f.suffix not in (".md", ".json", ".png"):
            bad.append(f"{rel}: only text, JSON and PNG files belong in a plugin")
        elif f.suffix == ".md":
            text = f.read_text(encoding="utf-8")
            if re.search(r"\.py\b|\bpython3?\b|\$\{?[A-Z_]{3,}", text):
                bad.append(f"{rel}: names a script or a variable")
    skill = plugin / "skills" / name
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    if f"name: {name}\n" not in text:
        bad.append(f"{name}: SKILL.md has another name than its folder")
    for ref in set(re.findall(r"references/[\w.-]+", text)):
        if not (skill / ref).exists():
            bad.append(f"{name}: SKILL.md names {ref}, which is missing")
if len(versions) > 1:
    bad.append(f"the two plugins have different versions: {', '.join(sorted(versions))}")

for b in bad:
    print("FAILED", b)
print("all passed" if not bad else f"{len(bad)} failed")
sys.exit(bool(bad))

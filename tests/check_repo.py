#!/usr/bin/env python3
"""Check that the two plugins stay in step.

    python3 tests/check_repo.py

Each plugin has to be complete on its own, so the scripts and the licence exist
twice. This check fails when the copies differ, when a manifest and the
marketplace disagree, when SKILL.md names a file that is missing, or when a
script imports a module that opens the network or starts a program.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bad = []


def same(rel_fr: str, rel_en: str) -> None:
    if (ROOT / rel_fr).read_bytes() != (ROOT / rel_en).read_bytes():
        bad.append(f"{rel_fr} and {rel_en} differ")


for s in ("scan.py", "facts.py"):
    same(f"plugins/unslop-fr/skills/unslop-fr/scripts/{s}", f"plugins/unslop-en/skills/unslop-en/scripts/{s}")
for lang in ("fr", "en"):
    same("LICENSE", f"plugins/unslop-{lang}/LICENSE")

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
    skill = plugin / "skills" / name
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    if f"name: {name}\n" not in text:
        bad.append(f"{name}: SKILL.md has another name than its folder")
    for ref in set(re.findall(r"(?:references|scripts)/[\w.-]+", text)):
        if not (skill / ref).exists():
            bad.append(f"{name}: SKILL.md names {ref}, which is missing")
    for script in (skill / "scripts").glob("*.py"):
        found = re.findall(r"^\s*(?:import|from)\s+(subprocess|socket|urllib|http\.client|requests|ctypes)\b", script.read_text(encoding="utf-8"), re.M)
        if found:
            bad.append(f"{name}: {script.name} imports {', '.join(found)}")
if len(versions) > 1:
    bad.append(f"the two plugins have different versions: {', '.join(sorted(versions))}")

for b in bad:
    print("FAILED", b)
print("all passed" if not bad else f"{len(bad)} failed")
sys.exit(bool(bad))

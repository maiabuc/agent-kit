#!/usr/bin/env python3
"""Repo checks for agent-kit (used by CI): skill frontmatter, rules size, secrets, forbidden words."""
import os
import re
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
MAX_RULE_TOKENS = 2000
# Bracketed letters keep this file from matching its own patterns.
SECRET_RE = re.compile(r"sk-o[r]-|sk-an[t]-|gh[p]_|github_pa[t]_|AKI[A][0-9A-Z]{16}|-----BEGI[N] .*PRIVATE KEY-----")


def tracked_files():
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                             cwd=KIT, check=True, capture_output=True, text=True).stdout
        names = out.splitlines()
    except (OSError, subprocess.CalledProcessError):
        names = [str(p.relative_to(KIT)) for p in KIT.rglob("*") if ".git" not in p.parts]
    return [KIT / n for n in sorted(set(names)) if (KIT / n).is_file()]


def frontmatter(text):
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def main():
    errors = []

    for skill in sorted((KIT / "skills").glob("*/")):
        path = skill / "SKILL.md"
        if not path.is_file():
            errors.append(f"{skill.name}: missing SKILL.md")
            continue
        fm = frontmatter(path.read_text(encoding="utf-8"))
        if fm is None:
            errors.append(f"{path.relative_to(KIT)}: no YAML frontmatter")
            continue
        if fm.get("name") != skill.name:
            errors.append(f"{path.relative_to(KIT)}: name '{fm.get('name')}' != folder '{skill.name}'")
        if not fm.get("description"):
            errors.append(f"{path.relative_to(KIT)}: empty description")

    tmpl = (KIT / "templates" / "AGENTS.global.md.tmpl").read_text(encoding="utf-8")
    rendered = tmpl.replace("{{MEMORY_DIR}}", str(Path.home() / "memory"))
    tokens = len(rendered) // 4
    if tokens >= MAX_RULE_TOKENS:
        errors.append(f"templates/AGENTS.global.md.tmpl: ~{tokens} tokens (max {MAX_RULE_TOKENS})")

    words = [w.strip().lower() for w in os.environ.get("AGENT_KIT_FORBIDDEN_WORDS", "").split(",") if w.strip()]
    for path in tracked_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(KIT)
        if SECRET_RE.search(text):
            errors.append(f"{rel}: matches a secret pattern")
        lower = text.lower()
        for word in words:
            if word in lower:
                errors.append(f"{rel}: contains a forbidden word")

    for e in errors:
        print(f"check: {e}", file=sys.stderr)
    if errors:
        sys.exit(f"check: {len(errors)} problem(s)")
    print(f"check: ok (global rules ~{tokens} tokens)")


if __name__ == "__main__":
    main()

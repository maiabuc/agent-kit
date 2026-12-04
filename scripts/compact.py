#!/usr/bin/env python3
"""Monthly memory compaction (adapted from q-agent-harness): propose promotions, removals
and log roll-ups with a cheap model, apply only what you approve.

Usage: scripts/compact.py [--memory-dir PATH] [--model TIER_OR_ID] [--dry-run]
--dry-run shows what would be sent and makes no API call and no change.
"""
import argparse
import difflib
import datetime
import subprocess
import tempfile
# --- shared helper (duplicated in each script on purpose: no package) ---
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
CFG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "agent-kit"
API = "https://openrouter.ai/api/v1"


def load_env():
    """Load ~/.config/agent-kit/.env into os.environ (existing variables win)."""
    path = CFG / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            value = value.strip().strip("'\"")
            if value:
                os.environ.setdefault(key.strip(), value)


def load_routing():
    """Minimal parser for models/routing.yaml: returns {"tiers": {name: model}, "budget": {...}}."""
    data, section, tier = {"tiers": {}, "budget": {}}, None, None
    for raw in (KIT / "models" / "routing.yaml").read_text(encoding="utf-8").splitlines():
        line = raw.split(" #", 1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        value = value.strip()
        if indent == 0:
            section = key
        elif section == "tiers" and indent == 2:
            tier = key
        elif section == "tiers" and indent == 4 and key == "model":
            data["tiers"][tier] = value
        elif section == "budget" and indent == 2:
            data["budget"][key] = value
    return data


def resolve_model(name):
    """Tier name -> model ID from routing.yaml; anything with a '/' is already an ID."""
    if "/" in name:
        return name
    model = load_routing()["tiers"].get(name)
    if not model or model == "TBD":
        sys.exit(f"error: tier '{name}' has no model in models/routing.yaml (fill it or pass a full model ID)")
    return model


def memory_dir(arg=None):
    """--memory-dir, else the 'Memory repo:' line of the rendered global rules."""
    if arg:
        path = Path(arg).expanduser()
    else:
        rules = CFG / "AGENTS.md"
        match = re.search(r"^Memory repo: (.+)$", rules.read_text(encoding="utf-8"), re.M) if rules.is_file() else None
        if not match:
            sys.exit("error: memory dir unknown; pass --memory-dir or run scripts/install.sh first")
        path = Path(match.group(1).strip()).expanduser()
    if not (path / "preferences.md").is_file():
        sys.exit(f"error: {path}/preferences.md not found")
    return path


def api_key():
    load_env()
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit(f"error: OPENROUTER_API_KEY not set (env or {CFG / '.env'})")
    return key


def api(path, payload=None, timeout=120):
    """GET (payload None) or POST JSON to OpenRouter. Never prints the key."""
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json",
                 "X-Title": "agent-kit"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"error: OpenRouter {path} -> HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"error: OpenRouter {path} unreachable: {e.reason}")


def chat(model, messages, **extra):
    """Chat completion; returns (text, usage dict)."""
    out = api("/chat/completions", {"model": model, "messages": messages, **extra})
    return out["choices"][0]["message"]["content"] or "", out.get("usage") or {}
# --- end shared helper ---

TODAY = datetime.date.today().isoformat()
MARKER_RE = re.compile(r"<!-- compacted: [^>]* -->")
LESSON_RE = re.compile(r"^- .+ \(seen: (\d+), last: \d{4}-\d{2}-\d{2}\)$")
LOG_ENTRIES_MAX = 20
LIMITS = {"rules_tokens": 2000, "prefs_tokens": 1500, "readme_words": 400}

PROMPT = """You maintain an AI agent's Markdown memory. Propose the fewest, shortest changes.
Rules:
- Explicit corrections in feedback count immediately; other patterns need 3 occurrences.
- promote: a feedback pattern or a lesson (seen >= 3) -> a one-line rule in the right preferences.md section;
  a repeated workflow lesson -> create projects/<name>/procedures/<kebab-name>.md
  (format: "# Procedure: <name>", "Version: 1", "Validated: {today}", "Use when: ...", "## Steps" numbered, "## Done when").
- remove: preference rules that are stale, duplicated or contradicted by newer feedback.
- roll up: in a log.md over {max_log} entries, replace entries older than the newest {max_log} with one line per month
  ("## YYYY-MM: summary" + one bullet). Use action "replace" with the exact old text.
- English, no personal names, no secrets.
Return ONLY a JSON array, no prose:
[{{"file": "<path relative to memory repo>", "action": "add|replace|remove|create",
  "old": "<exact existing text; for add: the line to insert after, or empty to append>",
  "new": "<new text; empty for remove>", "reason": "<one line>",
  "lesson": "<exact lesson line promoted, or empty>"}}]
Return [] if nothing is worth changing.

INPUT
{inputs}"""


def gather(mem):
    parts, qualifying = [], False
    fb = (mem / "feedback.md").read_text(encoding="utf-8") if (mem / "feedback.md").is_file() else ""
    markers = list(MARKER_RE.finditer(fb))
    after = fb[markers[-1].end():] if markers else fb
    entries = [l for l in after.splitlines() if l.startswith("- ")]
    if entries:
        qualifying = True
        parts.append("## feedback.md (new entries)\n" + "\n".join(entries))
    for path in sorted(mem.glob("projects/*/lessons.md")):
        hot = [l for l in path.read_text(encoding="utf-8").splitlines()
               if (m := LESSON_RE.match(l)) and int(m.group(1)) >= 3]
        if hot:
            qualifying = True
            parts.append(f"## {path.relative_to(mem)} (seen >= 3)\n" + "\n".join(hot))
    for path in sorted(mem.glob("projects/*/log.md")):
        text = path.read_text(encoding="utf-8")
        if len(re.findall(r"^## \d{4}-\d{2}-\d{2}", text, re.M)) > LOG_ENTRIES_MAX:
            qualifying = True
            parts.append(f"## {path.relative_to(mem)}\n{text}")
    for path in [mem / "preferences.md", *sorted(mem.glob("projects/*/preferences.md"))]:
        if path.is_file():
            parts.append(f"## {path.relative_to(mem)}\n{path.read_text(encoding='utf-8')}")
    return qualifying, "\n\n".join(parts)


def parse_proposals(text):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < 0:
        sys.exit("error: model did not return a JSON array:\n" + text[:500])
    return json.loads(text[start:end + 1])


def apply(mem, p):
    """Return (path, new_content) or raise ValueError."""
    rel = Path(p.get("file", ""))
    path = (mem / rel).resolve()
    if rel.is_absolute() or mem.resolve() not in path.parents or path.suffix != ".md":
        raise ValueError(f"refusing path {rel}")
    action, old, new = p.get("action"), p.get("old") or "", p.get("new") or ""
    if action == "create":
        if path.exists():
            raise ValueError(f"{rel} already exists")
        return path, new.rstrip("\n") + "\n"
    if not path.is_file():
        raise ValueError(f"{rel} does not exist")
    cur = path.read_text(encoding="utf-8")
    if action == "add":
        if not old:
            return path, cur.rstrip("\n") + "\n" + new.rstrip("\n") + "\n"
        if cur.count(old) != 1:
            raise ValueError(f"anchor not found exactly once in {rel}")
        i = cur.index(old) + len(old)
        return path, cur[:i] + "\n" + new.rstrip("\n") + cur[i:]
    if action in ("replace", "remove"):
        if not old or cur.count(old) != 1:
            raise ValueError(f"old text not found exactly once in {rel}")
        result = cur.replace(old, new if action == "replace" else "")
        return path, re.sub(r"\n{3,}", "\n\n", result)
    raise ValueError(f"unknown action {action}")


def show_diff(mem, path, new):
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    rel = str(path.relative_to(mem.resolve()))
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), rel, rel))


def edit(text):
    with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as f:
        f.write(text)
    subprocess.run([os.environ.get("EDITOR", "vi"), f.name], check=False)
    edited = Path(f.name).read_text(encoding="utf-8")
    os.unlink(f.name)
    return edited


def size_report(mem):
    over = []
    rules = CFG / "AGENTS.md"
    if rules.is_file() and len(rules.read_text(encoding="utf-8")) // 4 >= LIMITS["rules_tokens"]:
        over.append(f"{rules}: over {LIMITS['rules_tokens']} tokens")
    prefs = mem / "preferences.md"
    if len(prefs.read_text(encoding="utf-8")) // 4 > LIMITS["prefs_tokens"]:
        over.append(f"preferences.md: over {LIMITS['prefs_tokens']} tokens")
    for readme in sorted(mem.glob("projects/*/README.md")):
        if len(readme.read_text(encoding="utf-8").split()) > LIMITS["readme_words"]:
            over.append(f"{readme.relative_to(mem)}: over {LIMITS['readme_words']} words")
    print("\nHot memory size: " + ("ok" if not over else "OVER BUDGET\n  " + "\n  ".join(over)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--memory-dir")
    ap.add_argument("--model", default="cheap", help="tier from models/routing.yaml or a full model ID")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    mem = memory_dir(args.memory_dir)

    qualifying, inputs = gather(mem)
    if not qualifying:
        print("Nothing to compact (no new feedback, no lesson seen >= 3, no log over "
              f"{LOG_ENTRIES_MAX} entries).")
        size_report(mem)
        return
    prompt = PROMPT.format(today=TODAY, max_log=LOG_ENTRIES_MAX, inputs=inputs)
    if args.dry_run:
        print(prompt)
        print(f"\n[dry-run] ~{len(prompt) // 4} tokens would be sent to {args.model}; nothing changed.")
        return

    model = resolve_model(args.model)
    text, usage = chat(model, [{"role": "user", "content": prompt}], temperature=0)
    proposals = parse_proposals(text)
    applied, promoted = [], []
    for i, p in enumerate(proposals, 1):
        while True:
            try:
                path, new = apply(mem, p)
            except ValueError as e:
                print(f"\n[{i}/{len(proposals)}] skipped: {e}")
                break
            print(f"\n[{i}/{len(proposals)}] {p.get('action')} {p.get('file')}: {p.get('reason', '')}")
            show_diff(mem, path, new)
            choice = input("Apply? [y/n/e] ").strip().lower()
            if choice == "e":
                p["new"] = edit(p.get("new") or "")
                continue
            if choice == "y":
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(new, encoding="utf-8")
                applied.append(str(path.relative_to(mem.resolve())))
                if p.get("lesson"):
                    promoted.append(p["lesson"].strip())
            break

    for lessons in mem.glob("projects/*/lessons.md"):
        text = lessons.read_text(encoding="utf-8")
        new = "\n".join(re.sub(r"\(seen: \d+, last: [\d-]+\)$", f"(promoted: {TODAY})", l)
                        if l.strip() in promoted else l for l in text.splitlines()) + "\n"
        if new != text:
            lessons.write_text(new, encoding="utf-8")
            applied.append(str(lessons.relative_to(mem)))
    fb = mem / "feedback.md"
    if fb.is_file():
        text = fb.read_text(encoding="utf-8")
        new = MARKER_RE.sub(f"<!-- compacted: {TODAY} -->", text) if MARKER_RE.search(text) \
            else text.rstrip("\n") + f"\n\n<!-- compacted: {TODAY} -->\n"
        fb.write_text(new, encoding="utf-8")
        applied.append("feedback.md")

    print(f"\nTokens: in {usage.get('prompt_tokens', '?')}, out {usage.get('completion_tokens', '?')}"
          + (f", cost ${usage['cost']}" if "cost" in usage else ""))
    size_report(mem)
    files = " ".join(sorted(set(applied)))
    print(f"\nSuggested commit:\n  cd {mem} && scripts/check.sh && git add {files} && "
          f"git commit -m 'memory: monthly compaction {TODAY}' && git push")


if __name__ == "__main__":
    main()

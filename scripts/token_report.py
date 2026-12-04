#!/usr/bin/env python3
"""Token/credit report: OpenRouter key usage and limit, plus feedback counts (last 30 days).

Usage: scripts/token_report.py [--memory-dir PATH]
"""
import argparse
import datetime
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


def feedback_counts(mem):
    since = datetime.date.today() - datetime.timedelta(days=30)
    plus = minus = 0
    for line in (mem / "feedback.md").read_text(encoding="utf-8").splitlines():
        cols = [c.strip() for c in line.lstrip("- ").split("|")]
        if not line.startswith("- ") or len(cols) < 5:
            continue
        try:
            day = datetime.date.fromisoformat(cols[0])
        except ValueError:
            continue
        if day >= since:
            plus += cols[3] == "+"
            minus += cols[3] in ("-", "−")
    return plus, minus


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--memory-dir")
    args = ap.parse_args()

    load_env()
    if os.environ.get("OPENROUTER_API_KEY"):
        key = api("/key").get("data", {})
        fmt = lambda v: "unlimited" if v is None else f"${v:.4f}" if isinstance(v, (int, float)) else str(v)
        print("OpenRouter key")
        for field in ("usage", "usage_daily", "usage_weekly", "usage_monthly", "limit", "limit_remaining"):
            if field in key:
                print(f"  {field:<16} {fmt(key[field])}")
        if "is_free_tier" in key:
            print(f"  {'free tier':<16} {key['is_free_tier']}")
        budget = load_routing()["budget"].get("monthly_usd", "TBD")
        print(f"  {'budget (month)':<16} {budget}")
    else:
        print("OpenRouter key: OPENROUTER_API_KEY not set, skipping usage.")

    try:
        mem = memory_dir(args.memory_dir)
    except SystemExit as e:
        print(f"Feedback: skipped ({e})")
        return
    plus, minus = feedback_counts(mem)
    print(f"Feedback (last 30 days): + {plus}  - {minus}")


if __name__ == "__main__":
    main()

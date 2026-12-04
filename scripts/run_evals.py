#!/usr/bin/env python3
"""Run eval prompts against models via OpenRouter; save answers next to grading criteria.

Usage: scripts/run_evals.py [--models TIER_OR_ID ...] [--prompts GLOB] [--memory-dir PATH]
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


def section(text, name):
    match = re.search(rf"^## {name}\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else ""


def system_context(mem_arg):
    rules = CFG / "AGENTS.md"
    if rules.is_file():
        mem = memory_dir(mem_arg)
        text = rules.read_text(encoding="utf-8")
    else:
        mem = memory_dir(mem_arg or "~/memory")
        tmpl = (KIT / "templates" / "AGENTS.global.md.tmpl").read_text(encoding="utf-8")
        text = tmpl.replace("{{MEMORY_DIR}}", str(mem))
    return text + "\n\n---\n\n" + (mem / "preferences.md").read_text(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", nargs="+", default=["free"], help="tiers from routing.yaml or full model IDs")
    ap.add_argument("--prompts", default="*", help="glob inside evals/prompts (e.g. '01*')")
    ap.add_argument("--memory-dir")
    args = ap.parse_args()

    prompts = sorted(p for p in (KIT / "evals" / "prompts").glob(args.prompts) if p.suffix == ".md")
    if not prompts:
        sys.exit(f"error: no prompts match {args.prompts}")
    models = [resolve_model(m) for m in args.models]
    api_key()  # fail early, before any work
    system = system_context(args.memory_dir)
    out_root = KIT / "evals" / "results" / datetime.date.today().isoformat()

    rows = []
    for model in models:
        slug = re.sub(r"[^a-z0-9.-]+", "-", model.lower()).strip("-")
        for path in prompts:
            text = path.read_text(encoding="utf-8")
            answer, usage = chat(model, [{"role": "system", "content": system},
                                         {"role": "user", "content": section(text, "Prompt")}])
            tin, tout = usage.get("prompt_tokens", "?"), usage.get("completion_tokens", "?")
            dest = out_root / slug / path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                f"# {path.stem} · {model}\n\nTokens: in {tin}, out {tout}\n\n"
                f"## Good answer\n{section(text, 'Good answer')}\n\n## Answer\n{answer}\n",
                encoding="utf-8")
            rows.append((path.stem, model, f"{tin}/{tout}", str(dest.relative_to(KIT))))

    widths = [max(len(r[i]) for r in rows + [("prompt", "model", "tokens in/out", "path")]) for i in range(4)]
    for r in [("prompt", "model", "tokens in/out", "path")] + rows:
        print(" | ".join(c.ljust(w) for c, w in zip(r, widths)))


if __name__ == "__main__":
    main()

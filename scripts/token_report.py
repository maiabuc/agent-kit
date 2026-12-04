#!/usr/bin/env python3
"""Token and cost report.

  token_report.py                  OpenRouter key usage/limit + feedback counts (last 30 days)
  token_report.py --by-task        one row per task (= harness session): tokens, cost, project
  token_report.py --current        one line for the latest session in this repo (for log.md)
  token_report.py --snapshot ID    record OpenRouter usage for a session (called by the OpenCode plugin)

Sources: Claude Code transcripts (~/.claude/projects/**/*.jsonl, exact tokens) and OpenRouter usage
snapshots taken at session start/idle (cost per session for any harness using the key; concurrent
sessions on the same key share deltas).
"""
import argparse
import datetime
import time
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memory_hook import memory_dir as hook_memory_dir, project_for, repo_root  # noqa: E402

USAGE_LOG = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "agent-kit" / "usage.jsonl"
CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"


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


def account_report(mem_arg):
    load_env()
    if os.environ.get("OPENROUTER_API_KEY"):
        key = api("/key").get("data", {})
        fmt = lambda v: "unlimited" if v is None else f"${v:.4f}" if isinstance(v, (int, float)) else str(v)
        print("OpenRouter key")
        for field in ("usage", "usage_daily", "usage_weekly", "usage_monthly", "limit", "limit_remaining"):
            if field in key:
                print(f"  {field:<16} {fmt(key[field])}")
        print(f"  {'budget (month)':<16} {load_routing()['budget'].get('monthly_usd', 'TBD')}")
    else:
        print("OpenRouter key: OPENROUTER_API_KEY not set, skipping usage.")
    try:
        mem = memory_dir(mem_arg)
    except SystemExit as e:
        print(f"Feedback: skipped ({e})")
        return
    plus, minus = feedback_counts(mem)
    print(f"Feedback (last 30 days): + {plus}  - {minus}")


def snapshot(session, cwd, harness):
    """Append the key's cumulative usage (USD) for a session. Silent no-op without a key."""
    load_env()
    if not os.environ.get("OPENROUTER_API_KEY"):
        return
    usage = api("/key", timeout=15).get("data", {}).get("usage")
    if usage is None:
        return
    USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": int(time.time()), "session": session, "cwd": cwd,
                            "harness": harness, "usage": usage}) + "\n")


def ts(value):
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def prompt_text(message):
    content = message.get("content")
    if isinstance(content, list):
        content = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    if not isinstance(content, str) or not content.strip() or content.lstrip().startswith("<"):
        return None
    return " ".join(content.split())


def claude_sessions(cutoff):
    sessions = {}
    if not CLAUDE_PROJECTS.is_dir():
        return []
    for path in CLAUDE_PROJECTS.rglob("*.jsonl"):
        if path.stat().st_mtime < cutoff:
            continue
        for raw in path.open(encoding="utf-8", errors="replace"):
            try:
                d = json.loads(raw)
            except json.JSONDecodeError:
                continue
            sid = d.get("sessionId")
            if not sid:
                continue
            s = sessions.setdefault(sid, {"harness": "claude-code", "session": sid, "cwd": None, "start": None,
                                          "end": None, "task": None, "models": set(), "msgs": {}})
            t = ts(d.get("timestamp"))
            if t:
                s["start"] = min(s["start"] or t, t)
                s["end"] = max(s["end"] or t, t)
            s["cwd"] = s["cwd"] or d.get("cwd")
            msg = d.get("message") or {}
            if d.get("type") == "user" and not s["task"] and not d.get("isMeta") and not d.get("isSidechain"):
                s["task"] = prompt_text(msg)
            if d.get("type") == "assistant" and msg.get("usage"):
                s["msgs"][msg.get("id") or raw[:64]] = msg["usage"]  # streamed lines repeat usage: last wins
                if msg.get("model"):
                    s["models"].add(msg["model"])
    rows = []
    for s in sessions.values():
        if not s["msgs"] or (s["end"] or 0) < cutoff:
            continue
        u = s.pop("msgs").values()
        s["in"] = sum(x.get("input_tokens", 0) + x.get("cache_creation_input_tokens", 0) for x in u)
        s["cached"] = sum(x.get("cache_read_input_tokens", 0) for x in u)
        s["out"] = sum(x.get("output_tokens", 0) for x in u)
        s["cost"] = None
        s["model"] = ", ".join(sorted(s.pop("models"))) or "?"
        rows.append(s)
    return rows


def snapshot_sessions(cutoff):
    if not USAGE_LOG.is_file():
        return []
    by = {}
    for raw in USAGE_LOG.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(raw)
        except json.JSONDecodeError:
            continue
        by.setdefault(d["session"], []).append(d)
    rows = []
    for sid, snaps in by.items():
        snaps.sort(key=lambda d: d["ts"])
        if snaps[-1]["ts"] < cutoff:
            continue
        rows.append({"harness": snaps[0].get("harness", "?"), "session": sid, "cwd": snaps[0].get("cwd"),
                     "start": snaps[0]["ts"], "end": snaps[-1]["ts"], "task": None, "model": "openrouter",
                     "in": None, "cached": None, "out": None,
                     "cost": round(snaps[-1]["usage"] - snaps[0]["usage"], 4)})
    return rows


def tasks(days):
    cutoff = time.time() - days * 86400
    rows = claude_sessions(cutoff) + snapshot_sessions(cutoff)
    mem = hook_memory_dir()
    for r in rows:
        cwd = r.get("cwd")
        r["project"] = (project_for(mem, cwd) if mem and cwd and Path(cwd).is_dir() else None) or "-"
        r["repo"] = str((repo_root(cwd) if cwd and Path(cwd).is_dir() else None) or cwd or "")
    return sorted(rows, key=lambda r: r["end"] or 0)


def num(v):
    return "-" if v is None else f"{v:,}" if isinstance(v, int) else f"${v:.4f}"


def by_task(days, project):
    rows = [r for r in tasks(days) if not project or r["project"] == project]
    if not rows:
        print(f"No sessions in the last {days} days.")
        return
    head = ("date", "harness", "project", "model", "task", "in", "cached", "out", "cost")
    table = [head] + [(datetime.datetime.fromtimestamp(r["start"]).strftime("%Y-%m-%d %H:%M"), r["harness"],
                       r["project"], r["model"][:24], (r["task"] or r["session"][:8])[:40],
                       num(r["in"]), num(r["cached"]), num(r["out"]), num(r["cost"])) for r in rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(head))]
    for row in table:
        print(" | ".join(c.ljust(w) for c, w in zip(row, widths)))
    print(f"\ntotal: in {num(sum(r['in'] or 0 for r in rows))}, cached {num(sum(r['cached'] or 0 for r in rows))}, "
          f"out {num(sum(r['out'] or 0 for r in rows))}, OpenRouter cost {num(sum((r['cost'] or 0.0) for r in rows))}")


def current():
    here = str(repo_root(os.getcwd()) or os.getcwd())
    rows = [r for r in tasks(2) if r["repo"] == here]
    if not rows:
        sys.exit("No recent session found for this repo.")
    r = rows[-1]
    if r["in"] is not None:
        print(f"Tokens: in {num(r['in'])}, cached {num(r['cached'])}, out {num(r['out'])} ({r['model']}, {r['harness']})")
    else:
        print(f"Cost: {num(r['cost'])} ({r['harness']}, OpenRouter)")


def main():
    ap = argparse.ArgumentParser(description="Token and cost report (see module docstring).")
    ap.add_argument("--memory-dir")
    ap.add_argument("--by-task", action="store_true", help="one row per harness session")
    ap.add_argument("--current", action="store_true", help="latest session in this repo, one line")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--project", help="filter --by-task to one memory project")
    ap.add_argument("--snapshot", metavar="SESSION_ID", help="record OpenRouter usage for a session")
    ap.add_argument("--cwd", default=os.getcwd())
    ap.add_argument("--harness", default="unknown")
    args = ap.parse_args()
    if args.snapshot:
        snapshot(args.snapshot, args.cwd, args.harness)
    elif args.by_task:
        by_task(args.days, args.project)
    elif args.current:
        current()
    else:
        account_report(args.memory_dir)


if __name__ == "__main__":
    main()

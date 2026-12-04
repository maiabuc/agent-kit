#!/usr/bin/env python3
"""Enforce the memory rules with harness hooks instead of trusting the model.

  start                 SessionStart: print hot memory (preferences + project preferences + README)
  stop [--plain]        Stop / session idle: commit + push pending memory changes; once per new
                        code commit, block and ask the agent to update memory (exit 2 + stderr,
                        or the reason on stdout with --plain for harnesses without exit-code hooks)
  project [DIR]         print the memory project matched to DIR's git repo (INDEX.md Repos column)
  claude-settings add|remove [--dry-run]
                        register / unregister the hooks in ~/.claude/settings.json

Hooks must never break a session: any unexpected error exits 0 with a note on stderr.
"""
import datetime
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
CFG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "agent-kit"
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "agent-kit" / "sessions"
SELF = f"python3 {shlex.quote(str(KIT / 'scripts' / 'memory_hook.py'))}"
FALLBACK_WINDOW = 12 * 3600  # used when the session start time is unknown


def git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout.rstrip() + (("\n" + r.stderr.strip()) if r.returncode else "")


def memory_dir():
    rules = CFG / "AGENTS.md"
    m = re.search(r"^Memory repo: (.+)$", rules.read_text(encoding="utf-8"), re.M) if rules.is_file() else None
    path = Path(m.group(1).strip()).expanduser() if m else None
    return path if path and (path / "preferences.md").is_file() else None


def repo_root(cwd):
    rc, out = git(cwd, "rev-parse", "--show-toplevel")
    return Path(out) if rc == 0 else None


def project_for(mem, cwd):
    root = repo_root(cwd) or Path(cwd)
    repo = root.name
    index = mem / "INDEX.md"
    if index.is_file():
        for line in index.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            m = re.match(r"\[([^\]]+)\]", cells[0]) if cells else None
            if not m or len(cells) < 4:
                continue
            repos = [r.strip() for r in cells[2].split(",") if r.strip()]
            if repo == m.group(1) or repo in repos:
                return m.group(1)
    return repo if (mem / "projects" / repo / "README.md").is_file() else None


def hook_input():
    if sys.stdin.isatty():
        return {}
    try:
        return json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}


def state_path(data, cwd):
    sid = data.get("session_id") or hashlib.sha1(str(cwd).encode()).hexdigest()[:12]
    return STATE / f"{re.sub(r'[^A-Za-z0-9_-]', '_', sid)}.json"


def load_state(path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state))


def cmd_start(data):
    cwd = data.get("cwd") or os.getcwd()
    mem = memory_dir()
    if not mem:
        return
    save_state(state_path(data, cwd), {"start": int(time.time())})
    project = project_for(mem, cwd)
    files = [mem / "preferences.md"]
    if project:
        files += [mem / "projects" / project / "preferences.md", mem / "projects" / project / "README.md"]
    out = ["# Hot memory (loaded by the agent-kit SessionStart hook; don't re-read these files)",
           f"Memory repo: {mem}",
           f"Project: {project}" if project else
           f"Project: none matched for repo '{(repo_root(cwd) or Path(cwd)).name}' (INDEX.md); ask if the task is non-trivial."]
    for f in files:
        if f.is_file():
            out.append(f"\n## {f.relative_to(mem)}\n{f.read_text(encoding='utf-8').strip()}")
    print("\n".join(out))


def commit_memory(mem):
    """Commit pending memory changes (check.sh runs via pre-commit too) and push. Returns problems."""
    problems = []
    rc, dirty = git(mem, "status", "--porcelain")
    if rc == 0 and dirty:
        check = subprocess.run([str(mem / "scripts" / "check.sh")], cwd=mem, capture_output=True, text=True)
        if check.returncode != 0:
            return [f"Memory repo check failed; fix and commit:\n{check.stderr.strip() or check.stdout.strip()}"]
        paths = [line[3:] for line in dirty.splitlines()]
        projects = {p.split("/")[1] for p in paths if p.startswith("projects/") and p.count("/") >= 2}
        scope = f"({projects.pop()})" if len(projects) == 1 else ""
        git(mem, "add", "-A")
        rc, out = git(mem, "commit", "-q", "-m", f"memory{scope}: session update")
        if rc != 0:
            return [f"Memory commit failed:\n{out}"]
    rc, ahead = git(mem, "rev-list", "--count", "@{u}..HEAD")
    if rc == 0 and ahead != "0":
        rc, out = git(mem, "push", "-q")
        if rc != 0:
            print(f"agent-kit: memory push failed: {out}", file=sys.stderr)
    return problems


def code_nudge(mem, cwd, project, state):
    """Ask for a memory update once per new code commit made this session."""
    root = repo_root(cwd)
    if not root or not project or root.resolve() == mem.resolve():
        return None
    rc, head = git(root, "rev-parse", "HEAD")
    if rc != 0 or head == state.get("nudged"):
        return None
    since = state.get("start") or int(time.time()) - FALLBACK_WINDOW
    rc, newest = git(root, "log", "-1", f"--since={since}", "--format=%ct")
    if rc != 0 or not newest:
        return None
    rc, mem_last = git(mem, "log", "-1", "--format=%ct", "--", f"projects/{project}")
    if rc == 0 and mem_last and int(mem_last) > int(newest):
        return None
    state["nudged"] = head
    msg = [f"Code was committed in '{root.name}' this session but memory projects/{project}/ wasn't updated since.",
           "Apply the memory skill now: log.md entry (with token usage, skill token-log), README status/next step, "
           "decisions or lessons if any. If nothing is worth storing, say 'Stored: nothing new' and stop."]
    rc, ahead = git(root, "rev-list", "--count", "@{u}..HEAD")
    if rc == 0 and ahead != "0":
        msg.append(f"Also push the code repo ({ahead} unpushed commit(s)).")
    return "\n".join(msg)


def cmd_stop(data, plain):
    cwd = data.get("cwd") or os.getcwd()
    mem = memory_dir()
    if not mem or data.get("stop_hook_active"):
        if mem:
            commit_memory(mem)
        return 0
    spath = state_path(data, cwd)
    state = load_state(spath)
    problems = [p for p in (code_nudge(mem, cwd, project_for(mem, cwd), state),) if p]
    problems += commit_memory(mem)  # after the nudge check: an auto-commit must not hide a missing update
    save_state(spath, state)
    if not problems:
        return 0
    reason = "\n\n".join(problems)
    if plain:
        print(reason)
        return 0
    print(reason, file=sys.stderr)
    return 2


def cmd_claude_settings(action, dry):
    path = Path.home() / ".claude" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    hooks = data.setdefault("hooks", {})
    wanted = {"SessionStart": f"{SELF} start", "Stop": f"{SELF} stop"}
    changes = []
    for event, command in wanted.items():
        groups = hooks.get(event, [])
        ours = [h for g in groups for h in g.get("hooks", []) if "scripts/memory_hook.py" in h.get("command", "")]
        if action == "add" and not any(h.get("command") == command for h in ours):
            for g in groups:  # replace stale copies (e.g. repo moved)
                g["hooks"] = [h for h in g.get("hooks", []) if "scripts/memory_hook.py" not in h.get("command", "")]
            groups = [g for g in groups if g.get("hooks")]
            groups.append({"hooks": [{"type": "command", "command": command}]})
            hooks[event] = groups
            changes.append(f"hook    {path}: {event} -> memory_hook.py")
        elif action == "remove" and ours:
            for g in groups:
                g["hooks"] = [h for h in g.get("hooks", []) if "scripts/memory_hook.py" not in h.get("command", "")]
            hooks[event] = [g for g in groups if g.get("hooks")]
            if not hooks[event]:
                del hooks[event]
            changes.append(f"unhook  {path}: {event}")
    if not hooks:
        data.pop("hooks", None)
    if changes and not dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file():
            stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            path.with_name(f"settings.json.bak.{stamp}").write_text(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for c in changes:
        print(("[dry-run] " if dry else "") + c)


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    try:
        if cmd == "start":
            cmd_start(hook_input())
        elif cmd == "stop":
            sys.exit(cmd_stop(hook_input(), "--plain" in args))
        elif cmd == "project":
            mem = memory_dir()
            p = project_for(mem, args[1] if len(args) > 1 else os.getcwd()) if mem else None
            if p:
                print(p)
        elif cmd == "claude-settings" and len(args) > 1 and args[1] in ("add", "remove"):
            cmd_claude_settings(args[1], "--dry-run" in args)
        else:
            sys.exit(__doc__)
    except SystemExit:
        raise
    except Exception as e:  # never break the harness session
        print(f"agent-kit memory_hook: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()

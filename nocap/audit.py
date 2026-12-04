"""`/nocap audit` and `hermes nocap audit`: what No Cap did with this profile's replies, in counts.

Doctor answers "is it installed right"; this answers "is it catching anything". It reads the local receipt store
only and prints numbers and No Cap's own fixed reason strings: never a claim's text, a command or a path, so the
report is the same in a terminal and in a chat.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional

from .verdict import CAP, NO_CAP, NO_RECEIPT

MIN_ROW = 20  # claims a surface or model needs before its row is printed
TOP_REASONS = 6
MAX_ROWS = 6
_NUM_RE = re.compile(r"#?\d[\d,.]*")
_PATH_RE = re.compile(r"(?:~|/)[^\s,;:]+")
_SAFE_RE = re.compile(r"[^\w .,'/()-]")


def reason(why: Any) -> str:
    """A receipt's reason as a bucket: counts and PR numbers become N, a path becomes "a path", 60 chars at most."""
    s = " ".join(str(why or "").split())
    if not s:
        return "no tool call backs it"
    s = s.split(": ", 1)[0]  # "the suite was changed in this turn: <what and where>" -> the fixed part
    s = _PATH_RE.sub("a path", s)
    s = _NUM_RE.sub("N", s)
    return _SAFE_RE.sub("", s)[:60].strip() or "other"


def _pct(n: int, d: int) -> str:
    if not d:
        return "0%"
    p = 100.0 * n / d
    if n and p < 1:
        return "<1%"
    return f"{p:.0f}%"


def _n(n: int) -> str:
    return f"{n:,}"


def build(records: List[Dict[str, Any]], days: Optional[int] = None, now: Optional[float] = None) -> Dict[str, Any]:
    now = time.time() if now is None else now
    replies = [r for r in records if isinstance(r, dict) and r.get("type", "reply") == "reply"]
    if days:
        replies = [r for r in replies if (r.get("ts") or 0) >= now - days * 86400]
    a: Dict[str, Any] = {"replies": len(replies), "with_claims": 0, "claims": 0, "hidden": 0, "silent": 0,
                         "silent_caps": 0, "verdicts": Counter(), "reasons": Counter(), "kinds": {}, "platforms": {},
                         "models": {}, "first": None, "last": None, "days": days}
    for r in replies:
        ts = r.get("ts")
        if isinstance(ts, (int, float)):
            a["first"] = ts if a["first"] is None else min(a["first"], ts)
            a["last"] = ts if a["last"] is None else max(a["last"], ts)
        rs = [x for x in (r.get("receipts") or []) if isinstance(x, dict) and x.get("verdict") in (CAP, NO_CAP, NO_RECEIPT)]
        if not rs:
            continue
        a["with_claims"] += 1
        hidden = [x for x in rs if x.get("hidden")]
        if len(hidden) == len(rs) and r.get("mode") != "quiet":
            a["silent"] += 1  # every claim was unsure and unstamped: the reply went out with no footer
        if r.get("mode") == "quiet" and any(x["verdict"] == CAP for x in rs):
            a["silent_caps"] += 1
        for x in rs:
            v = x["verdict"]
            a["claims"] += 1
            a["verdicts"][v] += 1
            a["hidden"] += 1 if x.get("hidden") else 0
            if v == NO_RECEIPT:
                a["reasons"][reason(x.get("why"))] += 1
            for group, key in (("kinds", x.get("kind")), ("platforms", r.get("platform")), ("models", r.get("model"))):
                row = a[group].setdefault(str(key or "unknown")[:40], Counter())
                row["n"] += 1
                row[v] += 1
    return a


def _rows(group: Dict[str, Counter], label: str) -> List[str]:
    rows = sorted(((k, c) for k, c in group.items() if c["n"] >= MIN_ROW), key=lambda kc: -kc[1]["n"])[:MAX_ROWS]
    if not rows:
        return []
    out = [f"**{label}** (rows with {MIN_ROW}+ claims)"]
    for k, c in rows:
        out.append(f"- {_SAFE_RE.sub('', k)}: {_n(c['n'])} claims · 🧾 {_pct(c[NO_CAP], c['n'])} · "
                   f"🤔 {_pct(c[NO_RECEIPT], c['n'])} · 🧢 {_n(c[CAP])}")
    return out


def advice(a: Dict[str, Any], show_uncertain: str, unproven_line: bool, mode: str) -> List[str]:
    out = []
    n, v = a["claims"], a["verdicts"]
    if mode == "quiet":
        out.append("- Mode is quiet: nothing is stamped on replies. Set mode to annotate to see the footer.")
    if n >= 50 and v[CAP] * 100 < n:
        out.append("- Few or no 🧢 is the expected reading here, not a fault: a 🧢 needs a tool output in the same "
                   "turn that says the opposite of the claim. Many 🧾 beside almost no 🧢 means this agent's claims "
                   "match its tool output when there is output to match.")
    if n and a["hidden"] * 5 >= n and not unproven_line and show_uncertain == "off":
        out.append(f"- {_pct(a['hidden'], n)} of the claims had no receipt and were never stamped. For one count "
                   "line under such replies (no per-claim 🤔): `hermes config set "
                   "plugins.entries.no-cap.settings.unproven_line on`. /nocap all lists them for the last reply, "
                   "and /cap makes the agent prove them.")
    top = a["reasons"].most_common(1)
    if top and top[0][0].startswith("test output seen") and top[0][1] * 10 >= max(1, v[NO_RECEIPT]):
        out.append("- The top reason is test output read from a log or a background run. No Cap only credits a "
                   "test command it saw run in the turn; a claim worded \"the log shows N passed\" is checked "
                   "against the log read.")
    if not out:
        out.append("- Nothing to change.")
    return out


def text(a: Dict[str, Any], show_uncertain: str = "off", unproven_line: bool = False, mode: str = "annotate") -> str:
    span = f"last {a['days']} day(s)" if a.get("days") else "whole store"
    if a["first"] is not None and not a.get("days"):
        span += f", {max(1, round((a['last'] - a['first']) / 86400))} day(s) of replies"
    lines = [f"🔎 **No Cap audit** · {span}"]
    if not a["replies"]:
        lines.append("No checked replies in the store yet. /nocap doctor checks the setup.")
        return "\n".join(lines)
    n, v = a["claims"], a["verdicts"]
    lines.append(f"Replies checked: {_n(a['replies'])} · with a checkable claim: {_n(a['with_claims'])} · "
                 f"claims: {_n(n)}")
    if not n:
        lines.append("No checkable claims found in those replies (tests, CI, build, push, merge, deploy, file, URL, "
                     "SHA, counts).")
        return "\n".join(lines)
    lines.append(f"🧾 {_n(v[NO_CAP])} proven ({_pct(v[NO_CAP], n)}) · 🧢 {_n(v[CAP])} contradicted "
                 f"({_pct(v[CAP], n)}) · 🤔 {_n(v[NO_RECEIPT])} no receipt ({_pct(v[NO_RECEIPT], n)})")
    lines.append(f"Stamped on replies: {_n(n - a['hidden'])} · recorded but not stamped: {_n(a['hidden'])} "
                 f"(show_uncertain: {show_uncertain}; unproven_line: {'on' if unproven_line else 'off'})")
    if a["silent"]:
        lines.append(f"Blind spot: {_n(a['silent'])} repl{'ies' if a['silent'] != 1 else 'y'} held only claims "
                     "without a receipt and went out with no stamp.")
    if a["silent_caps"]:
        lines.append(f"Quiet mode hid a 🧢 on {_n(a['silent_caps'])} repl{'ies' if a['silent_caps'] != 1 else 'y'}.")
    if a["reasons"]:
        lines.append("**Why claims had no receipt**")
        for why, k in a["reasons"].most_common(TOP_REASONS):
            lines.append(f"- {_n(k)} · {why}")
        rest = v[NO_RECEIPT] - sum(k for _, k in a["reasons"].most_common(TOP_REASONS))
        if rest > 0:
            lines.append(f"- {_n(rest)} · other reasons")
    lines += _rows(a["kinds"], "By claim type")
    lines += _rows(a["platforms"], "By surface")
    lines += _rows(a["models"], "By model")
    lines.append("**What to do**")
    lines += advice(a, show_uncertain, unproven_line, mode)
    return "\n".join(lines)

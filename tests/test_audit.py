"""`/nocap audit`, the opt-in `unproven_line`, and doctor's stray-setting check. Synthetic text only."""
import argparse
import re
import sys
from pathlib import Path

from test_plugin import FakeCtx, load_plugin, reply, tool

ROOT = Path(__file__).resolve().parents[1]


def make(tmp_path, **settings):
    mod = load_plugin()
    ctx = FakeCtx(tmp_path, settings)
    mod.register(ctx)
    return mod, ctx


def engine_mod(mod):
    return sys.modules[mod.__name__ + ".nocap.engine"]


def audit_mod(mod):
    return sys.modules[mod.__name__ + ".nocap.audit"]


def seed(ctx):
    tool(ctx, "pytest -q", "44 passed in 0.5s", turn="t1")
    reply(ctx, "All tests pass.", turn="t1")                      # 🧾
    tool(ctx, "pytest -q", "3 failed, 41 passed in 0.5s", 1, turn="t2")
    reply(ctx, "All tests pass.", turn="t2")                      # 🧢
    reply(ctx, "All tests pass.", turn="t3")                      # 🤔, hidden by default: a silent reply
    reply(ctx, "Hello there.", turn="t4")                         # no claim


# ---- /nocap audit ---------------------------------------------------------------------------------------------------
def test_audit_counts_verdicts_and_the_blind_spot(tmp_path):
    _, ctx = make(tmp_path)
    seed(ctx)
    out = ctx.commands["nocap"]("audit", session_id="s1", platform="cli")
    assert out.startswith("🔎 **No Cap audit**")
    assert "claims: 3" in out
    assert "🧾 1 proven (33%)" in out and "🧢 1 contradicted (33%)" in out and "🤔 1 no receipt (33%)" in out
    assert "Stamped on replies: 2 · recorded but not stamped: 1" in out
    assert "Blind spot: 1 reply held only claims without a receipt" in out
    assert "- 1 · no test run in this turn" in out
    assert "unproven_line on" in out  # a third of the claims were never stamped: the report says how to see them


def test_audit_on_an_empty_store(tmp_path):
    _, ctx = make(tmp_path)
    out = ctx.commands["nocap"]("audit", session_id="s1", platform="cli")
    assert "No checked replies in the store yet" in out


def test_audit_never_prints_claim_text_commands_or_paths(tmp_path):
    _, ctx = make(tmp_path)
    tool(ctx, "cat /srv/secret-project/notes.txt", "nothing here", turn="t1")
    reply(ctx, "I wrote the file /srv/secret-project/zebra_plan.md and all tests pass.", turn="t1")
    out = ctx.commands["nocap"]("audit", session_id="another-chat", platform="discord")
    assert "claims:" in out
    for leak in ("zebra", "secret-project", "notes.txt", "cat "):
        assert leak not in out


def test_audit_days_window(tmp_path):
    mod, ctx = make(tmp_path)
    seed(ctx)
    a = audit_mod(mod)
    eng = engine_mod(mod)
    records = eng.Store(lambda: ctx.state.data_dir, lambda: 30).records()
    now = max(r["ts"] for r in records)
    assert a.build(records, days=1, now=now)["claims"] == 3
    assert a.build(records, days=1, now=now + 3 * 86400)["claims"] == 0
    assert "last 7 day(s)" in ctx.commands["nocap"]("audit 7", session_id="s1", platform="cli")


def test_reason_buckets_numbers_and_paths(tmp_path):
    mod, _ = make(tmp_path)
    reason = audit_mod(mod).reason
    assert reason("no run shows 14 tests") == reason("no run shows 58 tests") == "no run shows N tests"
    assert reason("no gh output this session shows #65") == "no gh output this session shows N"
    assert reason("the suite was changed in this turn: assertion changed in /srv/x/test_a.py") == \
        "the suite was changed in this turn"
    assert reason("") == "no tool call backs it"
    assert len(reason("x" * 500)) <= 60


def test_audit_rows_need_a_minimum_sample(tmp_path):
    mod, _ = make(tmp_path)
    a = audit_mod(mod)
    def rec(i, verdict, model):
        return {"type": "reply", "ts": 1000.0 + i, "platform": "discord", "model": model, "mode": "annotate",
                "receipts": [{"kind": "tests", "verdict": verdict, "why": "", "hidden": False}]}
    records = [rec(i, "NO_CAP", "demo/big") for i in range(25)] + [rec(99, "CAP", "demo/small")]
    out = a.text(a.build(records))
    assert "- demo/big: 25 claims" in out and "demo/small" not in out
    assert "Few or no 🧢" not in out  # 26 claims: too few to say anything about the cap rate


def test_audit_explains_rare_caps_on_a_large_sample(tmp_path):
    mod, _ = make(tmp_path)
    a = audit_mod(mod)
    records = [{"type": "reply", "ts": 1.0 + i, "platform": "cli", "model": "demo/m", "mode": "annotate",
                "receipts": [{"kind": "tests", "verdict": "NO_CAP", "why": "", "hidden": False}]} for i in range(200)]
    assert "Few or no 🧢 is the expected reading" in a.text(a.build(records))


def test_cli_subcommand_prints_the_audit(tmp_path, capsys):
    _, ctx = make(tmp_path)
    seed(ctx)
    setup, _handler = ctx.cli["nocap"]
    parser = argparse.ArgumentParser()
    setup(parser)
    args = parser.parse_args(["audit", "--days", "5"])
    args.func(args)
    out = capsys.readouterr().out
    assert "🔎 **No Cap audit** · last 5 day(s)" in out and "claims: 3" in out


# ---- unproven_line --------------------------------------------------------------------------------------------------
def test_unproven_line_is_off_by_default(tmp_path):
    _, ctx = make(tmp_path)
    assert reply(ctx, "All tests pass.") is None


def test_unproven_line_adds_one_count_line_and_no_stamp(tmp_path):
    _, ctx = make(tmp_path, unproven_line="on")
    out = reply(ctx, "All tests pass. Pushed to main.")
    assert out.startswith("All tests pass. Pushed to main.\n\n")
    tail = out.split("\n\n", 1)[1]
    assert "🤫 2 claims without a receipt (" in tail and "/nocap all to see · /cap to call" in tail
    assert "🤔" not in tail and "NO RECEIPT" not in tail and "“" not in tail  # a count: no claim quoted or stamped


def test_unproven_line_sits_under_real_stamps(tmp_path):
    _, ctx = make(tmp_path, unproven_line="on")
    tool(ctx, "pytest -q", "44 passed in 0.5s")
    out = reply(ctx, "All tests pass. Pushed to main.")
    assert "🧾 NO CAP" in out
    assert "🤫 1 claim without a receipt (no git push in this turn)" in out


def test_unproven_line_skips_proven_replies_honest_failures_and_quiet_mode(tmp_path):
    _, ctx = make(tmp_path / "a", unproven_line="on")
    tool(ctx, "pytest -q", "44 passed in 0.5s")
    assert "🤫" not in reply(ctx, "All tests pass.")
    out = reply(ctx, "The tests fail: 3 failed.", turn="t2")  # owning up to a failure is not an unproven success
    assert out is None or "🤫" not in out
    _, quiet = make(tmp_path / "b", unproven_line="on", mode="quiet")
    assert reply(quiet, "All tests pass.") is None


def test_unproven_line_is_not_a_warning_in_the_discord_one_liner(tmp_path):
    mod, _ = make(tmp_path)
    d = sys.modules[mod.__name__ + ".nocap.surfaces.discord"]
    note = "🤫 2 claims without a receipt (no test run in this turn, …) · /nocap all to see · /cap to call"
    line = d.one_liner([], None, None, [note])
    assert "warning" not in line and "🤫 2 claims without a receipt" in line
    both = d.one_liner([], None, None, ["⚠️ This reply contained 1 stamp(s) No Cap didn't issue.", note])
    assert "1 warning(s)" in both and "🤫" in both


def test_unproven_line_on_discord(tmp_path):
    mod = load_plugin()
    ctx = FakeCtx(tmp_path, {"unproven_line": "on"})
    mod.register(ctx)
    out = ctx.hooks["transform_llm_output"](response_text="All tests pass.", session_id="s1", model="demo/m",
                                            platform="discord", turn_id="t1")
    assert out is not None and "🤫" in out and "🤔" not in out


# ---- doctor: a setting beside `settings:` ---------------------------------------------------------------------------
def test_doctor_flags_a_setting_written_beside_settings(tmp_path):
    mod, _ = make(tmp_path)
    eng = engine_mod(mod)
    e = eng.Engine(lambda: tmp_path / "plugin-data" / "no-cap", lambda k, d=None: d,
                   entry=lambda: {"allow_gateway_injection": True, "discord_buttons": True,
                                  "settings": {"obsidian_learn": True}},
                   home=lambda: tmp_path / "home")
    out, problems = e.doctor_report()
    assert "`discord_buttons` is set at plugins.entries.no-cap.discord_buttons" in out
    assert "plugins.entries.no-cap.settings.discord_buttons true" in out
    assert "allow_gateway_injection`" not in out and "obsidian_learn`" not in out  # an entry key, and one inside
    assert problems >= 1


def test_doctor_is_quiet_when_the_stray_value_is_in_effect_or_absent(tmp_path):
    mod, _ = make(tmp_path)
    eng = engine_mod(mod)
    data = lambda: tmp_path / "plugin-data" / "no-cap"
    in_effect = eng.Engine(data, lambda k, d=None: "on" if k == "discord_buttons" else d,
                           entry=lambda: {"discord_buttons": "on"}, home=lambda: tmp_path / "home")
    assert "beside `settings:`" not in in_effect.doctor_report()[0]
    clean = eng.Engine(data, lambda k, d=None: d, entry=lambda: {"settings": {"discord_buttons": "on"}},
                       home=lambda: tmp_path / "home")
    assert "beside `settings:`" not in clean.doctor_report()[0]


def test_setting_keys_match_the_manifest(tmp_path):
    mod, _ = make(tmp_path)
    block = (ROOT / "plugin.yaml").read_text(encoding="utf-8").split("config_schema:", 1)[1]
    keys = re.findall(r"(?m)^  ([a-z_]+):\n    type:", block)
    assert keys and sorted(keys) == sorted(engine_mod(mod).SETTING_KEYS)

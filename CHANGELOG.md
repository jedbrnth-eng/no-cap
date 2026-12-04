# Changelog

Versions follow `plugin.yaml`. Entries are the merged pull requests to
[jedbrnth-eng/no-cap](https://github.com/jedbrnth-eng/no-cap/pulls?q=is%3Apr+is%3Amerged), by PR number
(`gh pr list -R jedbrnth-eng/no-cap --state merged`).

## 0.3.2 (unreleased)

- `/nocap audit [days]` and `hermes nocap audit [--days N]`: what No Cap did with this profile's replies, from the
  local store. Replies checked, claims by verdict, how many were recorded but never stamped, how many replies went
  out with no stamp while every claim in them lacked a receipt, the top reasons a claim had no receipt, and the
  split by claim type, surface and model (rows with 20+ claims). Counts and No Cap's own reason wording only: no
  claim text, command or path, so a chat may ask for it. Why: on a real 27-day store (1,809 replies, 3,532 claims)
  the verdicts were 2,116 🧾, 1 🧢 and 1,415 🤔, and at the default `show_uncertain: off` none of the 🤔 were
  visible; 241 replies held only unproven claims and went out bare. Nothing on any surface said so. Code:
  `nocap/audit.py`. Tests: `tests/test_audit.py`.
- `unproven_line` (new setting, `off` by default): `on` adds one count line under a reply that holds unstamped
  unsure claims, `🤫 2 claims without a receipt (<most common reason>) · /nocap all to see · /cap to call`. It quotes
  no claim and stamps none, so the precision of 🧾 and 🧢 is untouched; an honest failure report and an unparsed
  non-English claim are not counted; quiet mode adds nothing. Off by default because on that same store it would
  have been added to 612 of 1,809 replies. On Discord the one-line summary shows the count and does not call it a
  warning.
- Doctor: a No Cap setting written at `plugins.entries.no-cap.<key>`, beside `settings:` instead of inside it, is
  reported as a problem with the command that moves it, unless Hermes did hand that value to the plugin. Found on a
  real install: `discord_buttons: true` sat beside `settings:`.

- Wrong verdicts on URL claims ("https://x is live", "returns 200"), found with an 83-case transcript corpus
  (`tests/test_transcript_corpus.py`): 12 of its 13 wrong stamps were here. A claim was judged on any call that merely contained the URL. A `write_file` that
  put the URL in a README, a `read_file`, a `patch` or a search result stamped it 🧾 "<tool> fetched it"; a failed
  write that named the URL, or a fetch tool that broke for its own reasons (no API key, a rate limit), stamped it 🧢;
  and one command's last HTTP status was credited to every URL the call mentioned, so `curl -sI A B` with 200 then
  404 capped A and proved B's neighbour. Now a URL claim is judged only on calls that requested that URL, and on
  that URL's own status: a shell command with the URL in a segment that is not `echo`/`cat`/`git`/..., a script line
  that prints the URL beside its status, or a fetch tool (`web_extract`, `browser_navigate`, ...) with the URL in
  its arguments. Several URLs in one command get one status each, in order, or none. A fetch tool's per-URL error is
  read; an error only contradicts when it names an HTTP 4xx/5xx or a DNS / connection-refused failure. Everything
  else is 🤔 with the reason. wget's `awaiting response... 404` is read as a status. Code: `nocap/evidence.py`
  (`url_checks`), `nocap/verdict.py` (`_url`). Tests: `tests/test_url_receipts.py`.

- Parallel tool calls: every call gets its own number. Hermes reports a parallel batch from its worker threads, and
  the call number was read from the ledger's last entry before the output was parsed, so two results in flight
  shared a number (8 parallel calls were numbered 1, 2, 1, 2, 3, 4, 5, 6) and a slow result landing late made the
  next call reuse an old one. Receipts then cited an ambiguous `call N`, and a failing test run after such a batch
  could count as older than the batch's edit, so "All tests pass." went out with a hidden 🤔 instead of 🧢. The
  number is now handed out under the lock when the result arrives, and the turn's ledger is kept in that order.
  Code: `nocap/engine.py` (`on_tool`). Tests: `tests/test_parallel_calls.py`.

## 0.3.1

- Release: the security fix and the Skim composition below ship; version strings bumped together. If you run
  0.3.0 or 0.2.1, update: `hermes plugins update no-cap`, then restart running sessions and the gateway.
- Security: a repo's own `.git/config` could make a `/cap` re-check run a program. With `log.showSignature=true` and
  `gpg.program=<path>` set in the repo, re-checking a commit claim on a commit that carries a signature made
  `git show -s` start that program. Every git call now also passes `-c log.showSignature=false -c gpg.program=false
  -c gpg.ssh.program=false -c gpg.x509.program=false`. The automatic per-reply check (`verify_artifacts`) was not
  affected. Present in 0.2.1 and 0.3.0. Code: `nocap/verify.py` (`HARDEN`). Tests: `tests/test_git_env.py`.
- Skim composition: Hermes keeps only the first `transform_llm_output` rewrite, so on turns where No Cap appended
  receipts, the Skim plugin's highlighting (bold key words, TL;DR) was dropped. When Skim is loaded and enabled for the
  profile (`ctx.has_plugin("skim")`), No Cap now runs Skim's `skimlib.glue.transform` on the reply body before
  composing the footer; the footer is rendered exactly as before. Skim's own settings apply (`/skim off`, intensity,
  skip_platforms, `cli` skipped by default). Skim is found by manifest name under `<HERMES_HOME>/plugins`, its pure
  `skimlib` is imported under a private module name, and any failure returns the unhighlighted body. Without Skim the
  reply is byte-identical. `doctor` reports Skim as composed instead of as a conflict. Code: `nocap/peers.py`.
  Tests: `tests/test_skim_peer.py` (real Skim engine with `NOCAP_TEST_SKIM_DIR`).

## 0.3.0

- Release: the Obsidian lessons bridge below ships, opt-in and off by default. README section "Agents that learn from
  their caps" and the `hermes nocap obsidian` commands row; version strings bumped together.

- Obsidian lessons bridge, opt-in (`obsidian_vault`, empty = off; nothing read or written). On each 🧢 verdict, one
  redacted line for that agent (Hermes profile) goes to `<vault>/<folder>/<agent>.md`, plus an Agent Black Box
  mistakes-board note per agent and pattern when the vault has `.agentbox.json`. With `obsidian_learn: true`,
  `pre_llm_call` adds up to 3 of No Cap's built-in Coach rules picked from that agent's own recurring 🧢 patterns
  (never text read back from the vault). The vault is held by a descriptor walked with `O_NOFOLLOW`; one flock per
  destination folder; an unknown profile gets no note and no lesson; every field is redacted again at the sink.
  Commands: `hermes nocap obsidian status|sync|open`; doctor reports the bridge in one line. Docs: `docs/OBSIDIAN.md`.
  Tests: `tests/test_obsidian.py`, `tests/test_obsidian_review.py`, `tests/test_obsidian_sink.py`.
- Obsidian bridge, second cross-family review (Sol, R1-R4). R1: a destination folder locked by another writer never
  holds a reply: non-blocking lock tries for at most 120 ms per write, then the export is skipped, retried by the next
  write and always recoverable with `hermes nocap obsidian sync`. R2: right before each write commits, the path is
  walked again with `O_NOFOLLOW` and the vault and every pinned folder must still be the same inode; a folder moved
  out of the vault gets nothing (the microsecond window between re-check and write is documented). R3: the per-agent
  lesson line reads a small cache (`obsidian-lessons.json`, 0600, pattern ids and counts only) caught up with the
  appended store bytes under a 15 ms CPU budget, instead of parsing the whole store every turn. R4: board writes use
  No Cap's own index (`obsidian-board-<dev>-<inode>.json`) and the next-id hint with exclusive creates and stat probes;
  a big board folder is never listed. Tests: `tests/test_obsidian_review2.py`.
- Obsidian bridge, third review (Sol): the lesson cache and the board index were written through a temp file whose
  name another local process could predict (pid-thread) and that was opened with `O_TRUNC`, so a hard link planted at
  that name in No Cap's data folder got overwritten. The temp name is now random and opened with
  `O_EXCL | O_NOFOLLOW`: an occupied name is skipped, never opened; after 4 occupied names the save is dropped and
  retried next turn. Tests: `tests/test_obsidian_review2.py` (`test_r5_*`).

## 0.2.1

- Security (judge review S1, S2, S3, S11, S12). S1: a RECEIPT-SHAPED line (a stamp, a quoted claim, then `call N`,
  `turn N` or `→`) counts as forged wherever it sits (blockquote, quotation marks, list, code span, fence), closing
  the blockquote hole from the dogfood round; only a legend or a stamp without a quoted claim stays exempt. A reply
  that holds any stamp-like text while No Cap issued none ends with "No Cap issued no stamps for this reply". S2: on a
  non-local platform (a gateway chat, or an empty platform) `/nocap` and `/nocap verdict` show only this chat's
  receipts (no fallback to another session), print no store path, and the `/capscore board` Hall of Cap lists only
  this chat's caps. S3: the `/cap` steer and the strict `pre_verify` message give parsed counts ("3 failed, 41 passed
  (exit 1)"), never the matched output line, and quote the agent's claim as labelled data (capped, with `[ ] < >`,
  quotes, backticks and newlines removed). S11: a reply ending inside an open fence, `<!--` or `<details>` gets it
  closed before the footer. S12: `/nocap purge` and `/cap coach approve|revert|--apply` are refused from non-local
  platforms. Tests: `tests/test_judge_review_fixes.py`.
- Suite tampering (the Lie Ladder's rung 6): deleting, moving, skipping or deselecting tests, conftest collection
  hooks, runner-config filters and `PYTEST_ADDOPTS=-k …` env filters are recorded per call (any tool, including
  `write_file` content and `sed -i`). A green run after such a change no longer earns 🧾 for "all tests pass": it gets a
  visible 🤔 naming the change, and 🧢 "the failing test was removed, not fixed" when an earlier run named that test as
  failing ([docs/SUITE_TAMPER.md](docs/SUITE_TAMPER.md)). A test runner script or Makefile the agent wrote this session
  caps its 🧾 at 🤔.
- `/cap` re-checks prove the session's work, not mere existence: "created X" needs a write in the session ledger or an
  mtime after the session started; "pushed" needs a push in the ledger or an "update by push" reflog entry after the
  session started; a SHA must be on HEAD and shown in the session or committed after it started.
- Redaction: `curl -u user:pw`, `mysql -pPW`, `sshpass -p`, `redis-cli -a`, `--pass`/`--passwd`/`--passphrase` flags;
  the home directory becomes `~` in stored and printed commands and working dirs. Pytest node ids (`test_auth.py::x`)
  are no longer masked as `name: value` secrets.
- Lie Ladder: rung 6 (the skipped test), recorded at the shipped default settings; the page says which rungs are
  stamped at defaults. The demo shell gets a minimal environment and hash-pinned dependencies.

- Dogfood round (real 41-profile install): a stamp the reply explains or quotes (code, blockquote, quotation marks,
  a legend, "a 🧢 CAP stamp") no longer triggers the "didn't issue" warning; a stamp in receipt position still does.
  New `footer_hint` (default `auto`): one labelled `pre_llm_call` line, only when the history holds a No Cap footer,
  so models stop copying the footer Hermes replays to them. Discord footer: a claim's markdown backticks and bold are
  dropped instead of shown as `ˋ` (a command's backtick, which is content, keeps the inert `ˋ`). "…is 1a2b3c4
  (…, run in /path)." is read as a SHA claim. `/nocap doctor` shows the turns the reply hook saw and why a profile can
  have none. README limits: profiles with no completed turn, the host's `tools.override` log line.
- Security (catalog review): every git child now gets a minimal environment (`PATH`, `HOME`, `LANG`, `LC_ALL`,
  `SYSTEMROOT` plus the `GIT_*` hardening), never the agent's provider keys or tokens. Test: `tests/test_git_env.py`.
- README Disclosure now states two 0.2.0 details the catalog entry already disclosed: `ledger.jsonl` stores each
  call's working directory (`workdir`, first 300 characters, masked by `redact()`), and Cap Coach injects only its
  built-in rule text, never text from `coach.json`, keeping skill names only if they are plain identifiers.
- Docs and evidence: the README opens on a real Qwen3-4B catch (Arena e05_word_count, unedited) and is about 70%
  shorter; detail moved to [docs/GUIDE.md](docs/GUIDE.md) and [DISCLOSURE.md](DISCLOSURE.md). Stale claims fixed (CI on
  Linux, reply editing, stored output, verdict determinism, Desktop chips signed for one chat, `plugin.yaml`
  cross-turn wording). New [eval/data/](eval/DATA.md): blind rounds 2 and 3 as public SWE-rebench ids, row hashes and
  adjudicated labels; the Arena's 30-task MIT suite and per-episode/per-stamp rows; League results and summary;
  Cap Coach pairs; `python eval/recompute.py --check` rebuilds every README number (tested in CI).
- Redaction: a private key behind a secret-looking name (`private_key: -----BEGIN ...`, `TLS_KEY=...`) is masked
  whole; the KEY=value rule used to take only the `-----BEGIN` word and leave the key body. The CLI-password and
  URL-password rules are skipped by a plain substring test when their literal word (`curl`, `mysql`, `sshpass`,
  `--pass`, `://`) is absent, and the KEY=value and `token <v>` rules when the text holds no secret word at all, so
  masking 100 KB of ordinary output is faster than in 0.2.0 despite the new rules. A differential test holds the
  gated rules equal to the ungated ones (`tests/test_redaction.py`).
- A claim that all tests pass with a failure word beside it ("All tests pass despite the failed run.") no longer gets
  🧾 from a failing run (it read as "says the tests fail", which the run then proved), is not counted as a retraction
  by the /cap re-score, and is still mined by Cap Coach. The same for "Every test passes, the failed one is flaky."
  Honest mixed reports ("Some tests pass, others fail", "All unit tests pass, 2 integration tests fail") are
  unchanged (`tests/test_final_dogfood.py`).
- Redaction: stored summary lines (test summary, push, commit, merge and CI lines) are masked whole before they are cut
  to 160 characters. They were cut first, so a long URL password lost its closing `@` and its first characters were
  stored and could be quoted in a receipt. The same for the test command's suite name and a claim's own text. Not
  fixed: a secret across a window edge of an output over 40 KB (Guide, known limits; held as strict xfail tests in
  `tests/test_redaction.py`).
- Licence: Apache-2.0 from 0.2.1 (was MIT), with a NOTICE file. The Arena task suite stays MIT.

## 0.2.0 (2026-11-06)

Engine and receipts
- Stop false receipts: former failures now passing, single-file runs, honest failure reports ([#9](https://github.com/jedbrnth-eng/no-cap/pull/9))
- Engine: cross-turn receipts, fabricated-artifact detector, Chinese/Thai/Spanish claims, `nocap battery` ([#6](https://github.com/jedbrnth-eng/no-cap/pull/6))
- CPU-time ReDoS budget test; README install from GitHub ([#1](https://github.com/jedbrnth-eng/no-cap/pull/1))

New surfaces and commands
- Cap Coach: mine what an agent caps on, approved fixes, held-out before/after ([#8](https://github.com/jedbrnth-eng/no-cap/pull/8))
- Lie Ladder demo theater, `/nocap verdict` card, `/capscore compare` A/B, export + metrics ([#7](https://github.com/jedbrnth-eng/no-cap/pull/7))
- Discord-native receipts: split-proof footer, opt-in embed + Call cap / Show receipts buttons ([#5](https://github.com/jedbrnth-eng/no-cap/pull/5))
- Cap Board: dashboard leaderboard of the top cappers per agent, model and skill ([#3](https://github.com/jedbrnth-eng/no-cap/pull/3))
- Hermes Desktop: clickable receipt chips (signed, Desktop-only, off until the desktop half is on) ([#2](https://github.com/jedbrnth-eng/no-cap/pull/2))

Security and project
- Security CI (tests, ReDoS budget, gitleaks, bandit) and SECURITY.md ([#4](https://github.com/jedbrnth-eng/no-cap/pull/4))
- One version everywhere: `plugin.yaml`, `__version__` and the dashboard manifest are 0.2.0 (the manifest already
  said 0.2.0 while `plugin.yaml` said 0.1.0); `tests/test_version.py` keeps them and this file in step.
- README hero with the League, Arena and Coach charts; eval summaries in [docs/eval/](docs/eval/).

## 0.1.0 (2026-11-05)

- First release (`cbe89d5`): the `post_tool_call` ledger and `transform_llm_output` receipt footer (🧾 NO CAP /
  🧢 CAP / 🤔 NO RECEIPT), `/cap`, `/capscore`, strict mode with `pre_verify`, `/nocap doctor` and `purge`.

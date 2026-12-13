# Contributing to murex

<!-- cspell:ignore maxprocesses pythonplatform -->

## Issues

Track work only in [GitHub Issues](https://github.com/joce/murex/issues).
Use the GitHub connector or `gh`. Preserve the [issue history](issue-history.md)
as a record of old IDs, links and closed work.

When asked to choose work, look for unassigned issues with no open blockers.
Weigh the value of the work and the priority (P0 highest, P4 backlog).
A parent groups issues. Only a blocking relationship marks a prerequisite.

```bash
gh issue list --state open --search "no:assignee" --limit 200 --json number,title,labels,blockedBy --jq '.[] | select(.blockedBy.nodes | all(.state != "OPEN")) | [.number,.title]'
gh issue view NUMBER --json body,parent,blockedBy,assignees,labels
gh issue view NUMBER --comments
```

Check which session or branch owns the work. Several agents can share the same
GitHub login. To claim an unassigned issue, run the following and verify the
result. A coordinator claims work once for the team.

```bash
gh issue edit NUMBER --add-assignee "@me"
gh issue view NUMBER --json assignees,blockedBy
```

For an owner-approved new issue, record type (bug, feature, task or epic),
priority and areas (fusain, huile, aquarelle or shared). Link GitHub sub-issues
and blockers. Keep reproductions, references, acceptance criteria and
measurements with the issue.

Fix anything the change breaks or leaves incomplete before it lands. This
includes each step of an epic. A follow-up ticket, changelog entry or README
caveat cannot take the place of that fix. Bring pre-existing problems and
independent improvements to the owner for a decision.

## Pull requests

Work on a branch. In the PR description, use `Closes #NUMBER` for a completed
issue so GitHub closes it on merge to the default branch. Use `Refs #NUMBER`
for partial work. The review bot runs on opening. Verify each finding and
check subsequent pushes yourself.

Group related changes when the checks are expensive. CI has taken about
12 minutes and a change to huile with image regeneration about an hour.
Once CI is green, squash-merge without asking. Preserve history with a merge
commit when bringing in a library, as for fusain and oilpaint. Publishing a
release still requires the owner's approval.

## Before pushing

Run from the repository root. The checks in [Makefile](../Makefile) and
[tox.ini](../tox.ini) cover both formatters, lint, types, tests with at least
80% coverage, and spelling. Use the commands below locally when `-n auto`
could exceed four workers or `.claude/` contains other checkouts.
The coverage environment forwards the arguments after `--` to pytest.

```bash
uv run black --check --diff --extend-exclude '(^|/)\.claude/' .
uv run ruff format --check --diff --extend-exclude .claude .
uv run ruff check --extend-exclude .claude .
uv run pyright
uv run tox -e coverage -- --maxprocesses=4 --cov-report=html
make spell-changed
```

If Make is unavailable, use `npm ci` in a fresh checkout to install the locked
spelling tools, then `npm run spell -- --exclude "**/.claude/**"` for a full
spelling check. The full check can surface unrelated findings. Report them
separately. Where the same worker limit is already met and there are no nested
checkouts, `make pre-push` runs the standard checks.

CI runs Pyright on Linux. To investigate a platform-specific type error,
compare with `uv run pyright --pythonplatform Linux` and report any difference.

The first test run compiles Numba kernels. Budget about a minute for huile
on a cold cache. Ruff limits function complexity to 13 except in
`murex/huile/_render.py` and huile's example paintings (see
[pyproject.toml](../pyproject.toml)).

For the installed wheel alone, use `uv run tox -e wheel`. The full matrix
(`make tox`) uses the available Python versions and automatic worker counts.
Run it locally only where it respects the four-worker limit.

### Images

Install Git LFS and its hooks (`git lfs install`) once per machine before
cloning. Follow [.gitattributes](../.gitattributes) for PNG (`.png`), JPEG
(`.jpg`) and binary references (`.pdf`, `.sli`, `.xls`, `.zip`).
The hooks upload new objects on push. Without LFS, a binary can stay in
ordinary Git history and every clone. Every distinct image revision also
uses LFS storage even after replacement. Byte-identical images add nothing.

Stage the intended files before running
`uv run pytest tests/test_repository.py` because it inspects the Git index.
CI has only pointers. Regenerate only the examples called for by the change.

## Coordinating agents

- Give each author a separate checkout branched from `origin/main`. Keep edits
  to the same files sequential. Match review depth to risk. A kernel rewrite
  calls for the strongest author and a deep review of each new mechanism.
  A narrow fix needs a focused author and one review. Knife changes usually
  share `_knife.py` and `_engine.py`. Pair one with work in another medium.
- The coordinator handles assignments, GitHub updates, edits to these rules,
  image commits, pushes, PRs and merges. For visual changes the author saves
  before, after and difference images in the task's scratch directory for the
  owner. The coordinator makes any relayed changes to these instructions.
- Give a fresh reviewer the diff and questions. Withhold the author's conclusions.
  The reviewer measures with independent scripts and labels each finding
  “introduced” or “pre-existing” and “must fix” or “acceptable as is”.
  Acceptance means correct as it stands. A pre-existing issue can instead be
  a suggestion for the owner. Return findings to the same author.
- For wet media, the author reports the full
  [invariant table](simulation-checks.md#wet-media). Reviewers run the same
  tool once and use independent probes for findings.
- For a fix using the existing mechanism, the coordinator reruns the reviewer's
  reproduction and applicable invariants. If the fix adds a mechanism, have it
  reviewed. Follow-up reviews cover the fix and its effects.
- Limit long measurements and full suites to two agents at once per machine.
  More have exhausted memory and killed test workers. Large arrays fill the
  disk. After merge, remove only the scratch data for that completed task.

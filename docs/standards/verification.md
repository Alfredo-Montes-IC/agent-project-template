# Verification commands

## Available now

Requires Git and Python 3.10+. From the repository root:

| Command | Purpose |
|---|---|
| `python3 scripts/bootstrap.py` | Install local hooks and synchronize managed skill copies |
| `python3 scripts/verify.py` | Run the complete portable repository verification suite |
| `python3 scripts/project_checks.py --staged` | Check exact staged context, skill copies and basic credential hygiene |
| `python3 scripts/sync_skills.py --check` | Detect skill mirror drift without writing |
| `python3 -m unittest discover -s tests -v` | Exercise branch routing, hooks, secret redaction and skill parity |
| `git diff --check` | Whitespace errors in edits |
| `python3 scripts/apply_rulesets.py --repo OWNER/REPOSITORY --check` | Verify effective GitHub protections with administration-capable gh authentication |

Windows alternatives: `py -3` or `python`. The existing `scripts/check-context.ps1` delegates to the same portable checker. CI runs Ubuntu checks plus a Windows compatibility job. The scanner checks a bounded set of credential patterns, not arbitrary secrets. Local Markdown links are checked; heading anchors and reference-style links are not.

CI also tests Python 3.10 and runs the pinned Gitleaks scanner on full fetched history and current files on pushes, PRs and a weekly schedule. The local regex scan is a fast preliminary check; neither scanner proves absence of secrets. See [dependency/scanner maintenance](../workflows/dependency-maintenance.md). Configure real application CI through [project CI](../workflows/project-ci.md) and verify new required check names exist before activating the updated rulesets.

## Add during project initialization

For each actual component, record setup, lint/format, type-check, unit/integration test, build, and local-run commands with working directory and prerequisites. Configure CI to run those checks. There is no application stack or application test suite in this template; do not invent npm/Python application commands or report application security certification.

For repeatable checks and E2E flows discovered by an agent, follow an **agent-once, deterministic-repeat** loop: have an independent verifier validate the outcome, persist the verified steps as a readable, auditable deterministic script or test so subsequent runs require zero model calls, detect breakage automatically via the saved check, and re-invoke an agent only to repair or regenerate (and independently re-verify) the script when the system changes.

## Checks for complex behavior

Select checks that match the change:

- **Business rules and algorithms:** Derive expected results from the accepted contract and independently check key edge cases. For example, compare an optimized ranking with a simple full sort on small fixtures, including ties, duplicates, and empty input. Use a fixed seed if generating cases.
- **Models and retrieval:** Compare candidates on the same versioned, sanitized cases with expected properties defined independently of the candidate output. Where meaningful, include a simple deterministic baseline. Track quality and constraint violations alongside latency and cost. Keep replayable assertions separate from live model evaluations and record which ran.
- **Background work:** Verify how accepted work moves through completion and failure, how retries stop, and what happens after duplicate delivery or a worker interruption. Use isolated fixtures and check the resulting stored state or side effects. For example, replay a job after a worker commits its change but before it acknowledges completion, and confirm the retry does not apply that change twice.

## Report evidence

Record command, working directory, result and limitations in each handoff. Report unavailable checks and pending server protections. Rerun checks after integration when parallel changes can affect each other.

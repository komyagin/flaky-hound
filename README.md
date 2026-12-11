# flaky-hound

Tell a flaky test from a broken one, from nothing but a history of reports.

Feed it the same suite's reports from several builds — JUnit XML or
`allure-results` — and it answers one question per test:

> is this test flaky, broken, regressed, getting slower, or actually fine?

That distinction is the whole product. A suite that goes red for twelve
different reasons gets treated as noise, so teams retry everything and stop
believing anything red. `flaky-hound` sorts the red into buckets you can act
on: *this one is broken, fix it*; *this one regressed at build #142, bisect
here*; *this one flips, quarantine it*; *this one is fine, ignore the tool*.

No model decides that. The classifier is deterministic rules over counts, and
it is measured against a labelled eval set in CI — see
[Evaluating it](#evaluating-it). An agent (OpenCode, Claude Code, an MCP client)
sits on top and explains a verdict with logs and diffs attached; it does not
make the call.

## Install

```sh
pip install flaky-hound          # when it is published
pipx install flaky-hound         # or as a tool
```

From a checkout:

```sh
pip install -e ".[dev]"
```

No runtime dependencies on purpose: the inputs are files you already have.

## Use

Reports go oldest first — the tool has no other way to know the order.

```sh
# JUnit XML, one file or one directory per build (surefire, pytest --junitxml, …)
flaky-hound junit build-1.xml build-2.xml build-3.xml

# Allure raw results, one directory per build, straight out of target/allure-results
flaky-hound allure run-1/allure-results run-2/allure-results run-3/allure-results

# Machine-readable, for a CI step or an agent
flaky-hound junit runs/*/ --format json

# Fail a pipeline when a category shows up
flaky-hound allure runs/*/ --fail-on flaky,regressed
```

Output is a Markdown table of everything that is *not* fine:

```
## Flaky hound — 12 build(s), 214 test(s)

flaky: 3 · regressed: 1

| test                          | verdict   | confidence | runs | fails | flake | switches | why                                    |
|-------------------------------|-----------|------------|------|-------|-------|----------|----------------------------------------|
| com.shop.CartTest#addsItem    | flaky     | high       | 12   | 4     | 0.364 | 4        | 4 pass/fail switch(es) over 12 runs    |
| com.shop.LoginTest#rejectsBad | regressed | medium     | 12   | 3     | 0.273 | 1        | passing before the last 3 runs, failing every run since |
```

`--all` lists the stable ones too, `--output report.md` writes to a file, and
`--min-samples`, `--min-switches`, `--min-failures`, `--regression-window` and
`--drift-ratio` are the knobs.

## What the labels mean

| label      | means                                                            |
|------------|------------------------------------------------------------------|
| `broken`   | never passed in any observed build — the test or the code is wrong |
| `regressed`| was passing, then failed every build since some point            |
| `flaky`    | passes and fails alternately, repeatedly                         |
| `degraded` | passes, but got materially slower                                |
| `stable`   | passes, nothing notable                                          |
| `unknown`  | too few observations to say anything                             |

Rules are checked in that order, so a test that flipped a lot and then stayed
red is `regressed`, not `flaky` — the useful answer is "bisect", not "retry".

Three defaults are worth knowing about, because they are the difference between
a report you read and a report you mute:

- **`min_samples=5`.** With fewer than five observed runs the tool says
  `unknown` instead of guessing. One flip on day one is exactly what a
  regression looks like too.
- **`min_failures=2`.** A single failure between passes is already two state
  switches, so counting switches alone would call every one-off blip a flake.
  Flakiness means the failure came back.
- **`min_duration_s=1.0`.** Duration drift only applies to tests that take real
  time; 50 ms → 120 ms is scheduling noise, not a ticket.

Every verdict carries the numbers it came from (`runs`, `fails`, `flake`,
`switches`, and a sentence in `why`), so you can disagree with a reason instead
of a vibe.

## Evaluating it

The eval set is the reason this is more than a script. `eval/cases/*.json` holds
labelled histories with the reason each one is labelled the way it is:

```json
{
  "id": "flaky-weekly",
  "expected": "flaky",
  "outcomes": "PPPPFPPPPFPPP",
  "why": "one failure every five builds is the flake that nobody believes is a flake"
}
```

`P` passed, `F` failed, `E` broken, `S` skipped, oldest first; optional
`durations` in seconds.

```console
$ flaky-hound eval
eval: 34/34 cases correct (100.0%)

  broken     4/4
  degraded   4/4
  flaky      9/9
  regressed  6/6
  stable     5/5
  unknown    6/6
```

CI runs it twice: as a pytest test (so a rule change that breaks a labelled
case goes red) and as a report step. When you disagree with a verdict, the fix
is a new case plus, if needed, a rule change — not a threshold nudged until the
noise goes away.

## Where it comes from

Written against two real suites: a TestNG/Allure teaching repository where the
same homework gets re-run across student branches, and a Playwright/Jest
application suite. Both produce exactly the reports this reads, and both had the
same problem: a red build that meant four different things depending on the day.

## Roadmap

- `flaky-hound mcp` — the same three operations as an MCP server, so an agent can
  answer "why is `CartTest` red?" by reading history itself. Read-only tools,
  compact JSON, no model inside the tool.
- `flaky-hound fetch` — pull JUnit/Allure artifacts out of GitHub Actions runs
  instead of pointing at local directories.
- Quarantine report: which tests are currently being excused, and what they have
  hidden this month.

## Development

```sh
pip install -e ".[dev]"
pytest              # includes the eval set as a test
ruff check src tests
flaky-hound eval    # the same eval set, as a report
```

## License

MIT — see [LICENSE](LICENSE).

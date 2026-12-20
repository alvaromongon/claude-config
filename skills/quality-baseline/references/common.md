# Cross-language baseline

The canonical definition of my engineering baseline. `~/.claude/CLAUDE.md` keeps only the rules
that apply in every session (conventions, TDD, test layout, language) and points here for the rest.
Every item is a default: a repo may override it in its `CLAUDE.md`/README, stating why.

## Structure and configuration
- **Official conventions** of the language/platform for code style, folder structure and naming
  (language references: `csharp.md`, `typescript.md`); the structure is documented in the README.
- **Editor/format config** (`.editorconfig`, the formatter's config) and **centralized
  build/dependency config** (e.g. `Directory.Build.props` + `Directory.Packages.props`, a single
  workspace manifest) with locked/pinned dependency restore.
- **Language**: code, identifiers and code comments in English; README and docs may use the
  project's language.

## Tests
- **Unit**: fast, isolated, mocks for collaborators. Folder/namespace mirrors source; one test
  class/file per unit; names `Method_Scenario_ExpectedResult` (or the language idiom).
- **Component**: run the service in-process, stub every external HTTP dependency (WireMock or
  equivalent). Never call real third-party APIs from tests.
- **Load**: k6 against the container with dependencies stubbed (WireMock with latency), via Docker
  Compose, in `tests/<Project>.LoadTests/`. The k6 **thresholds** are the SLO's *enforced* values (see [SLI and SLO](#sli-and-slo-in-readme)). `setup()`
  waits on the readiness endpoint (`/health/ready`) so the run measures steady state. Also assert
  downstream protection by counting requests received by the stub (`/__admin/requests/count`).
  For a batch job/CLI, run the job against stubs with a representative volume and assert duration
  per run and number of downstream calls instead of HTTP percentiles.
- **Test doubles**: hand-written fakes/stubs shared by several tests (e.g. a stub
  `HttpMessageHandler`) live in a `TestDoubles/` folder (namespace `<TestProject>.TestDoubles`) at
  the root of each test project, the only folder that does not mirror the source. Prefer a mocking
  library for one-off collaborators.
- TDD: failing test → minimal code → refactor; one PR per step.

## Runtime production practices
Cross-language baseline for the code itself, independent of CI gates:
- **Config validation**: parse and validate configuration/env vars at startup; fail fast with a
  clear error instead of failing lazily on first use.
- **Observability**: structured logging (not string concatenation) carrying a
  request/correlation id through the call chain; log levels used consistently (no `info` for
  errors or vice versa); no secrets/PII in logs.
- **Resilience on outbound calls**: explicit timeout, retry (bounded, with backoff) and circuit
  breaker/concurrency limit on every call to an external dependency — this is what the SLO's
  downstream-protection requirement is actually implemented with.
- **Input validation at boundaries**: parse and validate every external input (HTTP request,
  message payload, CLI arg) against a schema before using it; never trust `any`/untyped data past
  the boundary.
- **Health checks**: every long-running service exposes liveness (`/health/live`: the process
  responds) and readiness (`/health/ready`: dependencies reachable, warm-up done, e.g. cache
  primed). The load test's `setup()` waits on readiness.
- **Graceful shutdown**: on `SIGTERM`, stop accepting new work, drain in-flight requests/messages
  within a bounded timeout, close connections, then exit — so deploys and container restarts
  don't surface as errors.

## SLI and SLO (in README)
Every repo has them, adapted to the kind of project. Keep three things apart:
- **SLI** (indicator): what is measured and how, e.g. "p95 latency at 1000 req/s, k6 against the
  container with a stubbed dependency".
- **Measured value**: what the SLI gives today, from a stated run.
- **SLO** (objective): the target for that SLI. It may already be met, still be out of reach, or be
  the measured value by decision.

Indicators by kind of project:
- HTTP service: sustained load (req/s) + latency p95/p99 at that load + error rate + downstream
  protection (upstream calls bounded independent of traffic) + data freshness when caching.
- Batch job/CLI: duration per run at a stated volume + error rate + downstream protection (calls
  and rate towards each dependency bounded).

The README SLO section is a table, one row per SLI: *SLI | how it is measured | measured | objective
| status*. Status is one of:
- **Met**: measured value reaches the objective.
- **Aspirational**: the objective is not reached yet; state the gap and the plan (or the ADR that
  accepts it).
- **Baseline**: the objective is the measured value, by decision ("do not regress").
- **Insufficient data**: the sample is too small to say met or not (statistical SLIs, e.g. a
  confidence bound that still contains the threshold). State the minimum sample and when it is
  expected; the k6/test guard, if any, enforces only what is measurable.

State the reference environment. Treat the first numbers as a proposal and **calibrate**: run the
load test at several rates (e.g. 0.5×, 1×, 2×, 4× the proposal) on the reference runner, find the
saturation point and set the sustained objective well below it (≈ half), documenting the runs in
the README.

**k6 thresholds enforce what is true today**: the objective when status is *Met*, the measured
value (the regression guard) when it is *Aspirational* or *Baseline*, and nothing when the status
is *Insufficient data*. An aspirational objective is
documented in the README, never as a failing threshold. When the measured value improves, ratchet
the threshold up; when the objective is reached, change the status to *Met*.

Each objective cites the ADR that set it (or that accepted the calibration); when recalibration
moves a number, revisit that ADR.

## CI (GitHub Actions)
- Jobs: `changes` (dorny/paths-filter with `.github/path-filters.yml`) → build & test → docker.
- Gates: format check, build with warnings as errors + analyzers, locked restore, vulnerable
  dependency audit, tests with coverage (≥ 80% lines, fail below), coverage summary to
  `$GITHUB_STEP_SUMMARY`, upload results, container build + Trivy scan (CRITICAL/HIGH).
- **Lowered-bar guard** (`Lowered bar` job, on pull requests, required check): `build/lowered-bar.py`,
  copied from this skill's `scripts/lowered_bar.py` (Python 3.9+, stdlib only, one script for every
  language), diffs the branch against its merge base and fails on skipped or focused tests (a plain
  `[Fact]`/`[Theory]` switched to a custom attribute such as `[CiOnlyFact]` counts), deleted tests
  (more test declarations removed than added, custom `[XxxFact]` included, so moves and renames pass),
  coverage or load-test thresholds made looser or removed (SLO constants in test files such as
  `p95Ms`, `maxErrorRate` or `objective` included; package versions and lock files are not
  thresholds), and new suppressions outside test files (`#pragma warning disable`,
  `[SuppressMessage]`, `<NoWarn>`, `[ExcludeFromCodeCoverage]`, `eslint-disable`, `@ts-ignore`,
  `c8 ignore`…). The job checks out with `fetch-depth: 0` and passes
  `--base origin/${{ github.base_ref }}`. When the owner agrees the bar must move, a commit trailer
  `Lowered-bar: <reason>` accepts the findings (the check passes and lists them); agents never add
  it, and agent workflows leave a PR carrying it to the owner (`github-work-queue` escalates it).
- Separate CodeQL workflow (PR + push + weekly schedule). Dependabot for packages, actions, docker,
  each with `cooldown` (e.g. 7 days) so a just-published — possibly compromised — version isn't
  proposed immediately.
- Pin third-party actions by full commit SHA with the version in a comment
  (`uses: owner/action@<sha> # v1.2.3`): a tag can be moved to malicious code, a SHA cannot.
  Dependabot keeps SHA pins up to date. GitHub-owned actions (`actions/*`, `github/*`) may stay on
  major tags.
- Load-test workflow with `workflow_dispatch` (rate/duration inputs), report to run summary,
  artifacts uploaded. Run it on demand after relevant changes; a nightly schedule is optional per
  project (worth it for actively changing services).
- CodeQL also has `workflow_dispatch` to re-analyze the default branch on demand.
- OS matrix (`ubuntu-latest`, `windows-latest`, `macos-latest`, `fail-fast: false`) for the test job
  when the project claims cross-platform support; keep coverage/docker jobs on Linux.
- `permissions: contents: read` by default, `concurrency` with cancel-in-progress, timeouts.

## Pitfalls learned
- **Never use workflow-level `paths:` filters on workflows with required checks**: skipped workflows
  never report and PRs block forever. Use job-level `if:` from a `changes` job; skipped jobs count as passed.
- A matrix job skipped by its `if:` reports its check with the unexpanded name (`Tests (${{ matrix.os }})`),
  which never matches a required check: use one explicit job per OS for required checks.
- A job with `needs:` on a skipped job is skipped too: use `if: !failure() && !cancelled() && ...`.
- Default test-results directories differ between SDK versions: always pass an explicit results
  directory and unique per-project coverage file names.
- The k6 image runs non-root: create the results bind-mount dir with `install -d -m 777` on Linux.
- k6 skips the HTML dashboard export for very short runs.
- Many parallel TLS connections to third-party APIs can fail: bound outgoing concurrency.
- A test project with zero tests may fail the run (MTP exit code 8).
- CodeQL with a manual build analyzes source-generated code under `obj/` and `paths-ignore` does not
  apply: analyze with `upload: failure-only`, filter the SARIF (`advanced-security/filter-sarif`,
  `-**/obj/**`) and upload it with `codeql-action/upload-sarif`.

## Repository docs and Claude settings
- **README is the single entry point** — each topic lives in one document, which the others link — in this order (as in `templates/csharp/README.md`):
  *At a glance* (what it does, one-command run, SLO status (measured vs objective), quality summary with links), then
  requirements, how to run (with URLs), how to test (incl. load test), structure and conventions,
  design, SLO + calibration, assumptions, quality gates (local vs CI table), future enhancements,
  and a note on the AI-assisted development process.
- **Glossary**: every domain term the docs use (units, metrics, roles, states — e.g. "R",
  "silo", "SLI") is defined in `docs/glossary.md`, and linked from the README (*At a glance*) and
  on first use elsewhere. The glossary is self-contained: each entry says in full what the term
  means and links nothing outside the glossary — no ADR, spec or other doc. Specs, briefs, flow documents and generated reports link the term instead of
  redefining it; ADRs define it in place, because they are self-contained (`adr` skill), and that
  duplication is accepted. A new term is added in the same PR that introduces it. A small repo may keep it as a README section instead. Audit flag: a term used in
  the README or in a published report with no glossary entry. Learned on finance-agent, where the
  unit "R" was defined only inside one ADR and its owner couldn't read it in a PR summary.
- Repo `CLAUDE.md`: a table pointing to README sections + Claude-only rules (TDD, run the local
  gate before finishing, keep SLO table and k6 thresholds in sync) + the repo's **push/merge policy**
  (who may push which branches and whether agents may merge; omitted = ask before every push) +
  any overrides of the personal baseline, with the reason.
- **Decision log**: `docs/decisions/` with ADRs in MADR format and an index `README.md`, linked from
  the repo README (design section). ADRs record **architecture only** — decisions that survive
  changes to the spec and the code; design detail goes to the flow document. Brownfield audit:
  propose retroactive ADRs for the main past architecture decisions. Format and process: the `adr`
  skill. Audit flag: an ADR that records a rule or parameter that changes with the code — propose
  moving it to the flow document (and marking the ADR `Deprecated`, saying in its status line that
  the detail moved to the flow document, without a link; the flow document links the ADR).
- **Flow document**: `docs/flows.md` describes each main flow of the subsystem the repo implements,
  as it works today (template: `templates/csharp/docs/flows.md`). Per flow: what starts it, the
  steps through the modules (behaviour, not file paths), the state it reads and writes, how it
  fails, and links to the ADRs and closed specs that explain why. The flow document and the code
  are the source of truth for how the system works; the README's design section links it and
  doesn't duplicate it. A PR that changes a main flow updates it in the same PR, and code review
  checks it. Design: ADR 0005 in `claude-config`. Audit flags: no `docs/flows.md` linked from the
  README; a main entry point of the code with no flow describing it.
- **Decision ↔ check traceability**: an ADR's success measure names what proves it, and the proof
  names the ADR (ADRs link nothing outside the decision log). A technical promise (latency, throughput,
  error rate, coverage, a behaviour) is proved by an executable check — a k6 threshold, a named
  test, a CI gate — described in the ADR by what it checks, and naming the ADR in its name, a
  comment or its description. A business promise (cost, time-to-market, team
  autonomy) names its metric and source, or is declared an estimate with its assumption; don't
  invent a proxy check just to have one. Audit flags: accepted ADRs whose success measure has
  neither a check nor a named metric, SLO objectives with no originating ADR, an objective with no measured value, and an
  *Aspirational* row with no stated gap or plan.
- Repo `CLAUDE.md` says that designs are recorded as ADRs proposed via PR.
- Versioned `.claude/settings.json` `deny` for claude.ai connectors that code work doesn't use
  (`mcp__claude_ai_<Name>`: Claude Docs, Gmail, Google Drive, Google Sheets, Shopify — keep
  documentation connectors such as Microsoft Learn). It drops their tool names from every call:
  −3.2k tokens per first call, measured headless in the workflow sandbox (4 runs, 2026-11-22).
  Desktop sessions name connectors by account UUID, so the rule likely doesn't reach them; their
  server instructions stay either way ([#12](https://github.com/alvaromongon/claude-config/issues/12)).
- Versioned `.claude/settings.json`: `allow` build/test/format/coverage/local gate and read-only
  git (`status`, `diff`, `log`); `ask` for `git push` unless the repo's push policy allows it
  (e.g. repos running the autonomous GitHub workflow allow pushes to `issue-*` branches — set up by
  `github-workflow-setup`).

## Local gate
Versioned `.githooks/pre-push` running the same checks as CI (lowered-bar guard against
`origin/main`, locked restore, vulnerable dependencies, format, build, tests, coverage), enabled automatically (`git config core.hooksPath
.githooks` from the build/install step). CodeQL, the container scan and the load test stay CI-only.
A locked restore fails when a lock file is stale: update it deliberately (`dotnet restore
--force-evaluate`, `pnpm install`) and commit it.

## GitHub repository
- Rulesets need a public repo (or paid plan) for private repos.
- Ruleset on `~DEFAULT_BRANCH`: deletion, non_fast_forward, required_linear_history, pull_request
  (0 approvals for solo repos, thread resolution), required_status_checks (strict, GitHub Actions
  integration id 15368, `do_not_enforce_on_create: true`). Keep the JSON in `.github/rulesets/`.
- Enable secret scanning + push protection, Dependabot alerts and security updates.

## Docker
Multi-stage; restore layer from manifests/lock files first; minimal non-root runtime (e.g. chiseled
for .NET, distroless for Node); `.dockerignore` excluding tests, git and build outputs.

## Adopting the baseline in an existing repository
Start with an audit (present / missing / deviating), agree the plan, then change things; existing
files are merged into, never overwritten. A practical order, one commit (or PR, per the repo's
rules) per step:
1. **Audit first**: report the checklist; no changes yet.
2. **Record the current shape**: write retroactive ADRs for the main past decisions nobody wrote
   down, before changing them (`adr` skill › *Brownfield*).
3. **Formatting alone**: apply the formatter once in a commit of its own, apart from behaviour
   changes, so history stays readable.
4. **Gates without a red build**: when coverage starts below 80%, publish it with threshold 0 and
   raise it in the step that adds the missing tests; add each CI gate once the code already passes
   it. Language specifics: `csharp.md` › *Migrating an existing repo*.
5. **Repo docs**: restructure the existing README to the order above, keeping its content; add a
   short `CLAUDE.md` with the push policy and any baseline overrides (with the reason).
6. **Issue workflow** and **autonomy**: `github-workflow-setup` (it proposes the open backlog for
   approval); start supervised and widen autonomy once reviews and CI behave as expected.

# Classify the owner's messages

`scripts/owner_messages.py` answers "what do I spend my messages on?" for a window, so a change that
should cut owner decisions (issue #18) is chosen on counts, not on impressions. It reads the same
messages `session_metrics.py` reports as "human messages": what the owner typed in the main sessions
(not notifications, not subagents), inside `--since`/`--until`.

```bash
python3 ~/.claude/skills/session-metrics/scripts/owner_messages.py ~/.claude/projects/<project> \
  [more project folders, e.g. the worktrees] --since YYYY-MM-DD --until YYYY-MM-DD \
  --repo <owner>/<name>        # merged PRs from GitHub (gh), as session_metrics.py counts them
  # or --merged N              # without gh; --json for the raw result
```

Run it on the machine that holds the transcripts, once per recorded window of the repo. Nothing is
sent anywhere; it prints counts and the repeated request texts (which are the owner's own words, so
check them before pasting into a public issue).

## Categories (first match wins, in this order)

| Category | A message that… (case-insensitive, whole words, English or Spanish) |
|---|---|
| `r5_confirmation` | names `R5`, or confirms or accepts (`confirm…`, `acept…`, `accept…`) a discard (`descart…`, `discard…`) |
| `r1_decision` | names `R1`, or says `decid…` / `decis…` / `decision…`, `opción X` / `option X` (a letter or digit, also `(a)`), `acept…` / `accept…`, `suposición`, `prefiero` |
| `pivot` | says `pivot…`, `refine` again (`re-refine`), `replante…`, `cambio de plan` |
| `fix_request` | says `fix`, `arregl…` / `arrégl…`, `corrig…` / `corríg…`, `falla…`, `failing`, `failed`, `broken`, `rojo` |
| `merge_review` | says `merg…`, `fusion…`, `revis…`, `review…`, `aprueb…` / `aprob…`, `approv…`, `lgtm` |
| `other` | everything else (plan approvals such as "Sí al plan", new work, questions) |

Before matching, a message is reduced to what the owner typed: the `<system-reminder>` blocks the
app prepends (linked sessions, PR titles, which would otherwise match `review` or `fix`) and the
output of a shell command the owner ran (`<bash-stdout>`, `<bash-stderr>`) are dropped, and a slash
command is kept as its name and arguments. A message that fits two categories counts once, in the
first row above. The rules are keywords, not
understanding: expect some misfiles (a "review" of the *wording* of a decision lands in
`merge_review`), so read the `other` and a sample of each category before quoting a share, and fix
`RULES` in the script when a pattern keeps misfiling (add a test for it). Measured on finance-agent's
three recorded windows (247 messages, all read by hand, 2026-12-21): 90% filed correctly overall;
`r1_decision` 95%, `other` 95%, `r5_confirmation` 83%, `merge_review` 76% (`revis…` also catches
"check this"), `fix_request` 57% (`falla…`/`arregl…` also appear in design discussion).

## Repeated requests

Each message is reduced to its first 8 words, lower-cased, without URLs, numbers or `#`; a request of
at least 2 words that appears **≥ 3 times in ≥ 2 sessions** is listed as a candidate for a skill or a
rule (the owner asking the same thing across PRs). A repeat inside one session is not listed.

## Reading the result for issue #18

- `r5_confirmation` + `r1_decision` + `pivot` per merged PR is what options a and b of the issue
  would batch or remove.
- The conditional follow-up (a ticket for `github-implement` to take a failed CI run URL) applies
  when `fix_request` is **≥ 10%** of all owner messages. `fix_request` also catches non-CI fixes;
  read its messages to see how many are CI before opening that ticket.

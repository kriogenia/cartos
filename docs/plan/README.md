# Cartos: planning docs

Personal finance app built on top of a Bluecoins backup and the author's own spreadsheet (`sync/Dineros.xlsx`).
These docs are the context for humans and agents. Keep them current: every feature or decision lands here in the same change that implements it.

## Index
| Doc | Content |
|---|---|
| [00-vision-and-scope](00-vision-and-scope.md) | Goals, non-goals, confirmed decisions |
| [01-bluecoins-data-model](01-bluecoins-data-model.md) | How the `.fydb` backup is structured and quirks to normalize |
| [02-spreadsheet-analysis](02-spreadsheet-analysis.md) | What `Dineros.xlsx` calculates; the behaviour to reproduce |
| [03-bluecoins-recording-guide](03-bluecoins-recording-guide.md) | Recommended tags/labels/entries in Bluecoins so the app can compute more |
| [04-architecture](04-architecture.md) | Components, layers, data flow |
| [05-metrics-and-projections](05-metrics-and-projections.md) | Metric definitions, projections, loan math |
| [06-roadmap-milestones](06-roadmap-milestones.md) | M0..M9 with tasks and acceptance criteria |
| [07-repo-conventions](07-repo-conventions.md) | Commits, AGENTS.md, pre-commit, justfile, Docker |
| [08-open-questions](08-open-questions.md) | Items still to settle |
| [09-methodology-review](09-methodology-review.md) | Critical review of the spreadsheet's methods and resulting changes |
| [10-backlog](10-backlog.md) | Pending features that are documented but not started (insurances and the mortgage bonus) |

Decisions: [`../decisions/`](../decisions/). Feature notes: `../features/` (created as features land).

## Status board
| Milestone | Status |
|---|---|
| M0 Repo and tooling | done (awaiting commit) |
| M1 Bluecoins ingest | done (awaiting commit) |
| M2 Overview | done (awaiting commit) |
| M3 Fund performance | done (awaiting commit) |
| M4 Treasury | done (awaiting commit) |
| M5 Graphs | done (awaiting commit) |
| M6 Targets and projections | done (awaiting commit) |
| M7 Loans | done (awaiting commit) |
| M8 Allocation planner | done (awaiting commit); the reminders / due-soon view is still pending |
| Mortgage bonus (backlog) | done (awaiting commit); insurance renewals and rising premiums pending |
| M9 Drive sync and NAS | in progress: Drive source and app database backup done (awaiting commit); NAS doc, auth plan and PWA pending |

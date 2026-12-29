# NanoClaw Construction

Overlay for the house build: the site camera, and the construction payments sheet
tracked in [nanoclaw#1039](https://github.com/jbaruch/nanoclaw/issues/1039).

## Install

```sh
acr install github:jbaruch/nanoclaw-construction
acr realize
```

If your deployment cannot consume ACR yet, use the legacy Tessl fallback below. Ask the operator to migrate the deployment to ACR when supported.

```sh
tessl install jbaruch/nanoclaw-construction
```

Installation loads the skills and their rules.

`construction-site` answers «чо там как на стройке» from the camera frames on main's
read-only `construction-site` mount, and saves a digest each evening at 18:30 site time
for the morning brief. It reads frames only.

`construction-costs` turns a forwarded invoice or payment notice into a five-cell row
(date, purpose, payee, amount, method), shows it on a Да/Нет card and, after «Записать»,
appends it to the «Construction costs» sheet with `scripts/costs.py`, which refuses an
identical row and reads the written row back. It needs a Google Sheets connection on
main's OneCLI tier and `/workspace/group/construction-costs.json` with the `sheet_id`.
It never creates bank payments.

Install `requirements-dev.txt` and run `unittest-parallel -j 4 --level test -s tests` to reproduce the public CI suite.

## Dependency updates

[Renovate](renovate.json) is the only dependency update scanner. Its native
[pip requirements manager](https://docs.renovatebot.com/modules/manager/pip_requirements/)
covers [requirements-dev.txt](requirements-dev.txt), and its
[GitHub Actions manager](https://docs.renovatebot.com/modules/manager/github-actions/)
covers actions and reusable workflows in [.github/workflows](.github/workflows).

The update window is `before 6am on monday`. Updates use `chore(deps)` commits,
with at most five concurrent PRs and one group for minor, patch and digest updates.

See Renovate's [configuration validation documentation](https://docs.renovatebot.com/config-validation/)
for checking changes to [renovate.json](renovate.json).

## Rules

| Rule | Purpose |
| --- | --- |
| [nanoclaw-skill-root](rules/nanoclaw-skill-root.md) | Resolve fixed installed skill paths. |

## Skills

| Skill | Purpose |
| --- | --- |
| [construction-costs](skills/construction-costs/SKILL.md) | Turn a payment into a row, ask on a Да/Нет card, append it after «Записать». |
| [construction-site](skills/construction-site/SKILL.md) | Answer site questions from the camera frames and save the daily digest. |

## Review and Publication

The `.github/fleet-review-enabled` marker enrolls independent policy and code
quality review. To release, bump the version in both `.tessl-plugin/plugin.json`
and `agent-plugin.yaml` and update `CHANGELOG.md` in the PR. On merge to `main`,
the publish workflow sends that version to Tessl and ACR independently.
Only a change confined to `.github/pull_request_template.md` may keep the current version. The PR check compares the proposed merge with its base.

Publication does not establish native runtime acceptance. This package contains
no financial data or credentials.

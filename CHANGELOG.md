# Changelog

## 0.2.16 — 2027-01-01

- Schedule the site camera digest only in registered Main, where the morning brief reads it.

## 0.2.15 — 2026-12-30

- ci(publish): gate publication on ACR skill lint

## 0.2.14 — 2026-12-29

- chore(deps): update non-major dependencies (#23)

## 0.2.13 — 2026-12-29

- test(ci): audit construction tests and run four unittest workers

## 0.2.12 — 2026-12-29

- fix(skills): verify uncertain sheet writes before closing

## 0.2.11 — 2026-12-28

- ci(publish): publish Construction to ACR alongside Tessl (#24)

## 0.2.10 — 2026-12-24

- fix(construction-site): keep headless Chromium off the proxy (#22)

## 0.2.9 — 2026-11-30

- Upgrade CI to Python 3.15.2 (#21)

## 0.2.8 — 2026-11-30

- chore(deps): update non-major dependencies (#19)

## 0.2.7 — 2026-11-30

- chore(deps-dev): bump ruff from 0.17.4 to 0.17.6 (#18)

## 0.2.6 — 2026-11-30

- chore(deps): make Renovate the only dependency scanner (#14)

## 0.2.5 — 2026-11-15

- chore: refresh the Tessl-generated ignore block (#13)

## 0.2.2 — 2026-11-08

### Append approved payment rows directly (nanoclaw#1039)

The payment journal waited on a host proposal store, permanent append gates, a callback provider and a dedicated OneCLI identity, and was never turned on. `construction-costs` now shows the row on an ordinary Да/Нет card and, after «Записать», appends it with `scripts/costs.py` (duplicate check, readback). Removed the source-packet validators, the callback provider, both journal rules and the Node tooling they needed.

### Answer what is happening on site from the camera (#7, #8)

Add `construction-site`. It reports the camera's health, renders contact sheets and full-resolution crops of the frames, and saves a digest each evening for the morning brief. The model judges the images; a script does the counting and the rendering.

## 0.2.0 — 2026-11-01

### Add source-cited construction payment review (nanoclaw#1039)

Prepare complete forwarded text and sanitized Gmail label sources for model-cited payment rows. Require the native host's complete journal preview, duplicate warning and exact owner buttons before an append. Ship bounded source validators and the fixed private callback adapter; preserve uncertain writes without automatic replay. The matching producer renders Russian owner choices/statuses and keeps document contents out of shared diagnostics through sensitive financial-card delivery. Provider grants, overlay registration and genuine native append/readback acceptance remain separate deployment requirements.

## 0.1.0 — 2026-10-28

### Establish the construction boundary and central publication

Declare the construction provider boundary and managed host dependency. Enroll independent central reviews and source-bound Tessl publication through the reviewed coding-policy owner. Keep credentials and publication code in that owner, with data-only package exclusions and source-bound changelog stamping. This bootstrap contains no skills, financial data or provider operations. Runtime overlay registration, native provider readiness and owner-approved journal writes remain separate requirements of nanoclaw#1039.

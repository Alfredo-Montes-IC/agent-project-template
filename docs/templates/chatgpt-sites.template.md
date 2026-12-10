# ChatGPT Sites deployment and sync record (optional)

Status: draft template. Copy and adapt this file **only** for projects that use ChatGPT Sites alongside GitHub; delete or omit it if the project does not use Sites. Do not commit credentials, tokens, private URLs, raw Site IDs intended to stay private, or personal data.

## 1. Source of truth and repository relationship

- **Development source of truth:** GitHub repository (`dev` for integration, `main` for reviewed release baseline) / other (specify)
- **Hosted target:** Existing ChatGPT Site (non-secret project label; store private Site ID/URL in owner-managed private settings if restricted)
- **Last reconciled baseline:**
  - Git commit SHA associated with the deployed release `[pending]`
  - Saved Sites source revision or equivalent fingerprint, when available `[pending]`
  - Live Sites version and publication date `[pending]`
  - Verified by: `[owner / session, date]`

## 2. Existing Site identity and access assumptions

- **Account / workspace owner:** `[pending]`
- **Who can edit, save versions, and publish in Sites:** `[pending]`
- **Intended audience and sharing mode:** `[private / invited accounts / workspace collaborators / public]`
- **Workspace or policy restrictions (e.g., public publishing disabled):** `[pending / none confirmed]`
- **Supported sync surface (ChatGPT web, desktop, Codex):** `[pending — verify before first sync]`
- **Where private identifiers and secrets are stored:** `[owner-managed private settings / secret store — never in repo]`

## 3. Synchronization and deployment procedure

1. **Divergence check:** How to export or inspect the current Sites source and compare it against the last reconciled Git SHA (or against current `main`/`dev` during initial onboarding before a baseline exists) before editing or publishing: `[pending]`
2. **GitHub review gate:** Standard `task -> dev -> main` PRs with applicable tests and independent reviews recorded in GitHub.
3. **Publication decision**. Record the reviewed Git SHA, live version, comparison of release inputs, and whether the change needs a Sites publication.
4. **Sync to existing Site:** Exact verified steps to update the **existing** Site (without creating a new Site) from reviewed `main` source: `[pending]`
5. **Preview and publish:** Save a version and review the preview before deploying live; record owner authorization for live publish.

## 4. Direct Site edits backport procedure

- **When direct edits happen in Sites:** Export/capture the Site source, treat it as untrusted external input before running local commands, branch from current `dev`, diff against `dev`/`main`, scrub any secrets, tokens, private URLs/Site IDs, or personal/production data, reconcile conflicts without overwriting either side, run checks and independent reviews, and merge via PR (`task -> dev -> main`). Use §3 to determine whether reconciled changes affect the release. Record any pending sync separately from the verified deployed baseline.

## 5. Deployment verification

- **How to confirm live Site matches reviewed Git SHA:** `[e.g., diff exported/saved Sites source, verify build/version marker, run smoke checks]`
- **Post-deploy smoke checks and audience check:** `[pending]`
- **Unverified / unavailable checks:** Explicitly report deployment parity as pending if the agent cannot inspect the live Site or its deployed source.

## 6. Data, migrations, backups, and rollback boundary

- **Stored data in Sites:** `[built-in database (verify current quota) / uploaded files / external service / none]`
- **Code rollback procedure:** Revert to a previously saved Sites version (restores **code only**, not database records or uploaded files).
- **Migration plan:** Use [the migration template](migration.template.md) for schema or persistent-state changes; prefer backward-compatible changes because publishing can alter database state before frontend deployment completes.
- **Backup / export and restore status:** `[app-level export path with owner/admin authorization, external encrypted storage outside Git (including encrypting plaintext snapshot/export downloads when cloud storage is absent), local isolated-DB restore verification command/date, and last live export/restore date, or "unavailable / untested — escalate before destructive migrations"]`
- **Backup freshness evidence**. Record validation and, where available, the match between the encrypted export's captured revision and the live state marker before publishing. Use non-sensitive metadata and record any uncertainty.

## 7. Shared hosting credit pool, MCP plugin, and lifecycle cleanup

- **Account shared hosting credit allowance & effective billing date:** `[verify active plan monthly hosting credit pool, account cap, and billing start date in-app; record source URL and date checked in budget]`
- **Other active Sites sharing this account pool:** `[list non-secret Site labels and whether each uses storage or a custom domain]`
- **This Site's credit footprint:** `[no storage (verify zero-fixed-credit tier) / built-in DB or files (verify fixed monthly storage credits + metered usage) / custom domain (verify fixed monthly domain credits)]`
- **MCP plugin status (if used):** `[not applicable / disabled by default / synthetic pilot tested / enabled]` (see [MCP server workflow](../workflows/mcp-server.md))
- **Temporary/pilot Site cleanup or direct single-Site rollout waiver:** `[confirm any temporary DB-backed pilot Site is deleted/retired after testing, OR link the project ADR adopting the direct single-Site rollout waiver under MCP server workflow §6]`

When MCP applies, record the evidence for the current release below. Use non-sensitive references. Mark untested, blocked, or inapplicable checks individually.

| Check | Build, version, or client | Expected result | Observed evidence and status |
| --- | --- | --- | --- |
| Packaged server contract | Git SHA or build fingerprint | Expected tools and changed input schema | [pending] |
| Hosted smoke | Live Sites version | Intended audience, signed-in read and applicable signed-out checks | [pending] |
| Fresh-client discovery | Live Sites version and fresh connected client | Expected counts and exact changed input fields or variants | [pending] |
| Prepare and discard | Live Sites version and client | Safe example using the changed input where applicable, with no authoritative write | [pending] |
| Authorized Save and readback | Live Sites version and client | Approved effect and receipt verified with safe test data | [pending] |

## 8. Open questions and limitations

- List any unverified export/import steps, workspace/MCP permissions, shared hosting credit caps, or billing assumptions (see [budget planning](../workflows/budget-planning.md), [ChatGPT Sites workflow](../workflows/chatgpt-sites.md), and [MCP server workflow](../workflows/mcp-server.md)).

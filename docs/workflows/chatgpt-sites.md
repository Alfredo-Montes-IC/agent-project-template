# ChatGPT Sites workflow (optional)

Use this workflow **only** when a project hosts an application on ChatGPT Sites alongside a GitHub repository. Projects that do not use ChatGPT Sites skip this workflow and inherit no Sites-specific deployment steps. It preserves the solo-developer workflow and requires no second human reviewer or paid integration.

GitHub and ChatGPT Sites are **not automatically synchronized**. Treat synchronization between the repository and the hosted Site as an explicit, verified operation rather than an assumed side effect of merging a PR or editing in Sites.

## 1. Initialize and record the relationship

During [project customization](project-customization.md), confirm whether an existing ChatGPT Site and GitHub repository are involved. If they are, copy [the ChatGPT Sites template](../templates/chatgpt-sites.template.md) into the project's documentation (for example, `docs/architecture/chatgpt-sites.md` or `docs/deployment/chatgpt-sites.md`) and record verified facts:

- **Source of truth:** Designate GitHub as the development source of truth when the owner wants ongoing work tracked in Git, and record the branch/revision that represents the deployable baseline (normally `main`).
- **Existing Site identity:** Record a non-secret label or reference to the existing Site, its owner/workspace, and where private identifiers, URLs, or credentials live outside the repository. Keep project-specific Site IDs, tokens, private URLs, and personal data out of shared templates and committed source.
- **Access and audience assumptions:** Record who can edit, save versions, and publish to the existing Site, plus its intended audience/sharing setting (private/limited, invited accounts, workspace collaborators, or public publishing where permitted).
- **Synchronization responsibilities:** Record who performs sync and deployment, which ChatGPT/Codex surface is used, and the last reconciled Git commit SHA and Site version/date.

## 2. Check for divergence before editing or publishing

Before starting a change or synchronizing a reviewed release to Sites:

1. Compare the current source in the existing ChatGPT Site against the last reconciled GitHub revision (using an exported snapshot or the supported inspection method for the active ChatGPT/Codex surface). When no reconciled baseline exists yet (initial onboarding), compare the current Site source against current `main`/`dev` and establish an initial reconciled baseline before editing or publishing.
2. If changes exist in Sites that are not in GitHub, **do not overwrite the Site and do not discard GitHub work**. Preserve both versions and bring the Site changes into GitHub first (see §4) so conflicts are resolved in a reviewed branch.
3. If the current Sites source cannot be inspected or compared in the active environment, report divergence as **unverified/pending**, stop before overwriting the live Site, and ask the owner to provide or confirm the current Site state.

## 3. Normal GitHub-to-Sites change and deployment flow

1. Develop and review changes in GitHub using the normal [Git workflow](../standards/GIT_WORKFLOW.md) and [review workflow](adversarial-review.md): create a task branch from `dev`, run applicable tests and checks, obtain independent adversarial, code-standards, applicable specialist, and PR security reviews, merge by PR into `dev`, and promote by PR into `main`.
2. Verify the existing live release and check for divergence (§2).
3. **Decide whether to publish.** Compare the reviewed release against the last verified deployment. Check the inputs the project actually builds or serves, including build configuration, dependencies, assets, migrations, hosting bindings, runtime settings, and MCP tool definitions when applicable. If those inputs match the verified live deployment, record the GitHub promotion and keep the existing Sites version. Documentation or agent guidance can ship through GitHub alone when the build and Site do not consume it. If release inputs differ, follow the synchronization and authorization steps below. Record any comparison you could not verify.
4. Move the reviewed `main` source into the **existing** ChatGPT Site using the supported Sites workflow for the project's account/surface. Do not create a replacement Site as a shortcut: creating a new Site loses the existing Site's identity, URL, sharing/audience settings, and live database/file storage.
5. Where supported by ChatGPT Sites, **save a version and inspect the preview first** before deploying live. Deploy to the live Site only with owner authorization and confirmed prerequisites.
6. Verify the audience and sharing settings. Record the reviewed Git SHA, saved Sites source revision or equivalent fingerprint, live Sites version and date, and verification evidence.

## 4. Direct edits in ChatGPT Sites (backporting to GitHub)

Distinguish planned application changes developed in GitHub from direct edits made inside ChatGPT Sites (such as quick UI/prompt adjustments or collaborator edits in Sites):

1. Export or capture the current source from the existing Site without modifying `main` or `dev` directly.
2. Create a bounded task branch from current `dev` (for example, `chore/sync-sites-edits` or `fix/...`).
3. Treat exported Site snapshots as untrusted external input before running local build or test commands. Diff the exported Site source against current `dev`/`main` to separate intentional Site edits from generated artifacts, environment-specific bindings, or formatting noise, and scrub any secrets, tokens, private URLs/Site IDs, or personal/production data before staging or committing. Reconcile any conflicts with in-flight or merged GitHub changes rather than overwriting either side.
4. Run applicable project checks and required independent reviews, merge via PR into `dev`, and promote to `main`. Compare the reconciled release inputs against the live Site using §3. Record whether publication is needed. Update the deployed baseline only after verifying a live deployment.

## 5. Verify the deployed version and report unknowns

Merging to `main` or pasting/uploading files does not prove the live Site runs that revision. After deployment:

- Confirm the live Site reflects the intended reviewed Git commit using concrete project evidence (for example, comparing the saved/exported Sites source against the reviewed Git SHA, checking an application version/build marker when present, running agreed smoke checks against the live Site, and confirming audience/sharing permissions).
- Keep the GitHub SHA associated with the deployed source, the saved Sites source revision when available, and the live Sites version distinct. For a GitHub-only promotion, record the reviewed SHA, the comparison supporting that decision, and the version still live.
- If the active agent cannot access the live Site, inspect the saved Sites source, or run live smoke checks, explicitly report deployment parity as **unverified/pending** and state what the owner must check. Never claim the deployed version matches GitHub without evidence.

## 6. Database migrations, backups, rollback, and production data

Handle persistent data separately from source-code rollback, following [release and recovery](release-recovery.md), [data-migration](../../.agents/skills/data-migration/SKILL.md), and the [migration plan template](../templates/migration.template.md):

- **Code rollback does not roll back data:** Reverting or restoring a previous ChatGPT Sites version restores application source code, **not** database records or uploaded files.
- **Partial deploy effects:** Publishing changes to a Site can modify database schema or records before a new frontend version finishes going live; a failed or interrupted deploy may leave partial database changes in place.
- **No built-in full Site data migration/restore:** Official documentation does not provide a built-in automated backup-and-restore mechanism that moves a Site's database records and uploaded files together into a new Site, nor point-in-time database rollback exposed to end users.
- **Required practices:** Prefer additive, backward-compatible schema changes; verify whether the application implements its own export/backup path for critical data (any app-level export path must enforce owner/admin authorization and store exported production data outside the repository; when automated/cloud backup storage is unconfigured and an app exports a **plaintext snapshot/export**, such as a plaintext JSON download, require the owner to encrypt and store the export outside Git and delete any unencrypted download copy); verify backup/restore roundtrip compatibility locally against an isolated app/DB fixture (including invalidation of pending cross-table state such as MCP reviews) before publishing; and if backups or restoration are unavailable or untested, record that limitation explicitly and obtain owner authorization before risky migrations. Never claim a Sites code rollback reverses production data changes.
- **Check backup freshness.** When a rollout depends on a backup, verify the encrypted export can be opened and passes the project's validation. Where the application exposes a state revision or equivalent marker, compare the export's captured marker against the same live data store immediately before publication. Refresh the backup if the marker changed. Record the check time and result with non-sensitive metadata. If the application has no reliable marker, record how freshness was checked and any uncertainty.

## 7. Verified capabilities, limitations, and unresolved questions

- **Verified from official documentation (checked 2026-12-02):** ChatGPT Sites can be created and updated in ChatGPT/Codex, supports saving a version/preview before deploying updates to an existing Site, provides audience/sharing controls (private/limited, invited accounts, collaborators, and public publishing where workspace policy allows), supports hosting an MCP server/plugin (owner must republish to update the plugin; workspace admin permissions apply in Business/Enterprise), and includes built-in database support (documented as up to 10 GB per Site, subject to current plan and workspace limits) and file storage subject to workspace/account limits. Sources: [Creating and using ChatGPT Sites](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites), [Hosting a plugin with ChatGPT Sites](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites).
- **Known limitations:** No native automatic two-way sync between GitHub and ChatGPT Sites is assumed; no automated GitHub Actions deployment to ChatGPT Sites is configured; version rollback restores code only, not database or uploaded files; no built-in automated full DB+files backup/restore to a new Site is assumed.
- **Project-specific items to confirm before first deploy:** Exact export/import mechanics for the owner's ChatGPT/Codex surface, workspace/Enterprise sharing and MCP plugin permissions, whether an app-level data export exists, how live deployment parity will be verified, and the account's current shared monthly hosting credit allowance. Check [budget planning](budget-planning.md) for current Sites building, editing, hosting, and connected-service billing terms.

## 8. Shared hosting credit pool and lifecycle cost control

Running and hosting ChatGPT Sites are metered **separately** from building/editing (which uses Codex usage) and draw from a **single shared monthly hosting credit pool across every published Site on the account**:

- **Verify current plan allowances, rates, and effective billing dates in-app:** Per [Creating and using ChatGPT Sites](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites), promotional preview waivers, monthly plan credit pools, metered unit rates, and overage billing start dates vary by plan and billing timeline. Do not hardcode transient rates in reusable docs; check your active plan's exact allowance and billing start date in ChatGPT and record the verified source URL and date in your project's budget.
- **Qualitative cost drivers:** Sites without persistent storage avoid fixed monthly storage credit overhead, whereas attaching built-in database/file storage (even an empty database) or custom domains incurs fixed recurring monthly credits alongside metered traffic, database storage, and file storage usage.
- **Operational rules for shared credit pools:**
  1. **Inventory all Sites on the account** in [the budget record](../templates/budget.template.md) and [the Sites record](../templates/chatgpt-sites.template.md) so fixed monthly storage and custom-domain charges across multiple projects do not silently exhaust the shared pool.
  2. **Prefer storage-free Sites when persistence is unneeded:** Omit built-in DB/file storage for static pages or stateless utilities so fixed monthly storage overhead stays zero.
  3. **Retire temporary/pilot Sites promptly (or document a strict single-owner MCP waiver):** Whenever a separate synthetic pilot Site with storage is created (for example, to test migrations or [an MCP plugin](mcp-server.md#6-hosting-an-mcp-server-on-chatgpt-sites-optional)), delete or retire the pilot Site after verification completes so it does not consume fixed monthly hosting credits indefinitely. For MCP rollouts on strict single-owner Sites (`1` owner, `0` collaborators, public discovery off), projects may alternatively adopt a documented **direct single-Site rollout waiver** in their ADR under [MCP server workflow §6](mcp-server.md#6-hosting-an-mcp-server-on-chatgpt-sites-optional)—requiring local built-app/isolated-DB checks, a verified encrypted pre-rollout backup, sequenced live verification (including public-ingress `401`/spoofed-header checks and staging `Discard` before real commits), and immediate cancellation with multi-account pilot testing if sharing ever expands beyond `1` owner.

# MCP server workflow for agents (optional)

Use this workflow when a project exposes its own Model Context Protocol (MCP) server so AI agents (such as ChatGPT, Codex, Claude Code, or Antigravity) can inspect project data or draft actions. For *consuming* an existing external MCP server in a client, follow [agent integrations and permissions](../agents/integrations.md).

This guide is stack-agnostic across HTTP and stdio transports. Keep the MCP server disabled by default behind an explicit configuration flag until its trust boundaries, schemas, and tests pass independent review.

## 1. Design around the end-to-end agent workflow

- Add an MCP server only when agents need structured, repeatable tool calls beyond standard CLI, HTTP, or file workflows.
- **Map the full user workflow before freezing v1:** Even if capabilities roll out incrementally behind feature flags, avoid stopping at count-only hints or dead-end chat drafts that force users to re-enter payloads manually. Pair summaries with **actionable lookups** (so agents can reconcile external evidence against open/pending items) and design the **authorized execution or reconciliation path** upfront.
- **Return actionable, bounded lookup items:** Discovery and match tools should filter by bounded parameters (such as date range, status, or parent scope) and return structured candidate items (`id`, sanitized label, target date/window, scope, expected values, and variance/estimate markers—for example, currency or estimate flags)—not counts alone—so agents can handle schedule shifts or actual-vs-expected variances.
- **Start safely without blocking completion:** Stateless lookups and pure, non-persisting previews may advertise `readOnlyHint: true` and `destructiveHint: false`. Any preparation tool that persists a pending-review staging record mutates server state and **must** set `readOnlyHint: false` (`destructiveHint: false`), paired with a server-enforced confirmation handoff (§3) when the workflow creates, updates, or reconciles records.
- Document the MCP surface, alternatives, trust boundaries, and rollout plan in an ADR using [the ADR template](../templates/adr.template.md).

## 2. Enforce authentication, origin, and payload boundaries

Treat every MCP request, tool argument, and returned external text as untrusted input:

1. **Separate static discovery from authenticated operations:** If static capability/schema discovery (such as standard MCP `initialize` or unauthenticated `tools/list`) is exposed without reading user databases or secrets, ensure it returns zero private data. Enforce caller/owner identity server-side **before** any database or state read in `tools/call` (and in `tools/list`, `resources/read`, or `prompts/get` whenever private/dynamic data is returned).
2. **Never trust caller-supplied identity arguments:** On authenticated transports, derive principal/owner identity strictly from verified OAuth/JWT claims (validating signature, `exp`, `iss`, and `aud`), OS/process identity (for local stdio), or trusted gateway identity headers (where direct bypass is blocked and client-supplied identity headers are stripped)—never from tool arguments or model-supplied flags. Fail closed (e.g., `401`/`403`/`503` on HTTP) when identity or server auth configuration is missing, mismatched, or unconfigured.
3. **Validate `Origin` and `Host` on HTTP transports:** Reject foreign browser origins (`403`) with exact `scheme://host:port` allowlist matching and avoid `Access-Control-Allow-Origin: *` on private data. Permit a missing `Origin` header (while rejecting the literal `'null'` opaque origin and never accepting ambient browser cookies) only for verified server-to-server connectors or authenticated native CLI clients. Bind localhost HTTP servers to loopback and validate `Host` against DNS rebinding.
4. **Bound requests and validate schemas strictly:** On HTTP transports, enforce `Content-Type: application/json`, streaming byte limits (`413` on overflow), bounded JSON nesting depth, and strict envelope validation (rejecting or capping unsupported JSON-RPC batch arrays). Validate tool arguments with `additionalProperties: false` / allowlisted keys, bounded string lengths, regex/type checks, and control/format-character rejection.
5. **Prevent secret and PII leakage:** Never expose credentials, tokens, stack traces, raw database tables, or sensitive identifiers in tool responses or logs. Run the [security review skill](../../.agents/skills/security-review/SKILL.md) before opening or marking ready any MCP PR.

## 3. Keep humans in control of state changes without manual re-entry

- **Review-handoff pattern (recommended default for sensitive, financial, or destructive writes):** Instead of mutating authoritative state unverified from chat or leaving the user with a plain-text draft to re-type manually, use a prepare-then-confirm handoff:
  1. **Prepare safely outside authoritative tables:** Validate arguments against domain rules, resolve aliases/targets strictly (failing closed without persisting anything on validation or ambiguity errors), and detect potential duplicates plus open/pending targets eligible for 1:1 linkage. Persist short-lived pending-review records outside the authoritative domain store/tables (using an **additive schema migration** when deployed schemas already exist), enforcing per-owner active quotas/rate limits and TTL pruning of expired or consumed entries.
  2. **Bind a high-entropy opaque reference:** Generate a CSPRNG opaque reference bound to the canonical owner/principal identity (consistent across MCP and confirmation surfaces), canonical normalized command (create new or update/reconcile an existing target with explicit effective date and actual resolved values), expected optimistic-concurrency version/revision, short expiry, and server-generated idempotency key. For web UIs, build the review URL strictly from trusted server configuration (never untrusted `Host`/`X-Forwarded-Host` headers) with **only the opaque reference in the URL fragment (`#...`)**, keeping sensitive fields and tokens out of URLs, query strings, and logs. For stdio or CLI-only projects without a web UI, pair preparation with an equivalent out-of-band confirmation path (or direct confirmed writes below).
  3. **Authorize review fetch, prevent XSS, and allow discard:** Any endpoint loading pending review details for the UI must enforce owner authorization, expiry checks, and `Cache-Control: no-store`. Validate fragment references strictly, contextually escape all rendered untrusted fields (such as labels, notes, and hints), display the exact prepared action, target linkage, expected-vs-actual variance (e.g., actual vs. forecast currency), and duplicate hints, and allow the user to confirm or discard (via an authenticated same-origin `POST` transitioning `pending -> discarded` atomically) without manual re-entry.
  4. **Enforce evaluation order, atomicity, and 1:1 target linkage on commit:** On a same-origin authenticated `POST` (validating browser `Origin`), verify protections in strict order: (a) authenticated owner, `Origin`, and reference expiry; (b) prior idempotency receipt for that owner/reference (returning the original saved receipt, e.g., `repeated: true`, within expiry even after revision advances); (c) inside one atomic transaction, transition `pending -> committed`, enforce the expected version/revision (`409` on stale state), execute the authoritative write, and record the receipt. When reconciling a scheduled/pending item (such as marking a recurring bill paid), enforce a **1:1 link** atomically so the target drops out of open queues/projections and cannot be applied twice.
- **Tool annotations and model flags are metadata, not authorization:** Never treat `readOnlyHint`, `destructiveHint`, `idempotentHint`, or a model-supplied `confirmed: true` parameter as proof of user authorization. Client-side confirmation prompts alone do not prove payload integrity to the server unless the platform documents and provides a server-verifiable approval contract bound to that exact command and revision.
- **Direct confirmed write tools (when explicitly authorized):** Reserve direct state-changing MCP tools for low-risk/reversible operations or platforms providing server-verifiable owner confirmation, still enforcing strict payload validation, optimistic version/revision checks, and idempotency keys.

## 4. Bound disclosure and hosting/token costs

- **Bounded actionable outputs:** Cap returned collections (e.g., max items per call with an explicit truncation indicator such as `truncated: true`), include only the minimal fields needed to identify/disambiguate targets and review context, omit raw audit logs and noisy notes unless required, and keep tool responses concise so outputs do not bloat agent context windows or leak unnecessary records.
- **Cost awareness:** Estimate token, tool-call, and hosting overhead under [budget planning](budget-planning.md). Avoid chatty multi-step polling tools when a single bounded lookup/summary or deterministic script ("agent-once, repeat deterministically") works.

## 5. Verify before enabling

Test the MCP server locally with unit/integration tests covering:

- Disabled-by-default flag behavior (e.g., `404` on HTTP when off).
- Static discovery (`initialize` and unauthenticated `tools/list`, where exposed) performing zero store reads and leaking zero private data.
- Missing identity, unauthorized/non-owner principal, unconfigured auth/owner settings (fail closed, e.g., `401`/`403`/`503` on HTTP), and foreign or `'null'` `Origin` rejection on HTTP (without ambient-cookie auth bypasses).
- Oversized bodies (`413` on HTTP), malformed JSON, unknown arguments, out-of-range lookup windows, and sensitive-data rejection.
- Actionable lookup/match bounds (truncation flags, candidate fields, non-leakage of private notes/secrets), non-mutation of authoritative records during read/prepare calls, `readOnlyHint: false` on persisting `prepare_*` tools, fail-closed `prepare_*` errors, and per-owner pending-store quota/TTL cleanup.
- Review-handoff and write/reconciliation lifecycle (when writes are enabled):
  - Authorized pending-review load (`Cache-Control: no-store`, owner/expiry enforcement) and discard/cancel handling.
  - One-click commit (same-origin `POST`, rejecting foreign `Origin`) transitioning state atomically, advancing revision, and saving receipts.
  - Concurrent duplicate commit safety and exact idempotent retry returning the original receipt (e.g., `repeated: true`) after revision has advanced.
  - Stale version/revision conflict (e.g., `409`), missing/foreign owner (`401`/`403`), and forged, expired, or payload-modified references leaving state unchanged.
  - 1:1 target linkage (when target reconciliation applies) with explicit effective date and actual-vs-expected variance (for example, settled FX amounts), preventing duplicate application and removing completed targets from open queues/projections.
  - Additive schema migration compatibility on an existing database.

## 6. Hosting an MCP server on ChatGPT Sites (optional)

When hosting an MCP server inside a ChatGPT Site alongside [the ChatGPT Sites workflow](chatgpt-sites.md):

1. **Test in a separate synthetic pilot first:** If the live Site holds real data, deploy the MCP build to a temporary synthetic pilot Site with its own isolated database, the platform's MCP capability enabled in Site settings/hosting config (if applicable), and the runtime MCP feature flag enabled only on the pilot. Where Sites stateless plugin discovery (such as `server/discover`) is used, verify it returns static metadata only without database reads. Keep the live Site unchanged with the flag off until the pilot passes, and remember Sites version rollbacks restore code only, not schema or pending-review tables ([ChatGPT Sites workflow §6](chatgpt-sites.md#6-database-migrations-backups-rollback-and-production-data)).
2. **Keep write authority in the authenticated app unless platform verification is documented:** Do not treat ChatGPT client confirmation prompts alone as server-verifiable owner approval bound to a specific command/revision unless the official Sites documentation explicitly establishes that guarantee; keep sensitive commits behind the signed-in Site review handoff UI (§3).
3. **Republish and test end to end:** After adding or modifying MCP tools in a Site, the Site owner must **publish (or republish)** the Site for ChatGPT to create or update the associated plugin, then connect/install the plugin in ChatGPT and verify end-to-end lookup, preparation, review-handoff commit/reconciliation (when writes are enabled), and non-mutation failure paths with synthetic data.
4. **Separate Site and plugin permissions (Business / Enterprise):** Sharing a Site does not automatically share its plugin, and workspace admins may need to enable *Use plugins*, *Upload plugins*, and *Create plugins with MCPs* separately under workspace permissions. See [Hosting a plugin with ChatGPT Sites](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites).
5. **Retire the pilot Site after testing:** Remember that all Sites on an account share one monthly hosting credit pool and storage-backed Sites carry a fixed monthly credit overhead even when idle ([ChatGPT Sites workflow §8](chatgpt-sites.md#8-shared-hosting-credit-pool-and-lifecycle-cost-control)). Delete or retire temporary pilot Sites once verification is complete.

## References

- [MCP tool schemas and human review](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [MCP HTTP transport and Origin validation](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Hosting a plugin with ChatGPT Sites](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites)
- [Creating and using ChatGPT Sites](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites)

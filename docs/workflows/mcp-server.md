# MCP server workflow for agents (optional)

Use this workflow when a project exposes its own Model Context Protocol (MCP) server so AI agents (such as ChatGPT, Codex, Claude Code, or Antigravity) can inspect project data or draft actions. For *consuming* an existing external MCP server in a client, follow [agent integrations and permissions](../agents/integrations.md).

This guide is stack-agnostic across HTTP and stdio transports. Keep the MCP server disabled by default behind an explicit configuration flag until its trust boundaries, schemas, and tests pass independent review.

## 1. Decide whether an MCP server is needed

- Add an MCP server only when agents need structured, repeatable tool calls beyond standard CLI, HTTP, or file workflows.
- Start with the smallest tool surface: prefer **read-only** lookups, summaries, and **unsaved draft** tools (`readOnlyHint: true`, `destructiveHint: false`) before introducing state-changing write tools.
- Document the MCP surface, alternatives, trust boundaries, and rollout plan in an ADR using [the ADR template](../templates/adr.template.md).

## 2. Enforce authentication, origin, and payload boundaries

Treat every MCP request, tool argument, and returned external text as untrusted input:

1. **Separate static discovery from authenticated operations:** If static capability/schema discovery (such as standard MCP `initialize` or unauthenticated `tools/list`) is exposed without reading user databases or secrets, ensure it returns zero private data. Enforce caller/owner identity server-side **before** any database or state read in `tools/call` (and in `tools/list`, `resources/read`, or `prompts/get` whenever private/dynamic data is returned).
2. **Never trust caller-supplied identity arguments:** Derive principal/owner identity strictly from verified OAuth/JWT claims (validating signature, `exp`, `iss`, and `aud`) or trusted gateway identity headers (where direct bypass is blocked and client-supplied identity headers are stripped)—never from tool arguments or model-supplied flags. Fail closed (e.g., `401`/`403`/`503` on HTTP) when identity or server auth configuration is missing, mismatched, or unconfigured.
3. **Validate `Origin` and `Host` on HTTP transports:** Reject foreign browser origins (`403`) with exact `scheme://host:port` allowlist matching and avoid `Access-Control-Allow-Origin: *` on private data. Permit a missing `Origin` header (while rejecting the literal `'null'` opaque origin) only for verified server-to-server connectors or authenticated native CLI clients. Bind localhost HTTP servers to loopback and validate `Host` against DNS rebinding.
4. **Bound requests and validate schemas strictly:** On HTTP transports, enforce `Content-Type: application/json`, streaming byte limits (`413` on overflow), bounded JSON nesting depth, and strict envelope validation (rejecting or capping unsupported JSON-RPC batch arrays). Validate tool arguments with `additionalProperties: false` / allowlisted keys, bounded string lengths, regex/type checks, and control/format-character rejection.
5. **Prevent secret and PII leakage:** Never expose credentials, tokens, stack traces, raw database tables, or sensitive identifiers in tool responses or logs. Run the [security review skill](../../.agents/skills/security-review/SKILL.md) before merging any MCP server change.

## 3. Keep humans in control of state changes

- **Read/draft-first pattern:** For actions with financial, destructive, or external side effects, validate inputs against the domain rules and return a structured **unsaved draft** (with conflict/duplicate hints) for explicit user review in the application UI rather than mutating state directly from chat.
- **Tool annotations are metadata, not authorization:** Never treat `readOnlyHint`, `destructiveHint`, `idempotentHint`, or a model-supplied `confirmed: true` parameter as proof of user authorization.
- **Confirmed write tools (when authorized):** Bind writes to an authenticated, expiring, owner-bound confirmation reference tied to the exact normalized payload and current record revision; revalidate domain rules on commit and enforce idempotency keys so retries do not duplicate effects.

## 4. Bound disclosure and hosting/token costs

- **Bounded outputs:** Cap returned collections (e.g., max items per call with explicit `truncated` booleans), omit raw audit logs and noisy notes unless required, and return concise summaries so tool outputs do not bloat agent context windows or leak unnecessary records.
- **Cost awareness:** Estimate token, tool-call, and hosting overhead under [budget planning](budget-planning.md). Avoid chatty multi-step polling tools when a single bounded summary or deterministic script (`agent-once, repeat deterministically`) works.

## 5. Verify before enabling

Test the MCP server locally with unit/integration tests covering:
- Disabled-by-default flag behavior (e.g., `404` on HTTP when off).
- Static discovery (`initialize` and unauthenticated `tools/list`, where exposed) performing zero store reads and leaking zero private data.
- Missing identity, unauthorized/non-owner principal, unconfigured auth/owner settings (fail closed, e.g., `401`/`403`/`503` on HTTP), and foreign or `'null'` `Origin` rejection on HTTP.
- Oversized bodies (`413` on HTTP), malformed JSON, unknown arguments, and sensitive-data rejection.
- Read-only / draft non-mutation (database revision and records remain unchanged after `tools/call`).
- Bounded output limits and truncation flags.

## 6. Hosting an MCP server on ChatGPT Sites (optional)

When hosting an MCP server inside a ChatGPT Site alongside [the ChatGPT Sites workflow](chatgpt-sites.md):

1. **Test in a separate synthetic pilot first:** If the live Site holds real data, deploy the MCP build to a temporary synthetic pilot Site with its own isolated database, the platform's MCP capability enabled in Site settings/hosting config (if applicable), and the runtime MCP feature flag enabled only on the pilot. Where Sites stateless plugin discovery (such as `server/discover`) is used, verify it returns static metadata only without database reads. Keep the live Site unchanged with the flag off until the pilot passes.
2. **Republish to update the plugin:** After adding or modifying MCP tools in a Site, the Site owner must **publish (or republish)** the Site for ChatGPT to create or update the associated plugin, then connect/install the plugin in ChatGPT and verify end-to-end tool calls and non-mutation with synthetic data.
3. **Separate Site and plugin permissions (Business / Enterprise):** Sharing a Site does not automatically share its plugin, and workspace admins may need to enable *Use plugins*, *Upload plugins*, and *Create plugins with MCPs* separately under workspace permissions. See [Hosting a plugin with ChatGPT Sites](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites).
4. **Retire the pilot Site after testing:** Remember that all Sites on an account share one monthly hosting credit pool and storage-backed Sites carry a fixed monthly credit overhead even when idle ([ChatGPT Sites workflow §8](chatgpt-sites.md#8-shared-hosting-credit-pool-and-lifecycle-cost-control)). Delete or retire temporary pilot Sites once verification is complete.

## References

- [MCP tool schemas and human review](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [MCP HTTP transport and Origin validation](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Hosting a plugin with ChatGPT Sites](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites)
- [Creating and using ChatGPT Sites](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites)

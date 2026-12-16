---
{"schema":"wellmanifest.docs/document/v1","id":"apifit","kind":"information","version":3,"title":"apifit v1 compatibility profile","status":"draft","owner":"semcod/apifit","scope":"repository","created":"2026-12-16","updated":"2026-12-16","review_after":"2027-06-16","source_revision":"0da38c027f5405d15c329f3d3759426c1e7a6a88","affected_repositories":["semcod/apifit"],"evidence":["https://github.com/semcod/apifit/blob/c24bf9a98a34b23086932c364af15ef787a3e7d6/proto/tests/test_fit.py","https://github.com/semcod/koru/blob/d42ca808aff91838b93d3cf475e68d8b9843bd93/src/koruapi/semcod_protocol.py","https://github.com/wellmanifest/nl-api-llm/blob/35b9ae41d083fb5ae448a338fe5fd51e69bcba68/standard/nl_api_models.py","https://github.com/semcod/apifit/blob/0a85834add54dc951a09b743277745704a36a3db/proto/tests/test_prepare.py","https://github.com/wellmanifest/nl-api-llm/blob/8155cad1059fe3474e489fbd1e09fa1f60509368/schemas/api-registry.schema.json","https://github.com/semcod/apifit/blob/0da38c027f5405d15c329f3d3759426c1e7a6a88/proto/tests/test_ask.py"]}
---

# apifit v1 compatibility profile

<!-- docs:section purpose -->
## Purpose

Given two contracts and a JSON object, apifit prepares a request for the
receiving API. It can also translate the decoded reply back to the caller.
The contract matcher runs offline. The caller retains responsibility for authentication,
authorization, endpoint configuration, correlation IDs and dispatch.

<!-- docs:section scope -->
## Scope

This Semcod draft profiles [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.1.html),
[MCP tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools),
[WellManifest NL-API](https://github.com/wellmanifest/nl-api-llm) and
[JSON Schema 2020-12](https://json-schema.org/draft/2020-12/json-schema-validation).
The reference implementation validates one concrete message at a time.
Success applies only to the supplied values and contract revisions.

<!-- docs:section evidence -->
## Why a shared profile

Koru exposes 38 Semcod operations through one POST path. The path alone
cannot identify the tool. A Koru HTTP binding must agree on tool name,
operation ID and process URI. NL-API registries also use two spellings for
the MCP target. Independent parsers can disagree when both are present.
The conformance tests include both cases and an offline scenario lookup
fixture. The fixture is synthetic and requires no device.

<!-- docs:section content -->
## Conformance rules

1. Read a complete MCP tool list, the MCP entries in a
   `wellmanifest.api-registry/v1` document or an OpenAPI 3.1 document.
   Match the source name exactly. Accept identical `name` and `tool`
   values. Reject disagreement and duplicate identifiers.
2. In `adapt` mode match the operation ID or explicit `x-apifit-id`.
   Comparison uses Unicode case folding and ignores dots, underscores,
   spaces and hyphens. When neither side overrides its ID, an identical
   MCP name is also a fallback. Never guess based on a similar URL.
3. In `pipe` mode supply the first operation's decoded output as the
   payload. Match its output schema to a receiving input schema with the
   same explicit, versioned `x-apifit-message`, for example `readings/v1`.
   Reject missing or ambiguous matches. This mode is one-way.
4. Require read-only declarations at both ends. GET defaults to read.
   A query POST needs `x-apifit-read-only: true`. MCP requires a boolean
   `readOnlyHint` or registry `readOnly`. Conflicting effects block a match.
   Hints confer no authority. The caller may restrict `via` to one of
   `mcp`, `uri`, `http`. Default preference follows that order.
5. Check the incoming object against its schema. Recursively match declared
   properties by normalized name or `x-apifit-key`. Preserve JSON types,
   array order and false values. Require equal `format`, `x-apifit-unit`
   and message labels. Reject any lost or ambiguous field. Validate the
   translated object against the destination schema before encoding it.
6. Generate a JSON-RPC `tools/call` template, a `{uri,payload}` message
   or a relative HTTP request with an encoded path and query or JSON body.
   The Koru HTTP profile wraps the URI message at `/api/v1/dsl`.
   If a decoded success reply is supplied, reverse the schema direction
   and repeat validation. Never infer reply compatibility from input alone.
7. Emit `apifit/fit/v1` with `executed=false`, both operation names, the
   transport, request, field changes and response status. `contractsSha256`
   hashes the UTF-8 bytes of the source and target array serialized by
   Python JSON with sorted keys, compact separators and ASCII escaping.
   Recompute after changing either contract. The digest identifies inputs
   and provides no integrity guarantee against a malicious supplier.

## Automatic ingress

Use `@wire` as the source operation in adapt mode to identify an incoming
MCP JSON-RPC call or process URI message directly. Pass the entire envelope
in the payload argument. A call needs the JSON-RPC version, ID, method
`tools/call` and params with name and arguments. URI messages require both
`uri` and `payload`. Only exact registered identifiers are eligible.
Extra envelope fields are rejected. Keep transport metadata outside the
data object. To handle ordinary REST input, supply the operation ID and
decoded JSON object explicitly.

## Koru transport profile

Starting with apifit 0.2.0, pass a fresh, complete JSON response from Koru
`GET /api/v1/schema` directly as the source, target or both. This works
with the CLI, Python and MCP. Koru exposes the same route for multiple
operations. For `@wire`, the method, relative path and registered URI in
the body must all match. Here is a request for the local Regix description.

```json
{
  "method": "POST",
  "path": "/api/v1/dsl",
  "json": {"uri": "proc://semcod/regix", "payload": {"action": "describe"}}
}
```

Save the response as `schema.json` and the request above as `request.json`.
This command prepares an MCP call for `koru_semcod_regix`.

```bash
apifit fit schema.json schema.json @wire request.json --via mcp
```

Use the generated request as the next input with `--via uri` or `--via http`
to change transport again. No HTTP headers or credentials are accepted.
The caller supplies documents and decides whether to dispatch the result.

The four top-level keys are `api`, `mcp`, `rest` and `registry`. The profile
checks the Koru revision over API rows, registry expiry, per-operation
revision, read effect, owner, matching tool definitions, input schemas,
process URIs and DSL route. A stale snapshot requires a fresh schema.
Separate NL-API documents retain their existing behavior. The registry's
`available` flag concerns Dockuri enrollment. Local preparation grants
no execution rights, including when that flag is false. Matching revisions
check consistency only. Obtain the snapshot from a trusted source.

## Translate natural language to CLI arguments

Version 0.3.0 adds local Polish and English command previews. The CLI
prints a single POSIX command. Nothing is executed. No model or remote
service receives the prompt. Python callers can use `apifit.ask(prompt)`.

```bash
apifit ask "czy mam login do example.org?"
apifit ask "pokaż ostatnich 5 commitów" --json
apifit ask "show git status"
apifit ask "pokaż pliki"
apifit ask "gdzie jestem?"
apifit ask "sprawdź lockerless"
apifit ask "pokaż integracje koru"
apifit ask "show koru schema"
```

The first example returns `lockerless find example.org --vault-only`.
This previews a search of vault metadata. It cannot confirm whether an
account exists. No secret values or credentials are needed. Do not include
passwords or tokens in prompts. If run separately, the selected CLI uses
its own identity, access policy and network configuration.

Use `--json` for `apifit/ask/v1` with `operation`, `argv`, `shell` and
`executed=false`. Treat the shell string as display text. A host should
inspect the operation and argv, enforce authorization and ask for confirmation
before execution. Never use eval. Unknown or ambiguous prompts fail with
exit status 2. In shell mode the diagnostic goes to stderr and stdout is empty.
Use `-` for a single line from stdin. Prompts are limited to 512 printable
characters. Matching folds case and Polish accents and normalizes whitespace.
A trailing question mark is treated as punctuation.

### Embed the matcher in an existing ask interface

Use `apifit.ask(text, registry)` as a local library function. A successful
preview contains `operation`, `argv` and `executed=false`. Dispatch the
operation ID through the host's typed query builder. Keep the executable
and the argument pattern on a local allowlist. Never evaluate `shell`.
Check negation first. Treat explicit DSL as native input, and keep
authorization and confirmation in the host. A miss can go to the
domain parser. A conflicting decision is unsuitable for dispatch.

For a small read-only palette, project just the supported endpoints into
`wellmanifest.api-registry/v1`. Use `services[].name` and `protocol`,
`nlIntents[].lang` and `phrases`, an explicit boolean `readOnly`, and an
unambiguous CLI template. Convert older `locale/examples` at the producer
boundary. Schema validation alone does not detect contradictory extension
fields. In 0.4.1 the CLI compiler accepts only `pure` and `read` when
`effects` is present and rejects requests for confirmation. A trailing
question mark is optional in both the phrase and the query. A scored
System One reply with a provider error is rejected for data preparation.

Simple CLI profiles no longer load the JSON Schema validator at startup.
Schema checks still apply to API fitting and Koru snapshots. Use the private
distribution from an approved wheel source for pilots. Avoid an untrusted
public package with a matching name.

### Add a trusted CLI profile

A local registry replaces the built-ins for one request. The example uses
the [NL-API registry](https://github.com/wellmanifest/nl-api-llm) schema.

```bash
apifit ask "pokaż historię pliku Moje notatki.md" --registry proto/examples/commands.json
```

The result is `git log --oneline -- 'Moje notatki.md'`. Each endpoint needs
a unique ID, `protocol=cli`, `readOnly=true`, `cli.commandTemplate` and
`nlIntents[].phrases`. An optional binary must agree with the first word.
Use a fixed executable and static options. Each `{name}` occupies one whole
word in the phrase and one whole argument in the template. The last phrase
slot may capture multiple words. Slots require matching parameters with
location `arg` or `flag` and type string, unsigned integer or boolean.
An enum can further restrict values. Only use trusted, reviewed profiles.
The declarations cannot prove a binary's behavior. Never use a template that
passes user data to an interpreter, evaluates code or performs mutations.

A fresh Koru schema also works. This example calls Koru to export the
schema and passes it to apifit. Only registered description phrases are
accepted. The resulting command remains a preview.

```bash
KORU_ACTIVITY_LOG=0 koru api invoke semcod --method schema | apifit ask "opisz regix" --registry -
```

Start `apifit mcp --commands` to expose `apifit_ask` alongside `apifit_match`.
The optional tool accepts a prompt only and uses the built-ins. MCP callers
cannot supply a local file path or a command template.

## Choose a data preparation operation

Version 0.4.0 adds `apifit prepare`. Supply a short instruction and a file or
pipe UTF-8 bytes to stdin. With no `--from`, the input must be JSON.

```bash
apifit prepare --list
printf 'name,code\nAla,001\n' | apifit prepare --from csv "Zamień CSV na JSON"
printf '{"id":7}\n' | apifit prepare --operation wrap
```

Local `d1:2b` selects one of `json`, `jsonl`, `csv`, `describe`, `wrap`,
`flatten` or refuses. Only the instruction, input format and compatible choices
go to the loopback System One endpoint. Keep secrets out of instructions.
Use `--operation` to skip model selection entirely. The existing `fit`, `ask`
and MCP tools do not call the model. See the [catalog and evaluation](../analysis/d1-prepare.md).

## Run the example

From a checkout with Python 3.11 or newer run

```bash
python -m pip install '.[test]'
python -m pytest -q
apifit fit proto/examples/client.json proto/examples/service.json lookupScenario proto/examples/request.json --reply proto/examples/reply.json
```

The expected request is `GET /scenarios/A%20B?include_steps=false`.
The reply uses `scenarioId` and `displayName`. Omitting `--reply` yields
`responseStatus=unchecked`. Pass `-` for one input on stdin. The CLI
returns 0 on success or 2 for a rejected message with `apifit/error/v1`.

Python applications can use `apifit.fit(source, target, operation, payload,
via=None, reply=None, mode="adapt")` and catch `apifit.Incompatible`.
Install the `mcp` extra and start `apifit mcp` to expose `apifit_match`
over stdio. The tool accepts inline JSON documents and returns the same
success object, with MCP tool errors on failure.

<!-- docs:section limitations -->
## Limitations

Use trusted contracts and non-secret payloads. Output contains translated
values. HTTP supports scalar path and query parameters or a JSON body,
one explicit successful response and local acyclic component references.
A submitted document must fit this subset. The implementation skips
non-MCP registry rows. It does not resolve network references, migrate units,
transfer credentials, infer business equivalence or send a request.
Clients must replace the sample JSON-RPC ID before multiplexing requests.

<!-- docs:section next_actions -->
## Extending the profile

Add positive and negative fixtures for each new binding. Verify both
directions, ambiguity, effects, serialization and changed constraints.
Use a new major identifier when changing existing field meanings.

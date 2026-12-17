---
{"schema":"wellmanifest.docs/document/v1","id":"scoped-routing","kind":"information","version":2,"title":"Prepare read requests with Scope and URLNI","status":"draft","owner":"semcod/apifit","scope":"repository","created":"2026-12-17","updated":"2026-12-17","review_after":"2027-06-17","source_revision":"88bd0f627f56018442621585facc523b1320f656","affected_repositories":["semcod/apifit"],"evidence":["https://github.com/wellmanifest/urlni/blob/092b568adb66006020d0fd90df5c04935993d761/models/address.schema.json","https://github.com/tellmesh/tellmesh-com/blob/df8ec37dc5527ebc38818611133f3a82fdb53202/public/gw/agent/tellmesh_node_agent.py","https://github.com/lockerless/lockerless-com/blob/8c9b1ddcd7f95d6deaead43df277fabb42aa4b50/app/contract/lockerless.api.json","https://github.com/cotutorial/api/blob/f0d868cfbc86819ced6ca423ae737e6ec528fe42/openapi/openapi.json","https://github.com/semcod/apifit/issues/12","https://github.com/semcod/apifit/pull/13"]}
---

# Prepare read requests with Scope and URLNI

<!-- docs:section purpose -->
## Proposal and implementation

Keep the operation's identity stable across transports. Use a host-owned
registry to join a WellManifest Scope and URLNI address with the native
contracts and typed arguments of the operation. ApiFit resolves the address
and prepares a request. The service or harness checks caller authority and
executes the selected binding.

<!-- docs:section scope -->
## Pilot

The [example registry](../../proto/examples/scoped-discovery.json) declares
read operations for three providers with an illustrative project scope and
resource names. For an enrolled project, populate the address from its
verified authority and service bindings.

| Service | Operation | Declared transports |
| --- | --- | --- |
| TellMesh | Models on the named node | Process URI and node-agent CLI |
| Lockerless | List accessible secret metadata | HTTP, stdio MCP, process URI and CLI |
| Cotutorial | Federated API catalog | HTTP, remote MCP and terminal command |

<!-- docs:section content -->
## Usage

```bash
registry=proto/examples/scoped-discovery.json
jq '.operations[0].address' "$registry" | apifit route "$registry" - --via cli
```

Pass a third file for typed arguments. Choose `http`, `mcp`, `uri` or `cli`
explicitly. Run `apifit mcp --scoped-routing` to prepare the same request
through `apifit_route`.

The registry carries the address, effect, logical input schema and declared
bindings. HTTP and MCP bindings carry the native contract projection and its
operation name. For providers that omit MCP read hints the reviewed projection
must record read intent from the service contract or implementation. CLI
bindings use fixed executables and typed argument positions. Each registry
revision should be reviewed and supplied by the host.

The resolver checks the exact scope, URN, process URI and origin. It rejects
duplicate entries, mismatched origins, writes, invalid arguments and missing
transports. It returns an HTTP origin and request, an MCP endpoint or stdio
launcher and message, a process URI and payload, or a CLI argument vector
with a quoted preview. Every result carries `executed: false` and the registry
SHA-256.

<!-- docs:section evidence -->
## Verification

`python -m pytest -q -p no:cacheprovider` covers the example and verifies exact
address selection, request projection and rejection paths. All three example
addresses passed the URLNI reference validator.

Cotutorial executed three read probes in
`run_apifit-scoped-discovery_f1050d85`. The probes read the model catalog from
the local TellMesh node and the public Lockerless and Cotutorial catalogs.
Receipt SHA-256 `3bd8daf09d20c324e03b2fd6755a95cfeb2c9f98edc2e38fa7ed01163b0e31c2`.
The live Cotutorial MCP catalog call succeeded. Lockerless stdio tool discovery
matched its live HTTP contract. The opt-in ApiFit MCP tool returned the same
request as the direct Python call.

Cotutorial executed the existing service contract tests in
`run_apifit-scoped-authorization_d57580da`. The TellMesh procedure grant
test used a loopback gateway. Lockerless validated an in-memory operation
lease against a scoped policy. Cotutorial tested UriBus and Lockerless with
local HTTP fixtures. All three probes passed.
Receipt SHA-256 `35d7e9972dfdad5eb9309208470638003942e86bd1af12058bbfc7a2f7488465`.

<!-- docs:section limitations -->
## Rollout

The pilot covers request preparation and catalog reads. Action authorization,
the remote TellMesh procedure grant and Lockerless credential leases retain
their native service workflow. The production grant and lease path requires
its own end-to-end verification with a verified project binding. The fixture
only declares the transports covered by each example. Roll back by removing
the scoped command and example from the caller profile.

<!-- docs:section next_actions -->
## Evidence handoff

Track cross-repository rollout evidence in
[subactor/docs issue 257](https://github.com/subactor/docs/issues/257).

# Adapt UriBus operation contracts

Use the authenticated URTLog view at `proc://uribus/registry/poa` with
`{"view":"apifit"}` as its arguments. Save the successful UriBus response
or the response's `result` object as JSON. Request a fresh catalog without
an idempotency key before preparing an operation. The host resolves the
caller's permissions and the installed binding when it publishes each entry.

```sh
apifit fit catalog.json catalog.json 'oqllm/proxy:proc://heyasa/status/inspect/v1' arguments.json --via uribus
```

Use the operation ID from your catalog. ApiFit checks the publisher revision,
the exact URI, the digest, the expiry, both schemas and the read effect before
preparing an argument map. The original source may also be a supported API
contract whose exact URI or declared operation ID matches the UriBus target.
The output contains the URI, mapped arguments, `plan_only: true`, and the
target revision, expiry, version, required permissions and catalog digest.
Field adaptation works on JSON objects. The catalog can also describe scalar
outputs for consumers that need their types.

The CLI, Python `fit` function and `apifit_match` MCP tool use the same local
validation. Fetch the catalog through the trusted local API before handing it
to ApiFit. The SHA-256 digest checks content integrity. The caller still needs
a current authenticated session, and UriBus applies its authorization again
if a caller submits a generated plan. ApiFit returns `executed: false`.

## Verification

The local ApiFit suite passed 174 tests. A separate fixture captured an envelope
through the UriBus facade on merged URTLog `4f2755e`. ApiFit validated that
envelope and prepared a read plan carrying its digest and version. The
fixture used a synthetic catalog publisher and local state.

# Secured BaSyx Python Server Stack

This example runs the BaSyx Python repository, registry and discovery servers together with the BaSyx AAS Web UI
behind the access-control layer described in the [overview](../../README.md).

## Components

- `envoy`: public gateway on http://localhost:10000.
- `repository`, `registry`, `discovery`: the published, unmodified BaSyx Python server images.
- `aas-web-ui`: BaSyx AAS Web UI, served under http://localhost:10000/ui.
- `keycloak`: demo identity provider on http://localhost:8080.
- `opa-envoy`: OPA, asked by Envoy for every request and by the response filter for every `GET` response.
- `response-filter`: between Envoy and the servers for `GET` requests; removes what the caller may not see
  ([details](../../filter_server/README.md)). Built from `../../filter_server`.
- `config-renderer`: fills the values of `.env` into `envoy.yaml.tmpl` and `basyx-infra.yml.tmpl`, then exits.

The Web UI is not the authorization authority. It uses the same Keycloak issuer only so that browsers can obtain a
token and send it to Envoy. The access decision is made by OPA.

## Run

```bash
docker compose up
```

Then open http://localhost:10000/ui and log in with one of the demo users. `docker compose down -v` resets the stack
to the example data. The Envoy admin interface is on http://localhost:8001 (only from this machine); OPA has no
published ports.

| User | Password | Role |
|------|----------|------|
| `viewer` | `viewer` | `viewer` |
| `editor` | `editor` | `editor` |
| `admin` | `admin` | `admin` |

## Configuration

Everything is set in [`.env`](.env): API version, public URLs and ports, Keycloak realm and client, the
addresses of the AAS servers behind the gateway, demo credentials and image versions. To protect other AAS servers,
e.g. BaSyx Java, point `REPOSITORY_HOST`/`REPOSITORY_PORT` etc. to them.

The UI is locked to the gateway with `ENDPOINT_CONFIG_AVAILABLE: "false"`, so users cannot bypass it by entering backend
URLs.

### Token optional or required

Whether a request to the AAS servers needs a token is set in the `rules` of the `jwt_authn` filter in
[`envoy.yaml.tmpl`](envoy.yaml.tmpl). Choose the variant that fits the access rules:

| Variant | Use when | Envoy configuration |
| --- | --- | --- |
| Token optional (default) | a rule grants rights to `ANONYMOUS` | `requires_any` with `provider_name: keycloak` and `allow_missing: {}` |
| Token required | no rule grants rights to `ANONYMOUS` | `provider_name: keycloak` only |

Token optional, as shipped:

```yaml
requires:
  requires_any:
    requirements:
      - provider_name: keycloak
      - allow_missing: {}
```

Envoy lets requests without a token through to OPA, and the access rules decide: rules for `ANONYMOUS` grant access,
everything else gets `401` with `WWW-Authenticate: Bearer` from OPA. Changing who may access without a token only
needs a change of the rules.

Token required:

```yaml
requires:
  provider_name: keycloak
```

Envoy itself answers requests without a token with `401` and `WWW-Authenticate: Bearer realm="<request URL>"`; they
never reach OPA, so rules for `ANONYMOUS` grant nothing to callers without a token (they still apply to callers with
one). Use this variant to reject such requests before they cost an authorization call, or as a second safeguard
against rules that grant `ANONYMOUS` more than intended.

In both variants a token that is sent must be valid, otherwise Envoy answers `401`. After a change, restart Envoy
(`docker compose up -d --force-recreate config-renderer envoy`). With the token required, the end-to-end tests that
access the example without a token fail by design (`test_anyone_reads_only_the_example_shell`,
`test_denied_request_without_token_asks_for_one`, `test_forged_claims_header_without_token_grants_nothing` and
`test_responses_that_need_filtering_are_only_sent_as_json`).

## Rules

The access rules are in [`policy_data/access_rules.json`](policy_data/access_rules.json), in the JSON serialization of
the AAS Access Rule Model (IDTA-01004). [`policy_data/data.json`](policy_data/data.json) holds the paths of the
servers; the policy itself is shared by all examples ([`policy.rego`](../../policy/policy.rego)).

- UI paths are public.
- `editor` and `admin` have the rights `READ`, `VIEW`, `CREATE`, `UPDATE` and `EXECUTE` on the whole API
  (`ROUTE` `*`).
- Only `admin` has `DELETE`.
- `viewer` has `READ` and `VIEW` only on the example shell `https://example.org/Test_AssetAdministrationShell` and two of
  its submodels, `Identification` and `Test_Submodel`, but not `BillOfMaterial`: as `IDENTIFIABLE` objects in the
  repository and discovery, and as `DESCRIPTOR` objects in the registry. Lists such as `GET /shells` or
  `GET /submodels` show the viewer only these, and the shell's submodel references no longer mention
  `BillOfMaterial`. Concept descriptions are not listed for the viewer (`403`).
- Without a token (`ANONYMOUS`), anyone may read the example shell, but none of its submodels. Every other request
  without a token gets `401`.
- The rules compare the token's `roles` claim, into which Keycloak writes the realm roles (a protocol mapper of the
  client in [`keycloak/realm.json`](keycloak/realm.json)).

## Example Data

`example_data/example_aas.json` is the SDK's full example (`basyx.aas.examples.data.example_aas.create_full_example()`)
serialized to JSON. The repository loads it on start-up; the identifiers in `policy_data/access_rules.json` refer to
it.

## Try it

The viewer can read the listed example shell:

```bash
TOKEN=$(curl -s -X POST http://localhost:8080/realms/basyx-secured-stack/protocol/openid-connect/token \
  -d grant_type=password -d client_id=basyx-web-ui -d username=viewer -d password=viewer \
  | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])")

curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:10000/repository/api/v3.1/shells/aHR0cHM6Ly9leGFtcGxlLm9yZy9UZXN0X0Fzc2V0QWRtaW5pc3RyYXRpb25TaGVsbA
```

The same in PowerShell:

```powershell
$token = (Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8080/realms/basyx-secured-stack/protocol/openid-connect/token" `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{
    grant_type = "password"
    client_id = "basyx-web-ui"
    username = "viewer"
    password = "viewer"
  }).access_token

Invoke-WebRequest `
  -Method Get `
  -Uri "http://localhost:10000/repository/api/v3.1/shells/aHR0cHM6Ly9leGFtcGxlLm9yZy9UZXN0X0Fzc2V0QWRtaW5pc3RyYXRpb25TaGVsbA" `
  -Headers @{ Authorization = "Bearer $token" } |
  ConvertTo-Json -Depth 50
```

These commands use the default values of `.env`.

## Tests

Rules of this example, no running stack needed:

```bash
docker run --rm -v "$PWD/../..:/ac:ro" openpolicyagent/opa:1.21.2-envoy-static test /ac/policy /ac/examples/basyx/policy_data -v
```

End-to-end tests against the running stack (Python 3.11+, no extra packages; endpoints are read from `.env`):

```bash
python -m unittest e2e_test -v
```

The end-to-end tests only read data or send requests that must be denied.

## Notes

- Do not publish the ports of the repository, registry or discovery servers in production.
- Replace demo users, passwords and client settings before real use.
- Use HTTPS for Envoy and Keycloak outside local development.

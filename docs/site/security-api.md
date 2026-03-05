# Security API Guide

This page documents FP security primitives for authentication, authorization, signatures, and transport security.

## Modules

- `fp.security.auth`
- `fp.security.authz`
- `fp.security.jwt_auth`
- `fp.security.ed25519`
- `fp.security.signatures`
- `fp.security.mtls`

## 1) Authentication

### Static token authenticator

```python
from fp.security.auth import StaticTokenAuthenticator

authn = StaticTokenAuthenticator(
    {
        "token-dev-1": "fp:agent:planner",
        "token-dev-2": "fp:human:reviewer",
    }
)

principal = authn.authenticate("Bearer token-dev-1")
assert principal and principal.principal_id == "fp:agent:planner"
```

### JWT HS256 authenticator

```python
from fp.security.jwt_auth import JWTAuthenticator, encode_hs256_jwt

secret = "local-shared-secret"
token = encode_hs256_jwt(
    {
        "sub": "fp:agent:planner",
        "type": "entity",
        "iss": "fp:issuer",
        "aud": "fp:runtime",
    },
    secret,
)

authn = JWTAuthenticator(secret=secret, issuer="fp:issuer", audience="fp:runtime")
principal = authn.authenticate(f"Bearer {token}")
assert principal and principal.principal_id == "fp:agent:planner"
```

## 2) Authorization (ACL)

```python
from fp.security.auth import Principal
from fp.security.authz import ACLAuthorizer

authz = ACLAuthorizer(
    acl={
        ("activity:start", "session:procurement"): {"fp:agent:planner"},
        ("settlement:create", "org:finance"): {"fp:agent:treasurer"},
    }
)

allowed = authz.authorize(
    Principal("fp:agent:planner"),
    action="activity:start",
    resource="session:procurement",
)
assert allowed
```

## 3) Signatures and Integrity

## HMAC-SHA256 helpers

```python
from fp.security.signatures import sign_hmac_sha256, verify_hmac_sha256

payload = b"fp-evidence"
secret = "hmac-secret"
sig = sign_hmac_sha256(payload, secret)
assert verify_hmac_sha256(payload, secret, sig)
```

## Ed25519 helpers

```python
from fp.security.ed25519 import generate_ed25519_keypair_pem, sign_ed25519, verify_ed25519

private_key, public_key = generate_ed25519_keypair_pem()
payload = b"fp-receipt"
sig = sign_ed25519(payload, private_key)
assert verify_ed25519(payload, sig, public_key)
```

Typical use in FP:

- server card signing for federation identity
- receipt signing for economic evidence

## 4) mTLS

```python
from fp.security.mtls import MTLSConfig, create_server_ssl_context, create_client_ssl_context

server_ctx = create_server_ssl_context(
    MTLSConfig(
        certfile="/path/server.crt",
        keyfile="/path/server.key",
        ca_certfile="/path/ca.crt",
        require_client_cert=True,
    )
)

client_ctx = create_client_ssl_context(
    ca_certfile="/path/ca.crt",
    certfile="/path/client.crt",
    keyfile="/path/client.key",
)
```

## Recommended Production Pattern

1. use mTLS for transport trust
2. use JWT for principal identity
3. apply ACL for coarse resource control
4. enforce policy hooks for business-level authorization
5. persist provenance for every allow/deny decision

## Common Failure Modes

- invalid JWT signature:
  - wrong shared secret
  - malformed token segments
- JWT claims rejected:
  - `iss`/`aud` mismatch
  - token expired (`exp`)
- Ed25519 verify returns false:
  - wrong public key for `key_ref`
  - payload canonicalization mismatch
- mTLS handshake fails:
  - missing client cert while `require_client_cert=True`
  - CA mismatch

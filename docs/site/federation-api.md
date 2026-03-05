# Federation API Guide

This guide shows how FP servers publish identity cards, get discovered, and call each other remotely.

## Core Components

- `FPServerCard`: signed, time-bounded server identity card
- `FPHTTPPublishedServer`: publishes JSON-RPC + well-known card endpoint
- `InMemoryDirectory` / `DirectoryService`: entity-to-card index
- `NetworkResolver`: entity_id -> server card -> remote client
- `RemoteFPClient`: JSON-RPC caller for remote FP runtime

## Minimal Federated Flow

```python
from fp.app import FPServer, make_default_entity
from fp.federation import InMemoryDirectory, NetworkResolver, fetch_server_card
from fp.protocol import EntityKind
from fp.transport import FPHTTPPublishedServer

seller = FPServer(server_entity_id="fp:system:seller")
seller.register_entity(make_default_entity("fp:agent:seller", EntityKind.AGENT))
seller.register_entity(make_default_entity("fp:agent:buyer", EntityKind.AGENT))
seller.register_operation("trade.quote", lambda payload: {"asset": payload["asset"], "price": 42.0})

directory = InMemoryDirectory()

with FPHTTPPublishedServer(seller, publish_entity_id="fp:agent:seller", host="127.0.0.1", port=0) as published:
    card = fetch_server_card(published.well_known_url)
    directory.publish(card)

    remote = NetworkResolver(directory).connect("fp:agent:seller")
    print(remote.ping())
    quote = remote.call("fp/activities.start", {
        "session_id": "...",
        "owner_entity_id": "fp:agent:seller",
        "initiator_entity_id": "fp:agent:buyer",
        "operation": "trade.quote",
        "input_payload": {"asset": "gpu-hour"},
    })
```

## Server Card Lifecycle

1. publish well-known card (`/.well-known/fp-server.json`)
2. fetch card via `fetch_server_card(well_known_url)`
3. verify signature (when using signed cards)
4. check card expiration (`expires_at`)
5. publish to directory
6. resolve by `entity_id` at call time

## Signed Cards

Use `fp.federation.card_signing` helpers:

- `sign_server_card(...)`
- `verify_server_card(...)`
- `ensure_not_expired(...)`

Why signed cards matter:

- identity claims are tamper-evident
- third parties can verify card authenticity
- stale cards can be rejected by TTL checks

## Directory Service Semantics

`DirectoryService` adds production features beyond in-memory directory:

- TTL enforcement
- ACL (`acl_publish`, `acl_read`)
- health status (`set_health`, `health`)
- heartbeat refresh (`heartbeat`)

Use `DirectoryService` when you need policy-aware federation behavior.

## Remote Calls and Reliability

`RemoteFPClient` uses HTTP JSON-RPC transport and supports:

- keep-alive sessions
- retry policies
- circuit breaker integration

Use these settings for internet-scale or cross-zone federation.

## Typical Federated Scenarios

- buyer/seller agent commerce
- cross-organization specialist routing
- service marketplace discovery by capability
- region-aware failover through card health status

## Troubleshooting

- `server card not found for entity`:
  - not published to directory
  - wrong `entity_id`
- `server card is expired`:
  - refresh card TTL via heartbeat or republish
- signature verification fails:
  - wrong `key_ref` mapping
  - invalid canonical payload or stale signature

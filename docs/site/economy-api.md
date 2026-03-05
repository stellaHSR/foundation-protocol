# Economy API Guide

This guide explains how to use FP economy APIs end-to-end:

1. record metering usage
2. issue verifiable receipts
3. create and confirm settlements
4. open disputes when needed

## Runtime API (FPServer)

Primary entry points on `FPServer`:

- `meter_record(...)`
- `receipts_issue(...)`
- `settlements_create(...)`
- `settlements_confirm(...)`
- `disputes_open(...)`
- `receipts_list(...)` / `settlements_list(...)` / `disputes_list(...)`

## End-to-End Flow

```python
from fp.app import FPServer, make_default_entity
from fp.protocol import EntityKind

server = FPServer()
server.register_entity(make_default_entity("fp:agent:buyer", EntityKind.AGENT))
server.register_entity(make_default_entity("fp:agent:seller", EntityKind.AGENT))

session = server.sessions_create(
    participants={"fp:agent:buyer", "fp:agent:seller"},
    roles={"fp:agent:buyer": {"consumer"}, "fp:agent:seller": {"provider"}},
    policy_ref="policy:procurement",
)

server.register_operation("service.provision", lambda _: {"state": "working"})
activity = server.activities_start(
    session_id=session.session_id,
    owner_entity_id="fp:agent:seller",
    initiator_entity_id="fp:agent:buyer",
    operation="service.provision",
    input_payload={"terms_ref": "terms://signed/v1"},
)
server.activities_complete(
    activity_id=activity.activity_id,
    result_ref="deliverable://svc/alpha",
    producer_entity_id="fp:agent:seller",
)

meter = server.meter_record(
    subject_ref=activity.activity_id,
    unit="call",
    quantity=1,
    metering_policy_ref="policy:metering",
)
receipt = server.receipts_issue(
    activity_id=activity.activity_id,
    provider_entity_id="fp:agent:seller",
    meter_records=[meter],
)
assert server.receipts.verify(receipt)

settlement = server.settlements_create(
    receipt_refs=[receipt.receipt_id],
    settlement_ref="payment://network/txn-001",
    amount=49.99,
    currency="USD",
    actor_entity_id="fp:agent:buyer",
)
confirmed = server.settlements_confirm(settlement.settlement_id)
print(confirmed.status.value)  # confirmed
```

## Data Shapes

### MeterRecord

- `meter_id`
- `subject_ref`
- `unit` (`token`, `ms`, `byte`, `call`, `custom`)
- `quantity` (must be `>= 0`)
- `metering_policy_ref`
- `metered_at`
- `metadata`

### Receipt

- `receipt_id`
- `activity_id`
- `provider_entity_id`
- `meter_records`
- `integrity_proof`
- `created_at`

`integrity_proof` format:

- `ed25519:{key_ref}:{base64url_signature}`
- `hmac-sha256:{hex_signature}`

### Settlement

- `settlement_id`
- `receipt_refs`
- `settlement_ref`
- `status` (`pending`, `confirmed`, `rejected`, `disputed`)
- `amount` / `currency`
- `created_at`

### Dispute

- `dispute_id`
- `target_ref`
- `reason_code`
- `claimant_entity_id`
- `evidence_refs`
- `status`
- `created_at`

## Policy Enforcement at Settlement

Settlement creation passes through `PRE_SETTLE` governance checks. If policy denies, the call raises an FP semantic error.

This is the recommended place to enforce:

- budget limits
- role-based permissions
- approval requirements

## JSON-RPC Availability

Current JSON-RPC handlers include listing endpoints:

- `fp/receipts.list`
- `fp/receipts.listPage`
- `fp/settlements.list`
- `fp/settlements.listPage`
- `fp/disputes.list`
- `fp/disputes.listPage`

If your service must expose create/confirm actions over network, add explicit method bindings in your app transport layer.

## Troubleshooting

- `FP_INVALID_ARGUMENT` on meter or settlement:
  - check `quantity >= 0`
  - check `receipt_refs` is non-empty
- receipt verification fails:
  - ensure correct public key map when using Ed25519
  - ensure signing mode matches verification expectation
- settlement denied:
  - inspect provenance records for policy decision reason

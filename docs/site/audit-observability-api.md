# Audit & Observability API Guide

This guide covers event streams, replay/ack semantics, provenance records, and audit bundle export.

## What You Get

- typed event timeline (`FPEvent`)
- resumable stream consumption (`stream`, `read`, `resubscribe`, `ack`)
- provenance trail for policy decisions
- one-shot audit export bundle for compliance/reporting

## Event Streaming Flow

```python
stream = server.events_stream(session_id=session_id)
batch = server.events_read(stream_id=stream["stream_id"], limit=100)
server.events_ack(
    stream_id=stream["stream_id"],
    event_ids=[event.event_id for event in batch],
)
```

### Resubscribe from Last Known Position

```python
server.events_resubscribe(
    stream_id=stream["stream_id"],
    last_event_id=last_acked_event_id,
)
next_batch = server.events_read(stream_id=stream["stream_id"], limit=100)
```

Use this after connection loss to continue from the last safe checkpoint.

## Event Replay

For backfill, debugging, and forensics:

```python
events = server.events_replay(
    session_id=session_id,
    from_event_id=None,
    limit=10_000,
)
```

## Provenance Records

List governance decisions:

```python
records = server.provenance_list()
page, cursor = server.provenance_list_page(limit=100, cursor=None)
```

Each record links:

- `subject_refs` (session/activity/entity)
- `policy_refs`
- `outcome` (`allowed` / `denied`)
- `signer_ref`
- decision metadata (`decision_id`, `reason`, `hook`)

## Audit Bundle Export

```python
bundle = server.audit_bundle(session_id=session_id)
```

Bundle includes:

- events
- provenance records
- receipts
- settlements
- export timestamp

This is the preferred artifact for:

- incident investigation
- compliance submission
- post-mortem reconstruction

## JSON-RPC Endpoints

Common observability endpoints:

- `fp/events.stream`
- `fp/events.read`
- `fp/events.resubscribe`
- `fp/events.ack`
- `fp/events.replay`
- `fp/provenance.list`
- `fp/provenance.listPage`

## Backpressure Semantics

If a consumer keeps reading without acking, FP may reject new deliveries with backpressure errors.

Recommended pattern:

1. read in bounded batches
2. process idempotently
3. ack immediately after successful processing
4. checkpoint `last_event_id`

## Operational Tips

- keep stream workers stateless except for checkpoint metadata
- treat `event_id` as canonical ordering token within a stream
- include `trace_id`/`causation_id` in downstream logs
- export periodic audit bundles for cold storage

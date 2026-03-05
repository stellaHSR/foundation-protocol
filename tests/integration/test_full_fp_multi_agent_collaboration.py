from __future__ import annotations

import time
import unittest
from contextlib import ExitStack

from fp.app import FPClient, FPServer, make_default_entity
from fp.federation import DirectoryService, FPServerCard, sign_server_card
from fp.policy import PolicyContext, PolicyEngine, PolicyHook, allow, deny
from fp.protocol import EntityKind, FPError, FPErrorCode
from fp.security.ed25519 import generate_ed25519_keypair_pem
from fp.security.jwt_auth import JWTAuthenticator, encode_hs256_jwt
from fp.transport import FPHTTPPublishedServer


SEARCHER_ID = "fp:agent:searcher"
CODER_ID = "fp:agent:coder"
ANALYST_ID = "fp:agent:analyst"
COORDINATOR_ID = "fp:agent:coordinator"
INTRUDER_ID = "fp:agent:intruder"
DIRECTORY_ADMIN_ID = "fp:agent:directory-admin"


class _RoleAwarePolicyEngine(PolicyEngine):
    """Simple policy: only coordinator can invoke operation calls."""

    def evaluate(self, context: PolicyContext):
        if context.hook is PolicyHook.PRE_INVOKE:
            if context.actor_entity_id != COORDINATOR_ID:
                return deny(reason="only coordinator can invoke operations", policy_ref="policy:invoke:coordinator-only")
        if context.hook is PolicyHook.PRE_SETTLE:
            if context.actor_entity_id != COORDINATOR_ID:
                return deny(reason="only coordinator can settle", policy_ref="policy:settle:coordinator-only")
        return allow(reason="allowed", policy_ref="policy:default")


def _auth_headers() -> dict[str, str]:
    token = encode_hs256_jwt(
        {
            "sub": COORDINATOR_ID,
            "iss": "fp-test",
            "aud": "fp-services",
            "exp": int(time.time()) + 300,
        },
        "fp-jwt-secret",
    )
    return {"Authorization": f"Bearer {token}"}


def _build_server(*, entity_id: str, operation: str):
    server = FPServer(
        server_entity_id=f"{entity_id}:runtime",
        policy_engine=_RoleAwarePolicyEngine(),
    )
    for eid in [SEARCHER_ID, CODER_ID, ANALYST_ID, COORDINATOR_ID, INTRUDER_ID]:
        server.register_entity(make_default_entity(eid, EntityKind.AGENT))

    if operation == "search.web":
        server.register_operation(operation, lambda payload: {"query": payload["query"], "total": 2, "hits": ["h1", "h2"]})
    elif operation == "code.execute":
        server.register_operation(operation, lambda payload: {"stdout": f"run:{payload['code']}", "exit_code": 0})
    elif operation == "data.analyze":
        server.register_operation(operation, lambda payload: {"dataset": payload["dataset"], "score": 0.98})
    else:  # pragma: no cover - defensive
        raise ValueError(f"unsupported operation: {operation}")
    return server


class FullFPMultiAgentCollaborationTests(unittest.TestCase):
    def test_end_to_end_uses_core_fp_capabilities(self) -> None:
        auth = JWTAuthenticator(secret="fp-jwt-secret", issuer="fp-test", audience="fp-services")

        keypairs: dict[str, tuple[str, str]] = {}
        for entity_id in [SEARCHER_ID, CODER_ID, ANALYST_ID]:
            keypairs[entity_id] = generate_ed25519_keypair_pem()

        public_keys = {
            f"{entity_id}#card-key": public
            for entity_id, (_, public) in keypairs.items()
        }
        directory = DirectoryService(public_keys=public_keys, require_signature=True)

        search_server = _build_server(entity_id=SEARCHER_ID, operation="search.web")
        code_server = _build_server(entity_id=CODER_ID, operation="code.execute")
        analyst_server = _build_server(entity_id=ANALYST_ID, operation="data.analyze")

        with ExitStack() as stack:
            publishers = {
                SEARCHER_ID: stack.enter_context(
                    FPHTTPPublishedServer(
                        search_server,
                        publish_entity_id=SEARCHER_ID,
                        host="127.0.0.1",
                        port=0,
                        authenticator=auth,
                    )
                ),
                CODER_ID: stack.enter_context(
                    FPHTTPPublishedServer(
                        code_server,
                        publish_entity_id=CODER_ID,
                        host="127.0.0.1",
                        port=0,
                        authenticator=auth,
                    )
                ),
                ANALYST_ID: stack.enter_context(
                    FPHTTPPublishedServer(
                        analyst_server,
                        publish_entity_id=ANALYST_ID,
                        host="127.0.0.1",
                        port=0,
                        authenticator=auth,
                    )
                ),
            }

            # Publish signed cards with ACL metadata to directory.
            for entity_id, publisher in publishers.items():
                private_key, _ = keypairs[entity_id]
                unsigned = publisher.server_card
                acl_payload = FPServerCard.from_dict(
                    {
                        **unsigned.to_dict(),
                        "metadata": {
                            "acl_publish": [DIRECTORY_ADMIN_ID],
                            "acl_read": [COORDINATOR_ID],
                        },
                    }
                )
                signed = sign_server_card(
                    acl_payload,
                    private_key_pem=private_key,
                    key_ref=f"{entity_id}#card-key",
                    ttl_seconds=300,
                )
                directory.publish(signed, actor_ref=DIRECTORY_ADMIN_ID)

            # ACL: non-allowed actor cannot resolve cards.
            with self.assertRaises(FPError) as denied_read:
                directory.resolve(SEARCHER_ID, actor_ref=INTRUDER_ID)
            self.assertIs(denied_read.exception.code, FPErrorCode.AUTHZ_DENIED)

            search_card = directory.resolve(SEARCHER_ID, actor_ref=COORDINATOR_ID, require_healthy=True)
            code_card = directory.resolve(CODER_ID, actor_ref=COORDINATOR_ID, require_healthy=True)
            analyst_card = directory.resolve(ANALYST_ID, actor_ref=COORDINATOR_ID, require_healthy=True)

            headers = _auth_headers()
            search_client = FPClient.from_http_jsonrpc(search_card.rpc_url, headers=headers)
            code_client = FPClient.from_http_jsonrpc(code_card.rpc_url, headers=headers)
            analyst_client = FPClient.from_http_jsonrpc(analyst_card.rpc_url, headers=headers)

            # Auth works.
            self.assertEqual(search_client.ping()["ok"], True)

            # Search flow + event stream + idempotency.
            search_session = search_client.session_create(
                participants={SEARCHER_ID, COORDINATOR_ID},
                roles={SEARCHER_ID: {"provider"}, COORDINATOR_ID: {"coordinator"}},
            )
            search_activity = search_client.activity_start(
                session_id=search_session["session_id"],
                owner_entity_id=SEARCHER_ID,
                initiator_entity_id=COORDINATOR_ID,
                operation="search.web",
                input_payload={"query": "fp federation"},
                idempotency_key="job-1-search",
            )
            self.assertEqual(search_activity["state"], "completed")
            self.assertEqual(search_activity["result_payload"]["total"], 2)

            # Retry same idempotency key returns same result payload.
            search_retry = search_client.activity_start(
                session_id=search_session["session_id"],
                owner_entity_id=SEARCHER_ID,
                initiator_entity_id=COORDINATOR_ID,
                operation="search.web",
                input_payload={"query": "fp federation"},
                idempotency_key="job-1-search",
            )
            self.assertEqual(search_retry["result_payload"], search_activity["result_payload"])

            # Event stream read + ack.
            stream = search_client.events_stream(session_id=search_session["session_id"])
            events = search_client.events_read(stream_id=stream["stream_id"], limit=50)
            self.assertGreaterEqual(len(events), 2)  # session.created + activity.*
            ack = search_client.events_ack(
                stream_id=stream["stream_id"],
                event_ids=[event["event_id"] for event in events[:2]],
            )
            self.assertEqual(ack["ok"], True)

            # Policy denial for non-coordinator initiator.
            intruder_session = code_client.session_create(
                participants={CODER_ID, INTRUDER_ID},
                roles={CODER_ID: {"provider"}, INTRUDER_ID: {"consumer"}},
            )
            with self.assertRaises(FPError) as denied_invoke:
                code_client.activity_start(
                    session_id=intruder_session["session_id"],
                    owner_entity_id=CODER_ID,
                    initiator_entity_id=INTRUDER_ID,
                    operation="code.execute",
                    input_payload={"code": "print(1)"},
                    idempotency_key="job-intruder-code",
                )
            self.assertIs(denied_invoke.exception.code, FPErrorCode.POLICY_DENIED)

            # Coordinator can invoke code + analytics.
            code_session = code_client.session_create(
                participants={CODER_ID, COORDINATOR_ID},
                roles={CODER_ID: {"provider"}, COORDINATOR_ID: {"coordinator"}},
            )
            code_activity = code_client.activity_start(
                session_id=code_session["session_id"],
                owner_entity_id=CODER_ID,
                initiator_entity_id=COORDINATOR_ID,
                operation="code.execute",
                input_payload={"code": "process(search_hits)"},
                idempotency_key="job-1-code",
            )
            self.assertEqual(code_activity["result_payload"]["exit_code"], 0)

            analyst_session = analyst_client.session_create(
                participants={ANALYST_ID, COORDINATOR_ID},
                roles={ANALYST_ID: {"provider"}, COORDINATOR_ID: {"coordinator"}},
            )
            analyst_activity = analyst_client.activity_start(
                session_id=analyst_session["session_id"],
                owner_entity_id=ANALYST_ID,
                initiator_entity_id=COORDINATOR_ID,
                operation="data.analyze",
                input_payload={"dataset": "search+code"},
                idempotency_key="job-1-analyze",
            )
            self.assertEqual(analyst_activity["result_payload"]["dataset"], "search+code")

            # Economy path on search server (meter -> receipt -> settlement -> dispute).
            meter = search_server.meter_record(
                subject_ref=search_activity["activity_id"],
                unit="token",
                quantity=128,
                metering_policy_ref="policy:meter:default",
            )
            receipt = search_server.receipts_issue(
                activity_id=search_activity["activity_id"],
                provider_entity_id=SEARCHER_ID,
                meter_records=[meter],
            )
            self.assertTrue(search_server.receipts.verify(receipt))

            settlement = search_server.settlements_create(
                receipt_refs=[receipt.receipt_id],
                settlement_ref="txn-001",
                amount=1.28,
                currency="USD",
                actor_entity_id=COORDINATOR_ID,
            )
            confirmed = search_server.settlements_confirm(settlement.settlement_id)
            self.assertEqual(confirmed.status.value, "confirmed")

            dispute = search_server.disputes_open(
                target_ref=settlement.settlement_id,
                reason_code="quality-issue",
                claimant_entity_id=COORDINATOR_ID,
                evidence_refs=[receipt.receipt_id],
            )
            self.assertEqual(dispute.target_ref, settlement.settlement_id)

            # Provenance should contain policy records from invoke + settle hooks.
            provenance = search_server.provenance_list()
            self.assertGreaterEqual(len(provenance), 2)


if __name__ == "__main__":
    unittest.main()

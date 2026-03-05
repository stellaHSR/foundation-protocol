"""Thin FP wrapper for existing agents running in separate environments.

Usage — wrap any existing function into an FP-networked agent in 3 steps:

    wrapper = FPAgentWrapper(
        entity_id="fp:agent:searcher",
        operations={"search.web": my_existing_search_function},
        port=9001,
    )
    wrapper.start()          # non-blocking, runs HTTP in background thread
    wrapper.server_card      # FPServerCard for directory registration
    wrapper.stop()           # clean shutdown
"""

from __future__ import annotations

from typing import Any, Callable

from fp.app import FPServer, make_default_entity
from fp.federation import FPServerCard
from fp.protocol import EntityKind
from fp.transport import FPHTTPPublishedServer


class FPAgentWrapper:
    """Wraps existing business functions into a discoverable FP agent."""

    def __init__(
        self,
        *,
        entity_id: str,
        operations: dict[str, Callable[[dict[str, Any]], Any]],
        port: int = 0,
        host: str = "127.0.0.1",
        kind: EntityKind = EntityKind.AGENT,
        display_name: str | None = None,
        participant_ids: list[str] | None = None,
    ) -> None:
        self.entity_id = entity_id
        self._server = FPServer(server_entity_id=f"{entity_id}:runtime")
        self._server.register_entity(
            make_default_entity(entity_id, kind, display_name=display_name or entity_id)
        )
        for pid in participant_ids or []:
            try:
                self._server.get_entity(pid)
            except Exception:
                self._server.register_entity(make_default_entity(pid, EntityKind.AGENT))

        for op_name, handler in operations.items():
            self._server.register_operation(op_name, handler)

        self._publisher = FPHTTPPublishedServer(
            self._server,
            publish_entity_id=entity_id,
            host=host,
            port=port,
        )
        self._started = False

    def start(self) -> "FPAgentWrapper":
        if not self._started:
            self._publisher.start()
            self._started = True
        return self

    def stop(self) -> None:
        if self._started:
            self._publisher.stop()
            self._started = False

    @property
    def server_card(self) -> FPServerCard:
        return self._publisher.server_card

    @property
    def rpc_url(self) -> str:
        return self._publisher.rpc_url

    @property
    def fp_server(self) -> FPServer:
        return self._server

    def __enter__(self) -> "FPAgentWrapper":
        return self.start()

    def __exit__(self, *args: object) -> None:
        self.stop()

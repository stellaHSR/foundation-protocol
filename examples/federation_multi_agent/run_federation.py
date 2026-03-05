"""End-to-end federation demo: 3 existing agents collaborate via FP.

Run:
    PYTHONPATH=src python -m examples.federation_multi_agent.run_federation

What happens:
    1. Three existing agents (search / code / analytics) are wrapped with FP
    2. Each agent publishes itself as an HTTP service with a server card
    3. All cards register into a shared DirectoryService
    4. A coordinator discovers agents by entity_id and calls them remotely
    5. Cross-agent pipeline: search → code → analyze → report
"""

from __future__ import annotations

from fp.app import FPClient
from fp.federation import InMemoryDirectory, NetworkResolver

from .existing_agents import (
    analyze_data,
    execute_code,
    generate_report,
    lint_code,
    search_docs,
    search_web,
)
from .fp_agent_wrapper import FPAgentWrapper


SEARCHER_ID = "fp:agent:searcher"
CODER_ID = "fp:agent:coder"
ANALYST_ID = "fp:agent:analyst"

ALL_AGENT_IDS = [SEARCHER_ID, CODER_ID, ANALYST_ID]


def main() -> dict:
    # ── Step 1: Wrap existing agents (one wrapper per agent) ──

    searcher = FPAgentWrapper(
        entity_id=SEARCHER_ID,
        operations={
            "search.web": search_web,
            "search.docs": search_docs,
        },
        port=0,  # auto-assign
        display_name="Web Searcher",
        participant_ids=ALL_AGENT_IDS,
    )

    coder = FPAgentWrapper(
        entity_id=CODER_ID,
        operations={
            "code.execute": execute_code,
            "code.lint": lint_code,
        },
        port=0,
        display_name="Code Executor",
        participant_ids=ALL_AGENT_IDS,
    )

    analyst = FPAgentWrapper(
        entity_id=ANALYST_ID,
        operations={
            "data.analyze": analyze_data,
            "data.report": generate_report,
        },
        port=0,
        display_name="Data Analyst",
        participant_ids=ALL_AGENT_IDS,
    )

    with searcher, coder, analyst:
        # ── Step 2: Register all cards into directory ──

        directory = InMemoryDirectory()
        for agent in [searcher, coder, analyst]:
            directory.publish(agent.server_card)
            print(f"  已注册: {agent.entity_id} -> {agent.rpc_url}")

        resolver = NetworkResolver(directory)

        # ── Step 3: Coordinator discovers and calls agents ──

        print("\n=== 跨 Agent 协作流水线 ===\n")

        # 3a. 调搜索 agent
        search_client = resolver.connect(SEARCHER_ID)
        print(f"[1] ping 搜索 agent: {search_client.ping()}")

        search_session = search_client.call("fp/sessions.create", {
            "participants": [SEARCHER_ID, CODER_ID],
            "roles": {SEARCHER_ID: ["provider"], CODER_ID: ["consumer"]},
        })
        search_result = search_client.call("fp/activities.start", {
            "session_id": search_session["session_id"],
            "owner_entity_id": SEARCHER_ID,
            "initiator_entity_id": CODER_ID,
            "operation": "search.web",
            "input_payload": {"query": "multi-agent collaboration protocol"},
            "idempotency_key": "demo-search-001",
        })
        print(f"[2] 搜索结果: {search_result['result_payload']}")

        # 3b. 把搜索结果传给代码 agent 执行
        code_client = resolver.connect(CODER_ID)
        code_session = code_client.call("fp/sessions.create", {
            "participants": [CODER_ID, ANALYST_ID],
            "roles": {CODER_ID: ["provider"], ANALYST_ID: ["consumer"]},
        })
        code_result = code_client.call("fp/activities.start", {
            "session_id": code_session["session_id"],
            "owner_entity_id": CODER_ID,
            "initiator_entity_id": ANALYST_ID,
            "operation": "code.execute",
            "input_payload": {
                "code": f"process_results({search_result['result_payload']['total']})",
                "language": "python",
            },
            "idempotency_key": "demo-code-001",
        })
        print(f"[3] 代码执行: {code_result['result_payload']}")

        # 3c. 用分析 agent 生成报告
        analyst_client = resolver.connect(ANALYST_ID)
        analyst_session = analyst_client.call("fp/sessions.create", {
            "participants": [ANALYST_ID, SEARCHER_ID],
            "roles": {ANALYST_ID: ["provider"], SEARCHER_ID: ["consumer"]},
        })

        analysis = analyst_client.call("fp/activities.start", {
            "session_id": analyst_session["session_id"],
            "owner_entity_id": ANALYST_ID,
            "initiator_entity_id": SEARCHER_ID,
            "operation": "data.analyze",
            "input_payload": {"dataset": "search-results", "metric": "relevance"},
            "idempotency_key": "demo-analyze-001",
        })
        print(f"[4] 数据分析: {analysis['result_payload']}")

        report = analyst_client.call("fp/activities.start", {
            "session_id": analyst_session["session_id"],
            "owner_entity_id": ANALYST_ID,
            "initiator_entity_id": SEARCHER_ID,
            "operation": "data.report",
            "input_payload": {
                "topic": "multi-agent collaboration",
                "data_refs": ["search-results", "code-output", "analysis"],
            },
            "idempotency_key": "demo-report-001",
        })
        print(f"[5] 生成报告: {report['result_payload']}")

        # ── Step 4: Demonstrate idempotency (retry safety) ──

        print("\n=== 幂等性验证（重复调用返回相同结果）===\n")
        retry_result = search_client.call("fp/activities.start", {
            "session_id": search_session["session_id"],
            "owner_entity_id": SEARCHER_ID,
            "initiator_entity_id": CODER_ID,
            "operation": "search.web",
            "input_payload": {"query": "multi-agent collaboration protocol"},
            "idempotency_key": "demo-search-001",
        })
        print(f"[重试] 结果一致: {retry_result['result_payload'] == search_result['result_payload']}")

        # ── Step 5: Show FPClient typed API (alternative to raw call) ──

        print("\n=== FPClient 类型化 API（更友好的调用方式）===\n")
        typed_client = FPClient.from_http_jsonrpc(searcher.rpc_url)
        ping = typed_client.ping()
        print(f"[FPClient] ping: {ping}")
        entities = typed_client.entities_list()
        print(f"[FPClient] 已注册实体: {[e['entity_id'] for e in entities]}")

        # ── Summary ──

        summary = {
            "agents_registered": len(ALL_AGENT_IDS),
            "search_results": search_result["result_payload"]["total"],
            "code_exit_code": code_result["result_payload"]["exit_code"],
            "analysis_value": analysis["result_payload"]["value"],
            "report_sections": len(report["result_payload"]["sections"]),
            "idempotency_verified": retry_result["result_payload"] == search_result["result_payload"],
        }
        print(f"\n=== 汇总 ===\n{summary}")
        return summary


if __name__ == "__main__":
    main()

"""Simulated existing agent business logic.

These functions represent agents that ALREADY EXIST in your codebase.
They know nothing about FP — they just take a dict and return a dict.
"""

from __future__ import annotations


# ── Agent A: Web search (e.g., lives in project-search/) ──

def search_web(payload: dict) -> dict:
    query = payload.get("query", "")
    return {
        "query": query,
        "results": [
            {"title": f"[模拟] {query} 相关论文 #1", "url": "https://arxiv.org/1"},
            {"title": f"[模拟] {query} 相关论文 #2", "url": "https://arxiv.org/2"},
        ],
        "total": 2,
    }


def search_docs(payload: dict) -> dict:
    query = payload.get("query", "")
    return {
        "query": query,
        "matches": [f"doc_chunk_{i}" for i in range(3)],
    }


# ── Agent B: Code execution (e.g., lives in project-sandbox/) ──

def execute_code(payload: dict) -> dict:
    code = payload.get("code", "")
    language = payload.get("language", "python")
    return {
        "language": language,
        "code": code,
        "stdout": f"[模拟执行] {code[:80]}",
        "exit_code": 0,
    }


def lint_code(payload: dict) -> dict:
    code = payload.get("code", "")
    return {
        "issues": [],
        "passed": True,
        "summary": f"代码检查通过 ({len(code)} chars)",
    }


# ── Agent C: Data analysis (e.g., lives in project-analytics/) ──

def analyze_data(payload: dict) -> dict:
    dataset = payload.get("dataset", "unknown")
    metric = payload.get("metric", "mean")
    return {
        "dataset": dataset,
        "metric": metric,
        "value": 42.5,
        "sample_size": 1000,
    }


def generate_report(payload: dict) -> dict:
    topic = payload.get("topic", "")
    data_refs = payload.get("data_refs", [])
    return {
        "topic": topic,
        "sections": [
            {"title": "概述", "content": f"基于 {len(data_refs)} 个数据源的分析报告"},
            {"title": "结论", "content": f"关于 {topic} 的核心发现..."},
        ],
    }

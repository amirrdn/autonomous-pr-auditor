# Autonomous PR Security & Test Auditor

A multi-agent orchestration pipeline built with **LangGraph** that autonomously audits Python modules, detects security vulnerabilities and logic bugs using deterministic `pytest` execution, generates self-correcting patches, and enforces a **Human-in-the-Loop (HITL)** approval gate before mutating files on disk.

## Architecture

1. **Auditor Node (Deterministic Verifier + LLM Analyzer):** Executes actual `pytest` suites via subprocess (`EXIT_CODE` verification) rather than relying solely on LLM guesswork, then summarizes root causes when tests fail.
2. **Conditional Router (Bounded Loop Guardrail):** Routes failing builds back to the Fixer agent with a strict iteration cap to prevent infinite loops and control token usage.
3. **Fixer Node:** Applies targeted code patches based on `pytest` tracebacks and security findings.
4. **Human-in-the-Loop (Checkpointer + Diff Gate):** Pauses execution via `MemorySaver` (`interrupt_before`) and renders a Git-style `unified_diff` for manual review before applying permanent changes.

## Tech Stack

- **Orchestration:** LangGraph (`StateGraph`, Conditional Edges, Checkpointing)
- **LLM Integration:** LangChain (`langchain-groq`)
- **Verification:** `pytest`, Python `subprocess` & `difflib`

## Quickstart

```bash
git clone [https://github.com/amirrdn/autonomous-pr-auditor.git](https://github.com/amirrdn/autonomous-pr-auditor.git)
cd autonomous-pr-auditor
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
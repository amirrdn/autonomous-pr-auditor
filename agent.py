import os
import subprocess
import sys
import difflib
from typing import TypedDict
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

load_dotenv()

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0)


@tool
def run_pytest(test_file: str) -> str:
    """Run unit tests using pytest and return the execution exit code and output."""
    result = subprocess.run(
        ["pytest", test_file, "-q"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return f"EXIT_CODE: {result.returncode}\nOUTPUT:\n{result.stdout}\n{result.stderr}"


class AuditState(TypedDict):
    target_file: str
    test_file: str
    initial_code: str
    current_code: str
    audit_report: str
    passed: bool
    iteration: int

def auditor_node(state: AuditState):
    print(f"\n[Auditor - Pass #{state['iteration']}] Auditing '{state['target_file']}'...")
    with open(state["target_file"], "w") as f:
        f.write(state["current_code"])

    test_output = ""
    if state["test_file"] and os.path.exists(state["test_file"]):
        test_output = run_pytest.invoke({"test_file": state["test_file"]})
        if "EXIT_CODE: 0" in test_output:
            print("[Auditor] All unit tests PASSED.")
            return {"passed": True, "audit_report": test_output}

    prompt = (
        f"Current code ({state['target_file']}):\n```\n{state['current_code']}\n```\n\n"
        f"Test output:\n{test_output or 'No unit test file provided.'}\n\n"
        "Analyze for bugs, logic errors, or security vulnerabilities. "
        "If the code is clean and safe, reply with exact word: CLEAN. "
        "Otherwise summarize the issues in at most 3 bullet points."
    )
    analysis = llm.invoke(prompt)
    content = analysis.content.strip()

    if content == "CLEAN" and not test_output:
        print("[Auditor] Code looks CLEAN.")
        return {"passed": True, "audit_report": "CLEAN"}

    print("[Auditor] Issues or vulnerabilities detected.")
    return {
        "passed": False,
        "audit_report": f"{test_output}\nANALYSIS:\n{content}",
    }


def fixer_node(state: AuditState):
    next_iteration = state["iteration"] + 1
    print(f"[Fixer] Generating patch (Attempt #{next_iteration})...")
    prompt = (
        f"Fix the following code ({state['target_file']}) based on the audit report. "
        "Keep the original purpose and function signatures intact:\n"
        f"```\n{state['current_code']}\n```\n\n"
        f"Audit & Error Report:\n{state['audit_report']}\n\n"
        "RULE: Output ONLY the complete fixed code without explanations or markdown backticks."
    )
    response = llm.invoke(prompt)
    clean_code = response.content.replace("```python", "").replace("```", "").strip()
    return {"current_code": clean_code, "iteration": next_iteration}


def apply_patch_node(state: AuditState):
    with open(state["target_file"], "w") as f:
        f.write(state["current_code"] + "\n")
    print(f"\n[System] Patch permanently applied to '{state['target_file']}'.")
    return {}


def route_audit(state: AuditState) -> str:
    if state["passed"]:
        return "ready_to_apply"
    if state["iteration"] >= 2:
        print("[Router] Max fix iterations reached.")
        return "ready_to_apply"
    return "fix"


workflow = StateGraph(AuditState)
workflow.add_node("auditor", auditor_node)
workflow.add_node("fixer", fixer_node)
workflow.add_node("apply_patch", apply_patch_node)

workflow.add_edge(START, "auditor")
workflow.add_conditional_edges(
    "auditor",
    route_audit,
    {
        "fix": "fixer",
        "ready_to_apply": "apply_patch",
    },
)
workflow.add_edge("fixer", "auditor")
workflow.add_edge("apply_patch", END)

memory = MemorySaver()
app = workflow.compile(checkpointer=memory, interrupt_before=["apply_patch"])

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "samples/app_target.py"
    test_path = sys.argv[2] if len(sys.argv) > 2 else "tests/test_app_target.py"

    if not os.path.exists(target):
        print(f"[Error] Target file not found: {target}")
        sys.exit(1)

    with open(target, "r") as f:
        original_code = f.read()

    config = {"configurable": {"thread_id": "audit-pr-001"}}

    app.invoke(
        {
            "target_file": target,
            "test_file": test_path if os.path.exists(test_path) else "",
            "initial_code": original_code,
            "current_code": original_code,
            "audit_report": "",
            "passed": False,
            "iteration": 0,
        },
        config=config,
    )

    # Restore original file until human approval is granted
    with open(target, "w") as f:
        f.write(original_code)

    snapshot = app.get_state(config)

    if original_code.strip() == snapshot.values["current_code"].strip():
        print(f"\n[Auditor] `{target}` is clean. Commit allowed")
        sys.exit(0)

    print("\n" + "=" * 50)
    print("HUMAN-IN-THE-LOOP: REVIEW DIFF BEFORE APPLYING")
    print("=" * 50)

    diff = difflib.unified_diff(
        original_code.splitlines(),
        snapshot.values["current_code"].splitlines(),
        fromfile="a/" + target,
        tofile="b/" + target,
        lineterm="",
    )
    print("\n".join(diff))
    print("=" * 50)

    approval = input("\nApply this patch to the target file? (y/n): ").strip().lower()
    if approval == "y":
        app.invoke(None, config=config)
        sys.exit(0)
    else:
        print("[Aborted] Patch discarded. Commit blocked.")
        sys.exit(1)

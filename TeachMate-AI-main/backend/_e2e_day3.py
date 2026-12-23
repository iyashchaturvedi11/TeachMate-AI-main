"""
Real End-to-End Day 3 Interactive Test
Runs against live backend on localhost:8000 + real OpenRouter API.
No mocking. No faking. Explicit timeouts on every request.
"""
import requests
import json
import sys
import time

BASE = "http://localhost:8000"
TIMEOUT = 120  # generous per-request timeout for LLM calls

passed = []
failed = []

def check(label, condition, detail=""):
    if condition:
        passed.append(label)
        print(f"  [PASS] {label}")
    else:
        failed.append(label)
        print(f"  [FAIL] {label} -- {detail}")

# ============================================================
# STEP 1: Create a lesson
# ============================================================
print("=" * 60)
print("STEP 1: Create a lesson via POST /api/lessons/plan")
print("=" * 60)

try:
    r = requests.post(
        f"{BASE}/api/lessons/plan",
        json={
            "topic": "Python Variables and Data Types",
            "level": "beginner",
            "language": "English",
            "duration_minutes": 15,
            "objective": "Understand Python variables and basic data types",
            "teaching_style": "Simple Examples",
        },
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    lesson = r.json()
    num_sections = len(lesson.get("sections", []))
    check("Lesson created (HTTP 200)", True)
    check("Lesson has sections", num_sections >= 1, f"Got {num_sections} sections")
    check("Lesson has title", bool(lesson.get("title")))
    print(f"  Topic: {lesson.get('title', '?')}")
    print(f"  Sections: {num_sections}")
except requests.exceptions.ConnectionError as e:
    check("Lesson created", False, f"CONNECTION ERROR: {e}")
    print("\nBLOCKED: Backend unreachable.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Lesson created", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Lesson generation timed out.")
    sys.exit(1)
except Exception as e:
    check("Lesson created", False, f"{type(e).__name__}: {e}")
    print("\nBLOCKED: Cannot create lesson.")
    sys.exit(1)

# ============================================================
# STEP 2: Start a teaching session
# ============================================================
print()
print("=" * 60)
print("STEP 2: Start teaching session via POST /api/teaching/sessions")
print("=" * 60)

try:
    r = requests.post(
        f"{BASE}/api/teaching/sessions",
        json={"lesson_plan": lesson},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    msg = r.json()
    session_id = msg.get("session_id")
    question_text = (msg.get("question") or {}).get("text", "")

    check("Session created (has session_id)", bool(session_id), f"session_id={session_id}")
    check(
        "Initial state is teaching-appropriate",
        msg.get("state") in ("QUESTIONING", "EXPLAINING", "INTRODUCTION"),
        f"state={msg.get('state')}",
    )
    check("Has teacher_message", bool(msg.get("teacher_message")))
    check("Has question", bool(question_text), f"question={question_text[:80]}")

    print(f"  Session ID: {session_id}")
    print(f"  State: {msg.get('state')}")
    print(f"  Section: {msg.get('section_id')} - {msg.get('section_title', '')}")
    print(f"  Concept: {msg.get('concept')}")
    print(f"  Question: {question_text[:120]}")

    initial_section = msg.get("section_id")
    initial_concept = msg.get("concept")
except requests.exceptions.ConnectionError as e:
    check("Session created", False, f"CONNECTION ERROR: {e}")
    print("\nBLOCKED: Backend unreachable.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Session created", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Session creation timed out.")
    sys.exit(1)
except Exception as e:
    check("Session created", False, f"{type(e).__name__}: {e}")
    print("\nBLOCKED: Cannot start teaching session.")
    sys.exit(1)

# ============================================================
# STEP 3: Submit a PARTIALLY CORRECT answer
# ============================================================
print()
print("=" * 60)
print("STEP 3: Submit a PARTIALLY CORRECT answer")
print("=" * 60)

# Genuinely partial: mentions variable assignment but omits data types
partial_answer = (
    "A variable is like a box that stores data. "
    "You use the equals sign to assign values to variables in Python."
)
print(f"  Answer: {partial_answer}")

try:
    r = requests.post(
        f"{BASE}/api/teaching/sessions/{session_id}/answer",
        json={"answer": partial_answer},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    resp = r.json()

    eval_data = resp.get("evaluation") or {}
    correctness = eval_data.get("correctness", "")
    feedback = resp.get("feedback") or eval_data.get("feedback", "")
    missing = eval_data.get("missing_concepts", [])
    adaptation = resp.get("adaptation") or {}
    question = resp.get("question") or {}

    print(f"  State: {resp.get('state')}")
    print(f"  Correctness: {correctness}")
    print(f"  Feedback: {feedback[:150]}")
    print(f"  Missing concepts: {missing}")
    print(f"  Adaptation strategy: {adaptation.get('strategy', 'N/A')}")
    print(f"  Adaptation explanation: {(adaptation.get('explanation') or '')[:150]}")
    print(f"  Follow-up question: {question.get('text', 'N/A')[:150]}")

    # Check 5: correctness = partially_correct
    check(
        "Evaluator returned partially_correct",
        correctness == "partially_correct",
        f"got correctness='{correctness}'",
    )

    # Check 6: feedback exists
    check("Feedback is present", bool(feedback), f"feedback='{feedback[:80]}'")

    # Check 7: missing concept or adaptation explanation identifies gap
    has_identification = bool(missing) or bool(adaptation.get("explanation"))
    check(
        "Missing concept or adaptation explanation exists",
        has_identification,
        f"missing={missing}, adaptation_explanation={bool(adaptation.get('explanation'))}",
    )

    # Check 8: targeted clarification/adaptation produced
    check(
        "Adaptation strategy produced",
        bool(adaptation.get("strategy")),
        f"strategy={adaptation.get('strategy', 'N/A')}",
    )
    check(
        "Adaptation has explanation",
        bool(adaptation.get("explanation")),
        f"explanation_present={bool(adaptation.get('explanation'))}",
    )

    # Check 9: follow-up question produced
    check(
        "Follow-up question produced",
        bool(question.get("text")),
        f"question_text={question.get('text', 'N/A')[:80]}",
    )

    # Check 10: session remains on the current concept/section
    same_section = resp.get("section_id") == initial_section
    check(
        "Session remains on current section",
        same_section,
        f"initial={initial_section}, now={resp.get('section_id')}",
    )

    # Store for next step
    partial_response = resp

except requests.exceptions.ConnectionError as e:
    check("Partial answer submission", False, f"CONNECTION ERROR: {e}")
    print("\nBLOCKED: Backend unreachable during partial answer.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Partial answer submission", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Partial answer timed out (LLM may be slow).")
    sys.exit(1)
except Exception as e:
    check("Partial answer submission", False, f"{type(e).__name__}: {e}")
    print("\nBLOCKED: Cannot submit partial answer.")
    sys.exit(1)

# ============================================================
# STEP 4: Submit a CORRECT answer to the follow-up
# ============================================================
print()
print("=" * 60)
print("STEP 4: Submit a CORRECT answer to follow-up question")
print("=" * 60)

correct_answer = (
    "A variable in Python is created by assigning a value using the equals sign. "
    "Python has several built-in data types: int for whole numbers like 5, "
    "float for decimal numbers like 3.14, str for text strings like 'hello', "
    "and bool for True or False values. You can check a variable's type using "
    "the type() function, for example type(5) returns <class 'int'>."
)
print(f"  Answer: {correct_answer}")

try:
    r = requests.post(
        f"{BASE}/api/teaching/sessions/{session_id}/answer",
        json={"answer": correct_answer},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    resp2 = r.json()

    eval2 = resp2.get("evaluation") or {}
    correctness2 = eval2.get("correctness", "")
    progress = resp2.get("progress") or {}

    print(f"  State: {resp2.get('state')}")
    print(f"  Correctness: {correctness2}")
    print(f"  Teacher message: {(resp2.get('teacher_message') or '')[:200]}")
    print(
        f"  Progress: section={resp2.get('section_id')}/"
        f"{progress.get('total_sections', '?')}, "
        f"understood={progress.get('concepts_understood', '?')}, "
        f"answered={progress.get('questions_answered', '?')}"
    )

    # Check 11: correctness = correct
    check(
        "Correct answer evaluated as correct",
        correctness2 == "correct",
        f"got correctness='{correctness2}'",
    )

    # Check 12: session progressed to next concept/section
    new_section = resp2.get("section_id")
    progressed = new_section != initial_section
    check(
        "Session progressed to next section/concept",
        progressed,
        f"initial_section={initial_section}, new_section={new_section}, "
        f"state={resp2.get('state')}",
    )

except requests.exceptions.ConnectionError as e:
    check("Correct answer submission", False, f"CONNECTION ERROR: {e}")
    print("\nBLOCKED: Backend unreachable during correct answer.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Correct answer submission", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Correct answer timed out.")
    sys.exit(1)
except Exception as e:
    check("Correct answer submission", False, f"{type(e).__name__}: {e}")
    print("\nBLOCKED: Cannot submit correct answer.")
    sys.exit(1)

# ============================================================
# STEP 5: Verify session state persistence
# ============================================================
print()
print("=" * 60)
print("STEP 5: Verify session state persistence via GET")
print("=" * 60)

try:
    r = requests.get(
        f"{BASE}/api/teaching/sessions/{session_id}",
        timeout=30,
    )
    r.raise_for_status()
    persisted = r.json()

    check(
        "GET returns same session_id",
        persisted.get("session_id") == session_id,
    )
    check(
        "Persisted state matches latest response",
        persisted.get("state") == resp2.get("state"),
        f"persisted={persisted.get('state')}, expected={resp2.get('state')}",
    )
    check(
        "Persisted progress shows questions answered",
        (persisted.get("progress") or {}).get("questions_answered", 0) > 0,
    )
    check(
        "Persisted section matches",
        persisted.get("section_id") == resp2.get("section_id"),
    )

except Exception as e:
    check("Session persistence GET", False, f"{type(e).__name__}: {e}")

# ============================================================
# SUMMARY
# ============================================================
print()
print("=" * 60)
print(f"TOTAL PASSED: {len(passed)}/{len(passed) + len(failed)}")
if failed:
    print(f"FAILED ({len(failed)}):")
    for f_name in failed:
        print(f"  - {f_name}")
    print("\nRESULT: FAIL")
else:
    print("ALL CHECKS PASSED")
    print("\nRESULT: PASS")
print("=" * 60)

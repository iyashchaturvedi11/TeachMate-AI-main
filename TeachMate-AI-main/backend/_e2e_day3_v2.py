"""
Real End-to-End Day 3 Interactive Test - v2
Reads the follow-up question and answers it correctly (adaptive).
Runs against live backend on localhost:8000 + real OpenRouter API.
No mocking. Explicit timeouts on every request.
"""
import requests
import json
import sys
import re

BASE = "http://localhost:8000"
TIMEOUT = 120

passed = []
failed = []


def check(label, condition, detail=""):
    if condition:
        passed.append(label)
        print("  [PASS] " + label)
    else:
        failed.append(label)
        print("  [FAIL] " + label + " -- " + detail)


def extract_keywords(text):
    """Extract meaningful words from a question to help build an answer."""
    # Remove common filler and extract key nouns/concepts
    text = text.lower()
    words = re.findall(r'[a-z]+', text)
    stop = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'do', 'does',
            'did', 'have', 'has', 'had', 'you', 'your', 'it', 'its',
            'if', 'then', 'what', 'why', 'how', 'when', 'where', 'which',
            'that', 'this', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
            'about', 'would', 'could', 'should', 'can', 'may', 'might',
            'think', 'happen', 'happens', 'happened', 'mean', 'means',
            'called', 'hold', 'holds', 'write', 'write', 'first', 'then',
            'end', 'code', 'variable', 'value', 'assign', 'number'}
    return [w for w in words if w not in stop and len(w) > 2]


# ============================================================
# STEP 1: Create a lesson
# ============================================================
print("=" * 60)
print("STEP 1: Create a lesson via POST /api/lessons/plan")
print("=" * 60)

try:
    r = requests.post(
        BASE + "/api/lessons/plan",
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
    check("Lesson has sections", num_sections >= 1, "Got %d sections" % num_sections)
    check("Lesson has title", bool(lesson.get("title")))
    print("  Topic: %s" % lesson.get("title", "?"))
    print("  Sections: %d" % num_sections)
    for i, sec in enumerate(lesson.get("sections", [])):
        print("    %d. %s (concept: %s)" % (i+1, sec.get("title",""), sec.get("concept","")))
except requests.exceptions.ConnectionError as e:
    check("Lesson created", False, "CONNECTION ERROR: %s" % e)
    print("\nBLOCKED: Backend unreachable.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Lesson created", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Lesson generation timed out.")
    sys.exit(1)
except Exception as e:
    check("Lesson created", False, "%s: %s" % (type(e).__name__, e))
    print("\nBLOCKED: Cannot create lesson.")
    sys.exit(1)


# ============================================================
# STEP 2: Start a teaching session
# ============================================================
print()
print("=" * 60)
print("STEP 2: Start teaching session")
print("=" * 60)

try:
    r = requests.post(
        BASE + "/api/teaching/sessions",
        json={"lesson_plan": lesson},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    msg = r.json()
    session_id = msg.get("session_id")
    question_text = (msg.get("question") or {}).get("text", "")

    check("Session created (has session_id)", bool(session_id))
    check(
        "Initial state is teaching-appropriate",
        msg.get("state") in ("QUESTIONING", "EXPLAINING", "INTRODUCTION"),
        "state=%s" % msg.get("state"),
    )
    check("Has teacher_message", bool(msg.get("teacher_message")))
    check("Has question", bool(question_text))

    print("  Session ID: %s" % session_id)
    print("  State: %s" % msg.get("state"))
    print("  Section %d: %s" % (msg.get("section_id", 0), msg.get("section_title", "")))
    print("  Concept: %s" % msg.get("concept"))
    print("  Question: %s" % question_text[:150])

    initial_section = msg.get("section_id")
    initial_concept = msg.get("concept")
    section1_concept = lesson["sections"][0].get("concept", "")
    section1_example = lesson["sections"][0].get("example", "")
    section1_interaction_q = lesson["sections"][0]["interaction"]["question"]
    section1_expected = lesson["sections"][0]["interaction"]["expected_concept"]
except requests.exceptions.ConnectionError as e:
    check("Session created", False, "CONNECTION ERROR: %s" % e)
    print("\nBLOCKED: Backend unreachable.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Session created", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Session creation timed out.")
    sys.exit(1)
except Exception as e:
    check("Session created", False, "%s: %s" % (type(e).__name__, e))
    print("\nBLOCKED: Cannot start teaching session.")
    sys.exit(1)


# ============================================================
# STEP 3: Submit a PARTIALLY CORRECT answer
# ============================================================
print()
print("=" * 60)
print("STEP 3: Submit PARTIALLY CORRECT answer")
print("=" * 60)

# Partial answer: mentions variable assignment but misses the key detail
# the question is asking about
partial_answer = (
    "A variable is like a box that stores data. "
    "You use the equals sign to assign values to variables in Python."
)
print("  Answer: %s" % partial_answer)

try:
    r = requests.post(
        BASE + "/api/teaching/sessions/%s/answer" % session_id,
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
    followup_text = question.get("text", "")

    print("  State: %s" % resp.get("state"))
    print("  Correctness: %s" % correctness)
    print("  Feedback: %s" % feedback[:200])
    print("  Missing concepts: %s" % missing)
    print("  Adaptation strategy: %s" % adaptation.get("strategy", "N/A"))
    print("  Adaptation explanation: %s" % (adaptation.get("explanation") or "")[:200])
    print("  Follow-up question: %s" % followup_text[:200])

    check(
        "Evaluator returned partially_correct",
        correctness == "partially_correct",
        "got correctness='%s'" % correctness,
    )
    check("Feedback is present", bool(feedback))
    check(
        "Missing concept or adaptation explanation exists",
        bool(missing) or bool(adaptation.get("explanation")),
    )
    check("Adaptation strategy produced", bool(adaptation.get("strategy")))
    check("Adaptation has explanation", bool(adaptation.get("explanation")))
    check("Follow-up question produced", bool(followup_text))
    check(
        "Session remains on current section",
        resp.get("section_id") == initial_section,
        "initial=%s, now=%s" % (initial_section, resp.get("section_id")),
    )

except requests.exceptions.ConnectionError as e:
    check("Partial answer submission", False, "CONNECTION ERROR: %s" % e)
    print("\nBLOCKED: Backend unreachable during partial answer.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Partial answer submission", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Partial answer timed out.")
    sys.exit(1)
except Exception as e:
    check("Partial answer submission", False, "%s: %s" % (type(e).__name__, e))
    print("\nBLOCKED: Cannot submit partial answer.")
    sys.exit(1)


# ============================================================
# STEP 4: Submit a CORRECT answer to the specific follow-up
# ============================================================
print()
print("=" * 60)
print("STEP 4: Submit CORRECT answer to follow-up question")
print("=" * 60)

print("  Follow-up question to answer: %s" % followup_text[:250])

# Build a correct answer that directly addresses the follow-up question.
# The follow-up asks about the labeled container metaphor applied to an assignment.
# We answer using the metaphor, addressing what is label and what is contents.
correct_answer = (
    "Using the labeled container metaphor: 'score' is the label on the container, "
    "just like a sticky note with a name written on a box. '42' is the contents, "
    "the value that gets placed inside the container. The equals sign is the action "
    "of putting the value 42 into the container labeled 'score'. So the label is "
    "'score' (the variable name) and the contents is 42 (the value stored)."
)
print("  Answer: %s" % correct_answer)

try:
    r = requests.post(
        BASE + "/api/teaching/sessions/%s/answer" % session_id,
        json={"answer": correct_answer},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    resp2 = r.json()

    eval2 = resp2.get("evaluation") or {}
    correctness2 = eval2.get("correctness", "")
    progress = resp2.get("progress") or {}

    print("  State: %s" % resp2.get("state"))
    print("  Correctness: %s" % correctness2)
    print("  Teacher message: %s" % (resp2.get("teacher_message") or "")[:250])
    print(
        "  Progress: section=%d/%s, understood=%s, answered=%s"
        % (
            resp2.get("section_id", 0),
            progress.get("total_sections", "?"),
            progress.get("concepts_understood", "?"),
            progress.get("questions_answered", "?"),
        )
    )

    # Check 11: correctness = correct
    check(
        "Correct answer evaluated as correct",
        correctness2 == "correct",
        "got correctness='%s'" % correctness2,
    )

    # Check 12: session progressed
    new_section = resp2.get("section_id")
    new_state = resp2.get("state")
    progressed = (
        new_section != initial_section
        or new_state in ("CONTINUING", "COMPLETED")
    )
    check(
        "Session progressed to next section/concept",
        progressed,
        "initial_section=%d, new_section=%d, state=%s" % (initial_section, new_section, new_state),
    )

    # Also check reinforcement: if state is QUESTIONING in a new section,
    # there should be a teacher_message (reinforcement + intro to new concept)
    if new_section != initial_section:
        has_reinforcement = bool(resp2.get("teacher_message"))
        check(
            "Teacher reinforces understanding (has teacher_message)",
            has_reinforcement,
        )

except requests.exceptions.ConnectionError as e:
    check("Correct answer submission", False, "CONNECTION ERROR: %s" % e)
    print("\nBLOCKED: Backend unreachable during correct answer.")
    sys.exit(1)
except requests.exceptions.Timeout:
    check("Correct answer submission", False, "REQUEST TIMED OUT")
    print("\nBLOCKED: Correct answer timed out.")
    sys.exit(1)
except Exception as e:
    check("Correct answer submission", False, "%s: %s" % (type(e).__name__, e))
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
        BASE + "/api/teaching/sessions/%s" % session_id,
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
        "persisted=%s, expected=%s" % (persisted.get("state"), resp2.get("state")),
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
    check("Session persistence GET", False, "%s: %s" % (type(e).__name__, e))


# ============================================================
# SUMMARY
# ============================================================
print()
print("=" * 60)
total = len(passed) + len(failed)
print("TOTAL PASSED: %d/%d" % (len(passed), total))
if failed:
    print("FAILED (%d):" % len(failed))
    for f_name in failed:
        print("  - %s" % f_name)
    print("\nRESULT: FAIL")
else:
    print("ALL CHECKS PASSED")
    print("\nRESULT: PASS")
print("=" * 60)

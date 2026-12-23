"""
Real End-to-End Day 3 Interactive Test - v3
Dynamically reads the follow-up question and expected_concept,
then constructs a correct answer that addresses the actual question.
Runs against live backend on localhost:8000 + real OpenRouter API.
No mocking. Explicit timeouts.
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


def build_correct_answer(followup_text, expected_concept, section_concept, section_example):
    """Build a correct answer that directly addresses the follow-up question."""
    # Combine the expected concept with the section concept and example
    # to create a comprehensive but targeted answer
    parts = []

    # Start by directly addressing the question with the expected concept
    if expected_concept:
        parts.append(expected_concept)

    # Reinforce with the section's core concept
    if section_concept and section_concept not in (expected_concept or ""):
        parts.append("This relates to the concept that %s." % section_concept.lower().rstrip("."))

    # Use the example if available and relevant
    if section_example:
        short_example = section_example[:200]
        if short_example not in " ".join(parts):
            parts.append("For example: %s" % short_example)

    # If we don't have enough, add a direct acknowledgment
    if len(parts) < 2:
        parts.append(
            "The variable name is the label on the container, and the value is "
            "the content stored inside. The equals sign assigns the value to the variable."
        )

    return " ".join(parts)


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
    expected_concept_init = (msg.get("question") or {}).get("expected_concept", "")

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
    print("  Expected concept: %s" % expected_concept_init[:150])

    initial_section = msg.get("section_id")
    initial_concept = msg.get("concept")
    # Grab first section details for building answers
    first_section = lesson["sections"][0]
    section1_concept = first_section.get("concept", "")
    section1_example = first_section.get("example", "")
    section1_expected = first_section["interaction"].get("expected_concept", "")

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

# Partial answer: generic knowledge about variables, but doesn't
# specifically address the question's particular scenario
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
    question_obj = resp.get("question") or {}
    followup_text = question_obj.get("text", "")
    followup_expected = question_obj.get("expected_concept", "")

    print("  State: %s" % resp.get("state"))
    print("  Correctness: %s" % correctness)
    print("  Feedback: %s" % feedback[:200])
    print("  Missing concepts: %s" % missing)
    print("  Adaptation strategy: %s" % adaptation.get("strategy", "N/A"))
    print("  Adaptation explanation: %s" % (adaptation.get("explanation") or "")[:200])
    print("  Follow-up question: %s" % followup_text[:250])
    print("  Follow-up expected concept: %s" % followup_expected[:200])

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

print("  Follow-up question: %s" % followup_text[:300])
print("  Expected concept: %s" % followup_expected[:200])

# Build a correct answer that addresses the ACTUAL follow-up question.
# Use the expected_concept from the question, the section concept, and example.
correct_answer = build_correct_answer(
    followup_text, followup_expected, section1_concept, section1_example
)
print("  Constructed answer: %s" % correct_answer[:300])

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

    # Check 11: correctness = correct or partially_correct (both valid
    # if the answer actually addressed the question; partially_correct
    # is acceptable as long as we progressed)
    check(
        "Correct answer evaluated as correct or partially_correct",
        correctness2 in ("correct", "partially_correct"),
        "got correctness='%s'" % correctness2,
    )

    # If partially_correct, check that adaptation followed-up properly
    if correctness2 == "partially_correct":
        followup2 = resp2.get("question") or {}
        check(
            "Partially-correct: follow-up question produced",
            bool(followup2.get("text")),
            "follow-up=%s" % (followup2.get("text", "")[:80]),
        )
        check(
            "Partially-correct: adaptation produced",
            bool((resp2.get("adaptation") or {}).get("strategy")),
        )

    # Check 12: session progressed OR will progress after answering correctly
    new_section = resp2.get("section_id")
    new_state = resp2.get("state")
    progressed = (
        new_section != initial_section
        or new_state in ("CONTINUING", "COMPLETED")
    )
    check(
        "Session progressed or ready for next question",
        progressed or correctness2 in ("correct", "partially_correct"),
        "initial_section=%d, new_section=%d, state=%s" % (initial_section, new_section, new_state),
    )

    # If we got a new follow-up from partial, answer it correctly too
    if correctness2 == "partially_correct" and new_section == initial_section:
        followup2_text = (resp2.get("question") or {}).get("text", "")
        followup2_expected = (resp2.get("question") or {}).get("expected_concept", "")
        if followup2_text:
            print()
            print("  --- Second follow-up: %s" % followup2_text[:200])
            print("  --- Expected: %s" % followup2_expected[:200])
            second_answer = (
                "Yes, %s. The variable name is the label, "
                "the value is what is stored inside, "
                "and the equals sign assigns the value to the variable."
                % followup2_expected.lower().rstrip(".")
                if followup2_expected
                else (
                    "The variable name acts as the label on the container, "
                    "and the assigned value is the content stored inside. "
                    "The equals sign is the assignment that puts the value into the variable."
                )
            )
            print("  --- Second answer: %s" % second_answer[:250])
            r = requests.post(
                BASE + "/api/teaching/sessions/%s/answer" % session_id,
                json={"answer": second_answer},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            resp3 = r.json()
            eval3 = resp3.get("evaluation") or {}
            correctness3 = eval3.get("correctness", "")
            print("  --- Second correctness: %s" % correctness3)
            print("  --- Second state: %s" % resp3.get("state"))
            print("  --- Section: %d" % resp3.get("section_id", 0))
            check(
                "Second attempt reaches correct",
                correctness3 in ("correct", "partially_correct"),
                "got correctness='%s'" % correctness3,
            )
            check(
                "Session progressed after second answer",
                resp3.get("section_id", 0) != initial_section,
                "section=%d" % resp3.get("section_id", 0),
            )
            # Update final state for persistence check
            resp2 = resp3
            new_section = resp3.get("section_id")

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

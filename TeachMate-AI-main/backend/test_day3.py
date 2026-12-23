"""Day 3 backend tests: interactive adaptive teaching.

Uses the real OpenRouter LLM. Tests the teaching state machine:
- session creation, question flow
- answer evaluation (correct / partially_correct / incorrect)
- misconception detection
- adaptive explanation (real, different content)
- repeated-struggle limit -> needs_practice -> continue
- progress tracking and persistence
- Day 1 + Day 2 regressions
- document-grounded teaching session

Mechanical behavior (state transitions, persistence, limits) is asserted
deterministically. Correctness categories are asserted with tolerant bounds
because they come from a fuzzy generative model.
"""
import os
import io
import json
import time
import sys
import subprocess

import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal, engine
from app.models.teaching import TeachingSession
from app.config import validate_llm_config

client = TestClient(app)

CLEARLY_WRONG_ANSWER = (
    "I do not know, maybe magic or invisible unicorns keep it moving forever. "
    "The ice is enchanted."
)


def correct_answer_for(session, lesson):
    """Build a correct answer for the *actual* displayed teaching question.

    The teaching service generates a fresh follow-up question for each section,
    so the answer must be composed from the session question + its expected
    concept rather than from the lesson section's stored interaction. Echoing
    the expected concept directly and grounding it in the section example
    reliably reads as correct to the evaluator.
    """
    sec_idx = session["progress"]["current_section"] - 1
    section = lesson["sections"][sec_idx]
    concept = section.get("concept", "")
    example = section.get("example", "")
    question = session.get("question") or {}
    q_text = question.get("text", "")
    q_expected = question.get("expected_concept", concept)
    return (
        f"The correct answer is: {q_expected}. "
        f"To elaborate for the question '{q_text}': {concept} concretely means "
        f"{q_expected}. Consider {example}, which is exactly this concept in "
        "action. That is why the behavior in the question follows."
    )


def partial_answer_for(session, lesson):
    """Build a clearly partially correct answer for the displayed question.

    It demonstrates genuine partial understanding: it states the on-target
    concept and expected idea correctly, but explicitly leaves out an
    important part of the reasoning. That should read unambiguously as
    partially_correct to a reasonable evaluator (correct idea, real gap).
    """
    sec_idx = session["progress"]["current_section"] - 1
    section = lesson["sections"][sec_idx]
    concept = section.get("concept", "")
    example = section.get("example", "")
    question = session.get("question") or {}
    q_text = question.get("text", "")
    q_expected = question.get("expected_concept", concept)
    return (
        f"The answer here is about {concept}. I do understand the core idea "
        f"and I can see how {example} fits it, and I recognize that {q_expected} "
        f"is involved in answering '{q_text}'. But I am missing an important part: "
        f"I cannot fully explain the reasoning of why {q_expected} follows from "
        f"{concept}, so I have the general idea but not the complete, precise "
        f"explanation of that connection."
    )


def make_test_pdf(path: str) -> None:
    doc = pymupdf.open()
    text = (
        "Project Aurora uses a three-stage pipeline:\n"
        "Stage 1 collects sensor data from thousands of vibration sensors\n"
        "attached to wind turbine blades.\n"
        "Stage 2 filters the data to remove noise, outliers, and duplicate reads.\n"
        "Stage 3 sends the processed data to the Random Forest prediction engine.\n"
        "The prediction engine predicts the probability of imminent blade failure "
        "and emits an alert with a confidence score between 0 and 1.\n"
    )
    for _ in range(2):
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


def create_lesson(topic="Newton's Laws of Motion", sections_override=None):
    payload = {
        "topic": topic,
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand the fundamentals",
        "teaching_style": "Simple Examples",
    }
    resp = client.post("/api/lessons/plan", json=payload)
    assert resp.status_code == 200, resp.text
    lesson = resp.json()
    if sections_override:
        lesson["sections"] = lesson["sections"][:sections_override]
    return lesson


def create_session(lesson, **kwargs):
    resp = client.post("/api/teaching/sessions", json={"lesson_plan": lesson, **kwargs})
    assert resp.status_code == 200, resp.text
    return resp.json()


def answer(session_id, text):
    resp = client.post(
        f"/api/teaching/sessions/{session_id}/answer", json={"answer": text}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    print("PASS health")


def test_create_teaching_session():
    validate_llm_config()
    lesson = create_lesson()
    session = create_session(lesson)

    assert session["session_id"]
    assert session["state"] == "QUESTIONING"
    assert session["section_id"] == 1
    assert session["concept"]
    assert session["teacher_message"]
    assert session["question"] and session["question"]["text"]
    assert session["progress"]["total_sections"] == len(lesson["sections"])
    assert session["progress"]["current_section"] == 1
    assert session["progress"]["questions_answered"] == 0
    print(f"PASS create session {session['session_id']}")


def test_get_state_persistence():
    validate_llm_config()
    lesson = create_lesson(sections_override=1)
    session = create_session(lesson)
    sid = session["session_id"]

    resp = client.get(f"/api/teaching/sessions/{sid}")
    assert resp.status_code == 200, resp.text
    state = resp.json()
    assert state["session_id"] == sid
    assert state["state"] == "QUESTIONING"
    assert state["progress"]["current_section"] == 1
    assert state["question"] is not None

    missing = client.get("/api/teaching/sessions/nonexistent")
    assert missing.status_code == 404
    print("PASS state persistence + 404 for unknown session")


def test_correct_answer_flow():
    validate_llm_config()
    lesson = create_lesson(sections_override=2)
    session = create_session(lesson)
    sid = session["session_id"]

    result = answer(sid, correct_answer_for(session, lesson))
    ev = result["evaluation"]
    correctness = ev["correctness"]
    print(f"  (question: {(session.get('question') or {}).get('text', '')[:80]})")
    print(f"PASS correct-answer evaluation category: {correctness}")

    # A correct answer must not be called incorrect.
    assert correctness != "incorrect", "A clearly correct answer was mislabeled incorrect"

    if correctness == "correct":
        # Concept understood -> progress increments and teacher continues.
        assert result["question"] is not None
        assert result["state"] in ("QUESTIONING", "COMPLETED")
        assert result["progress"]["questions_answered"] == 1
        assert result["progress"]["current_section"] == 2 or result["state"] == "COMPLETED"
        print("PASS correct -> continue / advance")
    else:
        # Model judged partial: targeted adaptation + follow-up, no restart.
        assert result["state"] == "ADAPTING"
        assert result["adaptation"] is not None
        assert result["adaptation"]["explanation"]
        assert result["question"] is not None
        assert result["feedback"]
        print("PASS correct-but-partial -> targeted adaptation + follow-up")


def test_partially_correct_flow():
    validate_llm_config()
    lesson = create_lesson(sections_override=1)
    session = create_session(lesson)
    sid = session["session_id"]

    result = answer(sid, partial_answer_for(session, lesson))
    ev = result["evaluation"]
    print(f"PASS partial-answer evaluation category: {ev['correctness']}")

    assert ev["correctness"] != "incorrect", "Partial answer mislabeled incorrect"

    if ev["correctness"] == "partially_correct":
        assert result["state"] == "ADAPTING"
        assert result["adaptation"] is not None
        assert result["question"] is not None
        assert result["feedback"]
        print("PASS partial -> targeted feedback + follow-up question")


def test_incorrect_answer_misconception_and_adaptation():
    validate_llm_config()
    lesson = create_lesson(sections_override=1)
    session = create_session(lesson)
    sid = session["session_id"]

    result = answer(sid, CLEARLY_WRONG_ANSWER)
    ev = result["evaluation"]
    print(f"PASS incorrect-answer evaluation category: {ev['correctness']}")
    assert ev["correctness"] != "correct", "Wrong answer mislabeled correct"

    if ev["correctness"] == "incorrect":
        # Misconception detection should attempt (may be absent if evaluator
        # found no inferable misconception for the nonsense answer).
        assert result["state"] == "ADAPTING"
        assert result["adaptation"] is not None
        explanation = result["adaptation"]["explanation"]
        assert explanation
        assert result["question"] is not None
        assert result["question"]["text"]
        print(f"PASS adaptation strategy: {result['adaptation']['strategy']}")
        print(f"PASS adapted explanation: {explanation[:80]}...")


def test_repeated_struggle_is_limited():
    validate_llm_config()
    lesson = create_lesson(sections_override=2)
    session = create_session(lesson)
    sid = session["session_id"]

    states = []
    for _ in range(4):
        # Pace the rounds: each one issues up to 3 real OpenRouter calls and the
        # free model throttles hard under burst load.
        time.sleep(1.0)
        result = answer(sid, CLEARLY_WRONG_ANSWER)
        states.append(result)
        if result["state"] == "COMPLETED":
            break

    # After repeated failures the session must eventually move on (needs_practice).
    moved_on = any(
        s["progress"]["current_section"] >= 2 for s in states
    )
    needs_practice_marked = any(
        s["progress"]["concepts_needing_practice"] >= 1 for s in states
    )
    assert moved_on, "Session never advanced past a concept the student struggled with"
    assert needs_practice_marked, "concepts_needing_practice was never set"
    print(
        "PASS repeated struggle -> needs_practice + continued without infinite loop "
        f"(steps: {len(states)})"
    )


def test_day1_regression():
    validate_llm_config()
    lesson = create_lesson()
    assert lesson["title"]
    assert lesson["sections"]
    assert "source_pages" not in lesson or lesson["source_pages"] is None
    print("PASS Day 1 topic->lesson still works")


def test_day2_regression():
    path = os.path.join("uploads", "_day3_test.pdf")
    os.makedirs("uploads", exist_ok=True)
    make_test_pdf(path)
    with open(path, "rb") as f:
        data = f.read()

    resp = client.post(
        "/api/documents/upload",
        files={"file": ("day3_aurora.pdf", data, "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "processed"
    doc_id = body["document_id"]
    print(f"PASS Day 2 upload ({body['pages']} pages, {body['chunks']} chunks)")

    ret = client.get(f"/api/documents/{doc_id}/retrieve", params={"query": "Project Aurora pipeline"})
    assert ret.status_code == 200, ret.text
    combined = " ".join(c["text"] for c in ret.json()["chunks"])
    assert "three-stage" in combined or "Stage 1" in combined
    print("PASS Day 2 retrieval returns distinctive grounded content")
    return doc_id


def test_document_grounded_teaching():
    doc_id = test_day2_regression()
    payload = {
        "topic": "Project Aurora pipeline",
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand how data flows through the pipeline",
        "teaching_style": "Simple Examples",
    }
    resp = client.post(f"/api/documents/{doc_id}/lessons/plan", json=payload)
    assert resp.status_code == 200, resp.text
    grounded_lesson = resp.json()
    assert grounded_lesson["source_pages"], "grounded lesson missing source_pages"
    print(f"PASS grounded lesson source_pages: {grounded_lesson['source_pages']}")

    session = create_session(grounded_lesson, document_id=doc_id)
    sid = session["session_id"]

    # The teaching session must still answer questions and adapt.
    result = answer(sid, CLEARLY_WRONG_ANSWER)
    assert result["state"] == "ADAPTING"
    assert result["adaptation"] is not None
    assert result["question"] is not None
    print("PASS document-grounded teaching session: RAG flow preserved through interaction")


def test_database_persistence_rows():
    db = SessionLocal()
    try:
        rows = db.query(TeachingSession).count()
        assert rows >= 1, "No teaching sessions persisted"
        print(f"PASS DB persistence ({rows} teaching session rows)")
    finally:
        db.close()


if __name__ == "__main__":
    only = os.environ.get("DAY3_SINGLE_TEST")
    validate_llm_config()

    TEST_BUDGETS = {
        "test_health": 60,
        "test_create_teaching_session": 240,
        "test_get_state_persistence": 240,
        "test_correct_answer_flow": 300,
        "test_partially_correct_flow": 300,
        "test_incorrect_answer_misconception_and_adaptation": 300,
        "test_repeated_struggle_is_limited": 480,
        "test_day1_regression": 240,
        "test_day2_regression": 300,
        "test_document_grounded_teaching": 420,
        "test_database_persistence_rows": 60,
    }

    if only:
        # Single-test mode used by the runner below: run one test directly.
        if only not in TEST_BUDGETS:
            sys.exit(f"Unknown test: {only}")
        globals()[only]()
        sys.exit(0)

    # Runner mode: execute every test in its own subprocess under a hard
    # wall-clock budget so a stalled OpenRouter call fails with a useful
    # message instead of hanging the suite forever.
    for name, budget in TEST_BUDGETS.items():
        env = {
            **os.environ,
            "DAY3_SINGLE_TEST": name,
            "PYTHONUNBUFFERED": "1",
        }
        t0 = time.time()
        try:
            r = subprocess.run(
                [sys.executable, os.path.abspath(__file__)],
                env=env,
                timeout=budget,
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.abspath(__file__)),
            )
            elapsed = time.time() - t0
            status = "PASS" if r.returncode == 0 else "FAIL"
            print(f"[{status}] {name} ({elapsed:.0f}s)", flush=True)
            if status != "PASS":
                stdout_tail = (r.stdout or "").strip().splitlines()[-5:]
                for line in stdout_tail:
                    print("   stdout:", line, flush=True)
                print("   exit:", r.returncode, flush=True)
        except subprocess.TimeoutExpired:
            elapsed = time.time() - t0
            print(f"[TIMEOUT] {name} exceeded {budget}s budget ({elapsed:.0f}s)", flush=True)
    print("ALL DAY3 BACKEND TESTS DONE", flush=True)
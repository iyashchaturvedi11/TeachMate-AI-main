"""Live HTTP end-to-end test against a running backend on 127.0.0.1:8000."""
import json
import os
import urllib.parse
import urllib.request
import uuid

BASE = "http://127.0.0.1:8000"
PDF = os.path.join("uploads", "live_test.pdf")


def multipart_upload(url, path, field="file", content_type="application/pdf"):
    boundary = "----Boundary" + uuid.uuid4().hex
    fname = os.path.basename(path)
    with open(path, "rb") as f:
        data = f.read()
    body = bytearray()
    body.extend(("--" + boundary + "\r\n").encode())
    header = 'Content-Disposition: form-data; name="{}"; filename="{}"\r\n'.format(field, fname)
    body.extend(header.encode())
    body.extend(("Content-Type: " + content_type + "\r\n\r\n").encode())
    body.extend(data)
    body.extend(("\r\n--" + boundary + "--\r\n").encode())

    req = urllib.request.Request(url, data=bytes(body), method="POST")
    req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.status, json.loads(resp.read().decode())


def post_json(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.status, json.loads(resp.read().decode())


def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.status, json.loads(resp.read().decode())


status, up = multipart_upload(BASE + "/api/documents/upload", PDF)
print("UPLOAD status", status, "body", up)
doc_id = up["document_id"]

status, ret = get_json(BASE + "/api/documents/%d/retrieve?query=%s&top_k=5" % (doc_id, urllib.parse.quote("Project Aurora pipeline")))
print("RETRIEVE status", status)
print("RETRIEVE top chunk page:", ret["chunks"][0]["page_number"], "score:", round(ret["chunks"][0]["score"], 3))
combined = " ".join(c["text"] for c in ret["chunks"])

payload = {
    "topic": "Project Aurora pipeline",
    "level": "beginner",
    "language": "English",
    "duration_minutes": 10,
    "objective": "understand the three stage pipeline",
    "teaching_style": "Simple Examples",
}
status, lesson = post_json(BASE + "/api/documents/%d/lessons/plan" % doc_id, payload)
print("LESSON status", status)
print("LESSON title:", lesson.get("title"))
print("LESSON source_pages:", lesson.get("source_pages"))
overview = lesson.get("overview", "").lower()
print("LESSON overview references aurora/pipeline:", "aurora" in overview or "pipeline" in overview)

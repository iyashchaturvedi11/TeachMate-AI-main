import sys
sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app, raise_server_exceptions=False)

payload = {
    'topic': "Newton's Laws of Motion",
    'level': 'beginner',
    'language': 'English',
    'duration_minutes': 10,
    'objective': 'fund',
    'teaching_style': 'Simple Examples',
}
r = client.post('/api/lessons/plan', json=payload)
print('LESSON:', r.status_code)
lesson = r.json()
lesson['sections'] = lesson['sections'][:2]
print('SECTION 1:', lesson['sections'][0]['title'], '|', lesson['sections'][0]['concept'])
print('S1 INTERACTION:', lesson['sections'][0].get('interaction'))

r = client.post('/api/teaching/sessions', json={'lesson_plan': lesson})
print('SESSION:', r.status_code)
if r.status_code != 200:
    print(r.text[:1500])
    sys.exit()
session = r.json()
sid = session['session_id']
print('Q1:', session['question'])

idx = session['progress']['current_section'] - 1
sec = lesson['sections'][idx]
concept = sec.get('concept', '')
example = sec.get('example', '')
expected = sec.get('interaction', {}).get('expected_concept', concept)
answer = (
    'The correct explanation is that ' + expected + '. To be more precise: ' + concept +
    ' Consider the example: ' + example +
    ' Applying this directly to the question shows that objects resist changes to their state of motion, and '
    'without a net force the observed behavior follows exactly from that principle.'
)
print('ANSWER:', answer)
r = client.post('/api/teaching/sessions/' + sid + '/answer', json={'answer': answer})
print('ANSWER RESP:', r.status_code)
print(r.text[:2500])
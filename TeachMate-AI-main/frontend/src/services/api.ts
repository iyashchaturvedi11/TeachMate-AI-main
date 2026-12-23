import {
  LessonPlan,
  LessonPlanRequest,
  DocumentUploadResult,
  TeacherMessage,
  AvatarTalkResponse,
  VisualResponse,
} from '../types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = 'Something went wrong. Please try again.'
    try {
      const errorData = await response.json()
      if (errorData.detail) {
        message = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail)
      }
    } catch {
      // fall back to default message
    }
    throw new Error(message)
  }
  return response.json()
}

export async function getHealth(): Promise<{ status: string }> {
  const response = await fetch(`${API_BASE_URL}/api/health`)
  return handleResponse(response)
}

export async function createLessonPlan(request: LessonPlanRequest): Promise<LessonPlan> {
  const response = await fetch(`${API_BASE_URL}/api/lessons/plan`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  })
  return handleResponse<LessonPlan>(response)
}

export async function uploadDocument(file: File): Promise<DocumentUploadResult> {
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch(`${API_BASE_URL}/api/documents/upload`, {
    method: 'POST',
    body: formData,
  })
  return handleResponse<DocumentUploadResult>(response)
}

export async function createDocumentLessonPlan(
  documentId: number,
  request: LessonPlanRequest,
): Promise<LessonPlan> {
  const response = await fetch(`${API_BASE_URL}/api/documents/${documentId}/lessons/plan`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  })
  return handleResponse<LessonPlan>(response)
}

export async function createTeachingSession(lessonPlan: LessonPlan): Promise<TeacherMessage> {
  const response = await fetch(`${API_BASE_URL}/api/teaching/sessions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ lesson_plan: lessonPlan }),
  })
  return handleResponse<TeacherMessage>(response)
}

export async function getTeachingState(sessionId: string): Promise<TeacherMessage> {
  const response = await fetch(`${API_BASE_URL}/api/teaching/sessions/${encodeURIComponent(sessionId)}`, {
    headers: {
      'Content-Type': 'application/json',
    },
  })
  return handleResponse<TeacherMessage>(response)
}

export async function submitTeachingAnswer(sessionId: string, answer: string): Promise<TeacherMessage> {
  const response = await fetch(`${API_BASE_URL}/api/teaching/sessions/${encodeURIComponent(sessionId)}/answer`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ answer }),
  })
  return handleResponse<TeacherMessage>(response)
}

export async function generateAvatarTalk(
  sessionId: string,
  text: string,
  signal?: AbortSignal,
): Promise<AvatarTalkResponse> {
  const response = await fetch(`${API_BASE_URL}/api/teaching/sessions/${encodeURIComponent(sessionId)}/avatar/talk`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ text }),
    signal,
  })
  return handleResponse<AvatarTalkResponse>(response)
}

export async function generateVisual(
  sessionId: string,
  teacherMessage?: string,
  signal?: AbortSignal,
): Promise<VisualResponse> {
  const response = await fetch(`${API_BASE_URL}/api/teaching/sessions/${encodeURIComponent(sessionId)}/visual`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ teacher_message: teacherMessage || '' }),
    signal,
  })
  return handleResponse<VisualResponse>(response)
}
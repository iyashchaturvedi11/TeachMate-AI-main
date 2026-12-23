export type LearningLevel = 'beginner' | 'intermediate' | 'advanced'
export type LearningLanguage = 'English' | 'Hindi' | 'Hinglish'
export type TeachingStyle = 'Simple Examples' | 'Visual' | 'Practical' | 'Interview' | 'Conceptual'

export interface Interaction {
  type: string
  question: string
  expected_concept: string
}

export interface Section {
  section_id: number
  title: string
  duration_minutes: number
  concept: string
  explanation_goal: string
  example: string
  visual_type: string
  interaction: Interaction
}

export interface LessonPlan {
  title: string
  overview: string
  target_level: string
  language: string
  duration_minutes: number
  learning_objectives: string[]
  sections: Section[]
  source_pages?: number[]
}

export interface LessonPlanRequest {
  topic: string
  level: LearningLevel
  language: LearningLanguage
  duration_minutes: number
  objective: string
  teaching_style: TeachingStyle
}

export interface DocumentUploadResult {
  document_id: number
  filename: string
  status: string
  pages: number
  chunks: number
}

export interface RetrievedChunk {
  document_id: number
  chunk_id: number
  chunk_index: number
  page_number: number
  text: string
  score: number
}

export type TeachingState =
  | 'INTRODUCTION'
  | 'EXPLAINING'
  | 'QUESTIONING'
  | 'EVALUATING'
  | 'ADAPTING'
  | 'CONTINUING'
  | 'COMPLETED'

export type CorrectnessLevel = 'correct' | 'partially_correct' | 'incorrect'

export interface MisconceptionInfo {
  detected: boolean
  description?: string | null
  related_concept?: string | null
}

export interface EvaluationResult {
  correctness: CorrectnessLevel
  confidence: number
  reasoning_quality: string
  misconception: MisconceptionInfo | null
  missing_concepts: string[]
  feedback: string
  recommended_action: string
}

export interface AdaptationInfo {
  strategy: string
  reason: string
  explanation: string
}

export interface ProgressInfo {
  current_section: number
  total_sections: number
  current_section_title: string
  concepts_understood: number
  concepts_needing_practice: number
  questions_answered: number
  adaptations_used: number
}

export interface QuestionInfo {
  text: string
  type: string
  expected_concept: string
}

export interface TeacherMessage {
  session_id: string
  state: TeachingState
  section_id: number
  section_title: string
  concept: string
  visual_type?: string
  teacher_message: string
  question: QuestionInfo | null
  feedback: string | null
  evaluation: EvaluationResult | null
  adaptation: AdaptationInfo | null
  progress: ProgressInfo
}

export type AvatarTalkStatus = 'ready' | 'processing' | 'not_configured' | 'insufficient_credits' | 'error'

export interface AvatarTalkResponse {
  status: AvatarTalkStatus
  url: string | null
  provider?: string | null
  reason?: string | null
}

export type VisualStatus = 'ready' | 'unavailable'

export interface VisualResponse {
  status: VisualStatus
  visual_type: string
  svg: string | null
}
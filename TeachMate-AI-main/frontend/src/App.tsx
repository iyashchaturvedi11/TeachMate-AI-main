import { Fragment, useEffect, useState } from 'react'
import { createLessonPlan, createDocumentLessonPlan, createTeachingSession, submitTeachingAnswer } from './services/api'
import { LessonPlan, LessonPlanRequest, DocumentUploadResult, TeacherMessage } from './types'
import LessonPlanView from './components/LessonPlan/LessonPlanCard'
import DocumentUpload from './components/DocumentUpload'
import TeachingSessionView from './components/Teaching/TeachingSessionView'

interface FormData {
  topic: string
  level: string
  language: string
  duration_minutes: number
  objective: string
  teaching_style: string
}

const INITIAL_FORM: FormData = {
  topic: '',
  level: 'beginner',
  language: 'English',
  duration_minutes: 10,
  objective: '',
  teaching_style: 'Simple Examples',
}

function Spinner({ label }: { label: string }) {
  return (
    <>
      <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
      </svg>
      <span>{label}</span>
    </>
  )
}

function SparkleIcon({ className }: { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 2l2.1 6.9L21 11l-6.9 2.1L12 20l-2.1-6.9L3 11l6.9-2.1L12 2z" />
    </svg>
  )
}

function App() {
  const [form, setForm] = useState<FormData>(INITIAL_FORM)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lessonPlan, setLessonPlan] = useState<LessonPlan | null>(null)
  const [activeDoc, setActiveDoc] = useState<DocumentUploadResult | null>(null)
  const [teachingSession, setTeachingSession] = useState<TeacherMessage | null>(null)
  const [startingLesson, setStartingLesson] = useState(false)

  useEffect(() => {
    window.document.title = 'Learning Brains AI Teacher - Learn Anything'
  }, [])

  const handleChange = (field: keyof FormData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const val: FormData[keyof FormData] =
      field === 'duration_minutes' ? Number(e.target.value) : e.target.value
    setForm(prev => ({ ...prev, [field]: val }))
  }

  const buildRequest = (): LessonPlanRequest => ({
    topic: form.topic.trim(),
    level: form.level as LessonPlanRequest['level'],
    language: form.language as LessonPlanRequest['language'],
    duration_minutes: form.duration_minutes,
    objective: form.objective.trim(),
    teaching_style: form.teaching_style as LessonPlanRequest['teaching_style'],
  })

  const runCreateLesson = async () => {
    setLoading(true)
    setError(null)
    setLessonPlan(null)

    const request = buildRequest()
    try {
      const plan = activeDoc
        ? await createDocumentLessonPlan(activeDoc.document_id, request)
        : await createLessonPlan(request)
      setLessonPlan(plan)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create lesson plan. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault()
    if (loading) return
    void runCreateLesson()
  }

  const handleDocumentReady = (doc: DocumentUploadResult | null) => {
    setActiveDoc(doc)
    setLessonPlan(null)
    setTeachingSession(null)
    setError(null)
  }

  const handleStartLearning = async () => {
    if (!lessonPlan || startingLesson) return
    setStartingLesson(true)
    setError(null)
    try {
      const session = await createTeachingSession(lessonPlan)
      setTeachingSession(session)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start the lesson. Please try again.')
    } finally {
      setStartingLesson(false)
    }
  }

  const handleSubmitAnswer = async (answer: string): Promise<TeacherMessage> => {
    if (!teachingSession) throw new Error('No active teaching session.')
    return submitTeachingAnswer(teachingSession.session_id, answer)
  }

  const handleExitTeaching = () => {
    setTeachingSession(null)
  }

  const handleStartNewLesson = () => {
    setTeachingSession(null)
    setLessonPlan(null)
    setActiveDoc(null)
    setError(null)
    setForm(INITIAL_FORM)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const isDocumentMode = !!activeDoc

  return (
    <div className="min-h-screen flex flex-col">
      {/* Ambient background — always-on, subtle, decorative. */}
      <div className="tm-bg-orbs" aria-hidden="true">
        <div className="tm-grid" />
        <div className="tm-orb tm-orb-1" />
        <div className="tm-orb tm-orb-2" />
        <div className="tm-orb tm-orb-3" />
      </div>

      {/* App header — frosted glass, elegant, calm. */}
      <header className="tm-glass sticky top-0 z-30">
        <div className="max-w-4xl mx-auto px-4 sm:px-6">
          <div className="flex items-center justify-between gap-4 py-3.5">
            <div className="flex items-center gap-3">
              <div className="flex items-center justify-center w-11 h-11 rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-lg shadow-indigo-500/25">
                <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 14l9-5-9-5-9 5 9 5z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 14v7m-5-12v3a3 3 0 106 0v-3" />
                </svg>
              </div>
              <div>
                <h1 className="text-lg sm:text-xl font-bold tracking-tight text-slate-900">Learning Brains AI Teacher</h1>
                <p className="text-xs sm:text-sm text-slate-500 leading-tight">Learn anything with a teacher that adapts to you.</p>
              </div>
            </div>

            <div className="hidden sm:flex items-center gap-2 tm-chip bg-emerald-50 text-emerald-700 border border-emerald-100">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
              </span>
              Learning Brains AI Teacher
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 sm:px-6 py-8 sm:py-10">
        {teachingSession ? (
          <TeachingSessionView
            initialMessage={teachingSession}
            teachingStyle={form.teaching_style}
            onSubmitAnswer={handleSubmitAnswer}
            onExit={handleExitTeaching}
            onStartNewLesson={handleStartNewLesson}
          />
        ) : lessonPlan ? (
          <div className="tm-rise">
            <LessonPlanView plan={lessonPlan} />
            <div className="flex flex-col items-center gap-3 py-8">
              <button
                type="button"
                onClick={handleStartLearning}
                disabled={startingLesson}
                className="tm-btn-primary w-full sm:w-auto sm:min-w-72 px-10 py-4 text-lg rounded-2xl"
              >
                {startingLesson ? (
                  <Spinner label="Starting your lesson…" />
                ) : (
                  <>
                    Start Learning
                    <span aria-hidden="true">→</span>
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={() => {
                  setLessonPlan(null)
                  window.scrollTo({ top: 0, behavior: 'smooth' })
                }}
                className="text-sm text-slate-500 hover:text-slate-700 hover:underline underline-offset-4 transition-colors"
              >
                Start over with a different topic
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* Hero — the product introduction. */}
            <section className="text-center mb-10 sm:mb-12 px-2 tm-rise">
              <div className="inline-flex items-center gap-1.5 tm-chip bg-white/80 text-indigo-600 border border-indigo-200/80 shadow-sm mb-5">
                <SparkleIcon className="h-3.5 w-3.5" />
                TEACHMATE AI · Your AI study companion
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-extrabold tracking-tight text-slate-900 leading-[1.08]">
                Your AI teacher,
                <span className="block" />
                <span className="bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 bg-clip-text text-transparent">
                  built around{' '}
                  <span className="underline decoration-indigo-300 decoration-4 underline-offset-8">
                    you
                  </span>
                  .
                </span>
              </h2>
              <p className="mt-4 text-base sm:text-lg text-slate-600 max-w-xl mx-auto leading-relaxed">
                Learn anything with explanations that adapt as you learn.
              </p>

              {/* Feature chips — what TeachMate actually does. */}
              <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
                <span className="tm-chip bg-indigo-50 text-indigo-700 border border-indigo-100 border-b-indigo-200/70 shadow-sm">✦ Adaptive teaching</span>
                <span className="tm-chip bg-violet-50 text-violet-700 border border-violet-100 border-b-violet-200/70 shadow-sm">✦ Visual explanations</span>
                <span className="tm-chip bg-fuchsia-50 text-fuchsia-700 border border-fuchsia-100 border-b-fuchsia-200/70 shadow-sm">✦ Personalized questions</span>
              </div>

              {/* Adaptive learning journey — a compact, honest story of the product. */}
              <div className="mt-8 mx-auto max-w-2xl rounded-2xl bg-white/75 backdrop-blur-sm border border-indigo-100/90 px-5 py-4 shadow-sm">
                <p className="text-xs font-semibold uppercase tracking-widest text-indigo-500 mb-3">
                  Your AI teacher adapts as you learn
                </p>
                <ol className="flex items-center gap-1" aria-hidden="true">
                  {['Understand', 'Explain', 'Practice', 'Adapt'].map((s, i) => (
                    <Fragment key={s}>
                      <li className="flex flex-col items-center gap-1.5 w-16 sm:w-20">
                        <span className="flex items-center justify-center w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white text-xs font-bold shadow-sm shadow-indigo-500/30">
                          {i + 1}
                        </span>
                        <span className="text-[10px] sm:text-xs font-medium text-slate-500">{s}</span>
                      </li>
                      {i < 3 && (
                        <li className="flex-1 flex items-center justify-center" aria-hidden="true">
                          <span className="w-full max-w-10 h-px bg-indigo-200 translate-y-[-9px]" />
                        </li>
                      )}
                    </Fragment>
                  ))}
                </ol>
              </div>
            </section>

            <div className="grid gap-6">
              <DocumentUpload onDocumentReady={handleDocumentReady} />

              <div className="relative flex items-center gap-4" aria-hidden="true">
                <div className="h-px flex-1 bg-gradient-to-r from-transparent via-indigo-200 to-indigo-100" />
                <span className="text-xs font-semibold uppercase tracking-widest text-indigo-400">or start from a topic</span>
                <div className="h-px flex-1 bg-gradient-to-l from-transparent via-indigo-200 to-indigo-100" />
              </div>

              {/* Lesson creation card — glassy surface with a subtle gradient border. */}
              <div className="tm-glass-form relative overflow-hidden">
                <div className="pointer-events-none absolute -top-20 -right-20 w-56 h-56 rounded-full bg-violet-400/25 blur-3xl" aria-hidden="true" />
                <div className="relative p-6 sm:p-8">
                <form onSubmit={(e) => handleSubmit(e)} className="space-y-6">
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-2" htmlFor="topic-input">
                      {isDocumentMode ? 'What do you want to learn from this material?' : 'Topic'}
                    </label>
                    <input
                      id="topic-input"
                      type="text"
                      value={form.topic}
                      onChange={handleChange('topic')}
                      placeholder={isDocumentMode ? "e.g. the three-stage pipeline" : "e.g. Newton's Laws of Motion"}
                      className="tm-input text-base sm:text-lg"
                      required
                      autoFocus
                    />
                  </div>

                  <div className="grid sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2" htmlFor="level-select">Level</label>
                      <select id="level-select" value={form.level} onChange={handleChange('level')} className="tm-select">
                        <option value="beginner">Beginner</option>
                        <option value="intermediate">Intermediate</option>
                        <option value="advanced">Advanced</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2" htmlFor="style-select">Teaching style</label>
                      <select id="style-select" value={form.teaching_style} onChange={handleChange('teaching_style')} className="tm-select">
                        <option value="Simple Examples">Simple Examples</option>
                        <option value="Visual">Visual</option>
                        <option value="Practical">Practical</option>
                        <option value="Interview">Interview</option>
                        <option value="Conceptual">Conceptual</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2" htmlFor="duration-select">Learning time</label>
                      <select id="duration-select" value={form.duration_minutes} onChange={handleChange('duration_minutes')} className="tm-select">
                        <option value={5}>5 minutes</option>
                        <option value={10}>10 minutes</option>
                        <option value={20}>20 minutes</option>
                        <option value={30}>30 minutes</option>
                        <option value={60}>60 minutes</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2" htmlFor="language-select">Language</label>
                      <select id="language-select" value={form.language} onChange={handleChange('language')} className="tm-select">
                        <option value="English">English</option>
                        <option value="Hindi">Hindi</option>
                        <option value="Hinglish">Hinglish</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2" htmlFor="objective-input">Learning objective <span className="text-slate-400 normal-case font-normal">(optional)</span></label>
                    <input
                      id="objective-input"
                      type="text"
                      value={form.objective}
                      onChange={handleChange('objective')}
                      placeholder="e.g. understand the fundamentals"
                      className="tm-input"
                    />
                  </div>

                  {error && (
                    <div className="tm-err tm-rise" role="alert">
                      <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                      </svg>
                      <div>
                        <p className="font-semibold">Something went wrong — let&apos;s try that again.</p>
                        <p className="mt-0.5 text-sm">{error}</p>
                      </div>
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={loading || !form.topic.trim()}
                    className="tm-btn-glow tm-btn-primary w-full py-4 text-lg rounded-xl"
                  >
                    {loading ? (
                      <Spinner label="Preparing your lesson…" />
                    ) : (
                      <>
                        {isDocumentMode ? 'Teach Me from This Material' : 'Start Learning'}
                        <span aria-hidden="true">→</span>
                      </>
                    )}
                  </button>
                  <p className="text-xs text-center text-slate-400">
                    Free · No sign-up · Powered by your AI teacher
                  </p>
                </form>
                </div>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  )
}

export default App
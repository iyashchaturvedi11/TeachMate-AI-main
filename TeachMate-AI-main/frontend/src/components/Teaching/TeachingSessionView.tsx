import { useCallback, useEffect, useRef, useState } from 'react'
import {
  TeacherMessage,
  CorrectnessLevel,
} from '../../types'
import TeacherAvatar from '../Avatar/TeacherAvatar'
import VisualTeaching from './VisualTeaching'

interface Props {
  initialMessage: TeacherMessage
  teachingStyle?: string
  onSubmitAnswer: (answer: string) => Promise<TeacherMessage>
  onExit: () => void
  onStartNewLesson: () => void
}

function CheckIcon({ className }: { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path fillRule="evenodd" d="M2.25 12c0-5.385 4.365-9.75 9.75-9.75s9.75 4.365 9.75 9.75-4.365 9.75-9.75 9.75S2.25 17.385 2.25 12zm13.36-1.814a.75.75 0 10-1.22-.872l-3.236 4.53L9.53 12.22a.75.75 0 00-1.06 1.06l2.25 2.25a.75.75 0 001.14-.094l3.75-5.25z" clipRule="evenodd" />
    </svg>
  )
}

function ArrowUpIcon({ className }: { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path fillRule="evenodd" d="M11.47 7.72a.75.75 0 011.06 0l7.5 7.5a.75.75 0 11-1.06 1.06L12 9.31l-6.97 6.97a.75.75 0 01-1.06-1.06l7.5-7.5z" clipRule="evenodd" />
    </svg>
  )
}

function LightbulbIcon({ className }: { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 18v-5.25m0 0a6.01 6.01 0 001.5-.189m-1.5.189a6.01 6.01 0 01-1.5-.189m3.75 7.478a12.06 12.06 0 01-4.5 0m3.75 2.383a14.406 14.406 0 01-3 0M14.25 18v-.192c0-.983.658-1.823 1.508-2.316a7.5 7.5 0 10-7.517 0c.85.493 1.509 1.333 1.509 2.316V18" />
    </svg>
  )
}

function FeedbackCard({ message }: { message: TeacherMessage }) {
  const correctness: CorrectnessLevel | null = message.evaluation?.correctness ?? null
  const config =
    correctness === 'correct'
      ? {
          icon: CheckIcon,
          title: 'Nice! You got it.',
          box: 'border-emerald-200 bg-emerald-50 ring-1 ring-emerald-200 shadow-[0_16px_36px_-24px_rgba(16,185,129,0.55)]',
          titleColor: 'text-emerald-700',
          iconColor: 'text-emerald-600',
        }
      : correctness === 'partially_correct'
        ? {
            icon: ArrowUpIcon,
            title: 'Almost there — let\u2019s sharpen that idea.',
            box: 'border-amber-200 bg-amber-50 ring-1 ring-amber-200',
            titleColor: 'text-amber-700',
            iconColor: 'text-amber-600',
          }
        : {
            icon: LightbulbIcon,
            title: 'Let\u2019s look at it another way.',
            box: 'border-rose-200 bg-rose-50 ring-1 ring-rose-200',
            titleColor: 'text-rose-700',
            iconColor: 'text-rose-600',
          }
  const Icon = config.icon

  return (
    <div className={`tm-rise mb-4 rounded-2xl border px-5 py-4 ${config.box}`} role="status">
      <p className={`flex items-center gap-2 font-semibold ${config.titleColor}`}>
        <Icon className={`h-5 w-5 shrink-0 ${config.iconColor}`} />
        <span className="text-sm sm:text-base">{config.title}</span>
      </p>
      {message.feedback && (
        <p className="text-slate-700 text-sm leading-relaxed mt-1.5">{message.feedback}</p>
      )}
    </div>
  )
}

export default function TeachingSessionView({ initialMessage, teachingStyle, onSubmitAnswer, onExit, onStartNewLesson }: Props) {
  const [current, setCurrent] = useState<TeacherMessage>(initialMessage)
  const [answer, setAnswer] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [adapting, setAdapting] = useState<TeacherMessage | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  // Visual style orchestration: for a Visual lesson we hold the teacher's
  // voice until the visual for the current section is ready (or has failed).
  // Non-visual styles never wait and always play immediately.
  const isVisualStyle = (teachingStyle || '').trim().toLowerCase() === 'visual'
  const [visualReady, setVisualReady] = useState<boolean>(!isVisualStyle)
  const sectionKey = `${current.session_id}:${current.section_id}`

  // The question is revealed only after the current teacher presentation
  // settles (voice finished / unavailable / safety failsafe inside the avatar).
  const [teacherPresented, setTeacherPresented] = useState(false)

  useEffect(() => {
    setTeacherPresented(false)
  }, [current])

  useEffect(() => {
    // Reset the gate only when the section changes — that is when a new visual
    // is generated. Within the same section (e.g. adaptive feedback) the visual
    // is already cached and shown, so speech may proceed immediately.
    setVisualReady(!isVisualStyle)
  }, [sectionKey, isVisualStyle])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [current, adapting])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!answer.trim() || submitting || current.state === 'COMPLETED') return
    setSubmitting(true)
    setError(null)
    setAdapting(null)
    try {
      const next = await onSubmitAnswer(answer.trim())
      setCurrent(next)
      if (next.state === 'ADAPTING') {
        setAdapting(next)
      } else {
        setAdapting(null)
      }
      setAnswer('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit your answer. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const isCompleted = current.state === 'COMPLETED'
  const { progress } = current

  const showTeacherCard = !!current.teacher_message
  const showFeedback = current.state === 'ADAPTING' && !!current.feedback
  const showQuestion = (isVisualStyle ? visualReady : true) && teacherPresented && !!current.question && !isCompleted
  const presentationReady = !isVisualStyle || visualReady
  const showVisual = isVisualStyle && !!current.visual_type && !isCompleted

  const handleVisualReady = useCallback(() => setVisualReady(true), [])
  const handleTeacherPresented = useCallback(() => setTeacherPresented(true), [])

  const totalSections = Math.max(progress.total_sections, 1)

  return (
    <div className="max-w-3xl mx-auto px-0 sm:px-4 py-2 sm:py-8">
      <div className="tm-card overflow-hidden">
        {/* Session header */}
        <div className="bg-gradient-to-r from-indigo-600 via-indigo-600 to-violet-600 text-white px-5 sm:px-7 py-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex items-center justify-center w-11 h-11 rounded-2xl bg-white/15 shrink-0">
              <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
              </svg>
            </div>
            <div className="min-w-0">
              <h2 className="text-base sm:text-lg font-bold leading-tight">AI Teacher</h2>
              <p className="text-xs text-indigo-100 truncate">{progress.current_section_title}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onExit}
            className="tm-btn-ghost px-4 py-2 text-sm shrink-0"
          >
            Exit
          </button>
        </div>

        {/* Progress — where the learner is and what remains. */}
        {!isCompleted && (
          <div className="px-5 sm:px-7 pt-5 pb-2 border-b border-indigo-100/70 bg-indigo-50/40">
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-sm mb-2.5">
              <span className="font-semibold text-slate-800">
                Section {progress.current_section} of {progress.total_sections}
              </span>
              <div className="flex flex-wrap items-center gap-3">
                <span className="inline-flex items-center gap-1.5 text-emerald-700">
                  <CheckIcon className="h-4 w-4" />
                  Understood: {progress.concepts_understood}
                </span>
                <span className="inline-flex items-center gap-1.5 text-amber-700">
                  <ArrowUpIcon className="h-4 w-4" />
                  Needs practice: {progress.concepts_needing_practice}
                </span>
              </div>
            </div>
            <div className="flex items-center gap-1.5" aria-label={`Section ${progress.current_section} of ${progress.total_sections}`}>
              {Array.from({ length: progress.total_sections }, (_, i) => {
                const isActive = i + 1 === progress.current_section
                const isDone = i + 1 < progress.current_section
                return (
                  <span
                    key={i}
                    className={`h-2 rounded-full transition-all duration-500 ${
                      isActive
                        ? 'w-8 bg-gradient-to-r from-indigo-500 to-violet-500'
                        : isDone
                          ? 'w-2 bg-indigo-300'
                          : 'w-2 bg-indigo-200/70'
                    }`}
                  />
                )
              })}
            </div>
            <div className="h-1.5 bg-indigo-100/70 rounded-full overflow-hidden mt-2.5" aria-hidden="true">
              <div
                className="h-full bg-gradient-to-r from-indigo-500 to-violet-500 rounded-full transition-all duration-700"
                style={{ width: `${(progress.current_section / totalSections) * 100}%` }}
              />
            </div>
          </div>
        )}

        <div className="p-5 sm:p-7">
          {showTeacherCard && (
            <TeacherAvatar
              message={current.teacher_message}
              play={presentationReady}
              onPresented={handleTeacherPresented}
            />
          )}

          {showVisual && (
            <VisualTeaching
              sessionId={current.session_id}
              sectionId={current.section_id}
              visualType={current.visual_type || ''}
              teacherMessage={current.teacher_message}
              onReady={handleVisualReady}
            />
          )}

          {showFeedback && <FeedbackCard message={current} />}

          {adapting && adapting.adaptation && (
            <div className="tm-rise mb-4 rounded-2xl border border-violet-200 bg-violet-50 px-5 py-4">
              <p className="flex items-center gap-2 font-semibold text-violet-800 text-sm sm:text-base">
                <LightbulbIcon className="h-5 w-5 shrink-0 text-violet-600" />
                Let&apos;s try a different approach
              </p>
              <p className="text-slate-700 text-sm leading-relaxed mt-1.5">
                {adapting.adaptation.explanation}
              </p>
            </div>
          )}

          {showQuestion && (
            <form onSubmit={handleSubmit} className="tm-rise mt-6 rounded-3xl border border-indigo-100 bg-gradient-to-br from-white via-indigo-50/60 to-violet-50/60 p-5 sm:p-6 shadow-sm">
              <div className="flex items-center justify-between gap-3 mb-3">
                <div className="flex items-center gap-2">
                  <span className="tm-chip bg-violet-100 text-violet-700 border border-violet-200">
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                    </svg>
                    Your turn
                  </span>
                  <span className="text-xs text-slate-400">Answer in your own words</span>
                </div>
              </div>

              <div className="rounded-2xl bg-white/95 border border-indigo-100 px-5 py-4 text-slate-900 text-base sm:text-lg font-medium leading-relaxed shadow-sm ring-1 ring-indigo-100/60">
                {current.question?.text}
              </div>

              <label className="block text-sm font-semibold text-slate-700 mt-5 mb-2" htmlFor="answer-input">
                Your answer
              </label>
              <textarea
                id="answer-input"
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                placeholder="Type your answer here…"
                rows={3}
                disabled={submitting}
                className="tm-input disabled:opacity-50 resize-y"
              />

              {error && (
                <div className="tm-err mt-3" role="alert">
                  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                  </svg>
                  <div>
                    <p className="font-semibold">We couldn&apos;t check that answer.</p>
                    <p className="mt-0.5 text-sm">{error}</p>
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={!answer.trim() || submitting}
                className="tm-btn-primary w-full mt-4 py-3.5 text-base"
              >
                {submitting ? (
                  <>
                    <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    Checking your answer…
                  </>
                ) : (
                  <>
                    Submit Answer
                    <span aria-hidden="true">→</span>
                  </>
                )}
              </button>
            </form>
          )}

          {isCompleted && <CompletionSummary message={current} onStartNewLesson={onStartNewLesson} />}
          <div ref={bottomRef} />
        </div>
      </div>
    </div>
  )
}

function CompletionSummary({ message, onStartNewLesson }: { message: TeacherMessage, onStartNewLesson: () => void }) {
  const { progress } = message
  const hasWeakConcepts = progress.concepts_needing_practice > 0

  return (
    <div className="relative text-center py-4 sm:py-8">
      <div className="pointer-events-none absolute left-1/2 top-8 -translate-x-1/2 w-80 h-80 rounded-full bg-gradient-to-br from-indigo-200/50 to-violet-200/40 blur-3xl" aria-hidden="true" />
      <div className="tm-rise relative mx-auto mb-4 flex items-center justify-center w-20 h-20 rounded-full bg-gradient-to-br from-emerald-100 to-teal-100 text-emerald-600 ring-4 ring-white shadow-lg shadow-emerald-500/20">
        <span className="text-4xl" aria-hidden="true">🎉</span>
      </div>
      <h3 className="relative text-2xl sm:text-3xl font-extrabold text-slate-900 mb-2">Lesson Complete</h3>
      <p className="relative text-slate-600 text-base sm:text-lg leading-relaxed mb-3 max-w-xl mx-auto">
        You made it through this lesson.
      </p>

      {message.teacher_message && (
        <p className="relative text-sm text-slate-500 italic leading-relaxed max-w-xl mx-auto mb-7">{message.teacher_message}</p>
      )}

      <div className="relative mx-auto grid grid-cols-2 max-w-md gap-3">
        <div className="rounded-2xl border border-emerald-100 bg-emerald-50 p-4 transition-transform duration-200 hover:-translate-y-0.5">
          <p className="text-2xl font-extrabold text-emerald-700">{progress.concepts_understood}</p>
          <p className="text-xs text-emerald-800 mt-0.5">Concepts understood</p>
        </div>
        <div className="rounded-2xl border border-amber-100 bg-amber-50 p-4 transition-transform duration-200 hover:-translate-y-0.5">
          <p className="text-2xl font-extrabold text-amber-700">{progress.concepts_needing_practice}</p>
          <p className="text-xs text-amber-800 mt-0.5">Like to practice</p>
        </div>
        <div className="rounded-2xl border border-indigo-100 bg-indigo-50 p-4 transition-transform duration-200 hover:-translate-y-0.5">
          <p className="text-2xl font-extrabold text-indigo-700">{progress.questions_answered}</p>
          <p className="text-xs text-indigo-800 mt-0.5">Questions answered</p>
        </div>
        <div className="rounded-2xl border border-violet-100 bg-violet-50 p-4 transition-transform duration-200 hover:-translate-y-0.5">
          <p className="text-2xl font-extrabold text-violet-700">{progress.adaptations_used}</p>
          <p className="text-xs text-violet-800 mt-0.5">Adaptations used</p>
        </div>
      </div>

      {hasWeakConcepts && (
        <div className="relative mt-6 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3 text-sm text-amber-800 inline-block">
          A few ideas could use more practice — retry this lesson to make them stick.
        </div>
      )}

      <div className="relative mt-7">
        <button
          type="button"
          onClick={onStartNewLesson}
          className="tm-btn-glow tm-btn-primary w-full sm:w-auto px-10 py-4 text-lg rounded-2xl"
        >
          Start Another Lesson
          <span aria-hidden="true">→</span>
        </button>
      </div>
    </div>
  )
}
import { LessonPlan, Section } from '../../types'

function SectionKicker({ number }: { number: number }) {
  const steps = ['Understand', 'Explore', 'Practice', 'Check']
  const label = number <= steps.length ? steps[number - 1] : `Explore ${number}`
  return (
    <span className="text-xs font-semibold uppercase tracking-wider text-indigo-500">
      {label} · Step {number}
    </span>
  )
}

function DurationChip({ minutes }: { minutes: number }) {
  return (
    <span className="tm-chip bg-indigo-50 text-indigo-700 border border-indigo-100">
      <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
        <circle cx="12" cy="12" r="9" />
        <path strokeLinecap="round" d="M12 7v5l3.5 2" />
      </svg>
      ~{minutes} min
    </span>
  )
}

export function LessonPlanCard({ section, number, total }: { section: Section; number: number; total: number }) {
  return (
    <article className="tm-card group relative overflow-hidden">
      <div className="pointer-events-none absolute inset-y-0 left-0 w-1 bg-gradient-to-b from-indigo-500 to-violet-500 opacity-0 group-hover:opacity-100 transition-opacity duration-200" aria-hidden="true" />
      <div className="p-6 sm:p-7">
        <header className="flex items-start justify-between gap-4 mb-5">
          <div className="flex items-center gap-3.5">
            <div className="flex flex-col items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-lg shadow-indigo-500/25 shrink-0 transition-transform duration-200 group-hover:scale-105">
              <span className="text-[10px] leading-none uppercase tracking-widest opacity-80">Step</span>
              <span className="text-lg font-extrabold leading-none mt-1">
                {String(number).padStart(2, '0')}
              </span>
            </div>
            <div>
              <SectionKicker number={number} />
              <h3 className="text-lg sm:text-xl font-bold text-slate-900 leading-snug mt-0.5">{section.title}</h3>
              <p className="text-xs text-slate-400 mt-0.5">Section {number} of {total}</p>
            </div>
          </div>
          <DurationChip minutes={section.duration_minutes} />
        </header>

        <div className="space-y-3.5">
          <div className="rounded-xl bg-slate-50 border border-slate-100 px-4 py-3.5">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">Concept</h4>
            <p className="text-slate-700 text-sm leading-relaxed">{section.concept}</p>
          </div>

          <div className="rounded-xl bg-slate-50 border border-slate-100 px-4 py-3.5">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">What you&apos;ll understand</h4>
            <p className="text-slate-700 text-sm leading-relaxed">{section.explanation_goal}</p>
          </div>

          <div className="rounded-xl bg-gradient-to-r from-indigo-50 to-violet-50 border border-indigo-100 px-4 py-3.5">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600 mb-1">
              <span aria-hidden="true">💡</span> Example
            </h4>
            <p className="text-slate-700 text-sm leading-relaxed">{section.example}</p>
          </div>

          <div className="rounded-xl px-4 py-3.5 border border-dashed border-violet-300 bg-white">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-violet-600 mb-1">
              <span aria-hidden="true">🖼️</span> Suggested visual
            </h4>
            <p className="text-slate-700 text-sm leading-relaxed">{section.visual_type}</p>
          </div>

          <div className="rounded-xl px-4 py-3.5 bg-emerald-50 border border-emerald-100">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700 mb-1.5">
              <span aria-hidden="true">❓</span> Check with a question
            </h4>
            <p className="text-slate-800 font-medium text-sm leading-relaxed">{section.interaction.question}</p>
            <p className="text-slate-500 text-sm mt-1.5">
              <span className="font-medium text-emerald-600">Tests: </span>
              {section.interaction.expected_concept}
            </p>
          </div>
        </div>
      </div>
    </article>
  )
}

export default function LessonPlanView({ plan }: { plan: LessonPlan }) {
  const sourceLabel = formatSourcePages(plan.source_pages)
  const totalMinutes = plan.sections.reduce((sum, s) => sum + (s.duration_minutes || 0), 0)

  return (
    <div className="max-w-4xl mx-auto">
      {/* Journey hero */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-600 text-white p-7 sm:p-10 mb-8 shadow-xl shadow-indigo-500/25">
        <div className="pointer-events-none absolute -top-16 -right-16 w-56 h-56 rounded-full bg-white/10 blur-2xl" aria-hidden="true" />
        <div className="pointer-events-none absolute -bottom-24 -left-10 w-64 h-64 rounded-full bg-violet-400/20 blur-3xl" aria-hidden="true" />

        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-200 mb-2">Your learning journey</p>
        <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight mb-3">{plan.title}</h2>
        <p className="text-indigo-50 text-base leading-relaxed max-w-2xl">{plan.overview}</p>

        <div className="flex flex-wrap gap-3 mt-5 text-sm">
          <span className="tm-chip bg-white/15 text-white">Level: {plan.target_level}</span>
          <span className="tm-chip bg-white/15 text-white">Language: {plan.language}</span>
          <span className="tm-chip bg-white/15 text-white">~{plan.duration_minutes} min</span>
          {sourceLabel && <span className="tm-chip bg-white/15 text-white">{sourceLabel}</span>}
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 mt-5 pt-5 border-t border-white/15">
          <span className="text-sm font-medium text-indigo-100">{plan.sections.length} steps · ~{totalMinutes} min</span>
          <div className="flex items-center gap-1.5" aria-hidden="true">
            {plan.sections.map((_, i) => (
              <span
                key={i}
                className={`h-1.5 rounded-full transition-all duration-300 ${i === 0 ? 'w-8 bg-white' : 'w-3 bg-white/35'}`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* Objectives */}
      <section className="mb-8">
        <h3 className="text-lg font-bold text-slate-900 mb-3">Learning objectives</h3>
        <ul className="space-y-2.5">
          {plan.learning_objectives.map((objective, index) => (
            <li key={index} className="flex items-start gap-3">
              <span className="mt-0.5 flex items-center justify-center w-6 h-6 rounded-full bg-gradient-to-br from-indigo-100 to-violet-100 text-indigo-700 text-xs font-bold shrink-0">
                {index + 1}
              </span>
              <span className="text-slate-700 leading-relaxed">{objective}</span>
            </li>
          ))}
        </ul>
      </section>

      {/* Sections */}
      <section>
        <div className="flex items-end justify-between gap-4 mb-4">
          <h3 className="text-lg font-bold text-slate-900">Lesson sections</h3>
          <span className="text-xs text-slate-400">Continue to the next step each section</span>
        </div>
        <div className="relative space-y-5">
          {/* Connecting journey line behind the step badges. */}
          <div className="pointer-events-none absolute left-7 top-12 bottom-10 w-px bg-gradient-to-b from-indigo-200 via-violet-200 to-transparent" aria-hidden="true" />
          {plan.sections.map((section, index) => (
            <LessonPlanCard key={section.section_id} section={section} number={index + 1} total={plan.sections.length} />
          ))}
        </div>
      </section>
    </div>
  )
}

function formatSourcePages(pages?: number[]): string | null {
  if (!pages || pages.length === 0) return null
  if (pages.length === 1) return `Source: Page ${pages[0]}`
  const sorted = [...pages].sort((a, b) => a - b)
  if (sorted.length === 2 && sorted[1] === sorted[0] + 1) {
    return `Based on pages ${sorted[0]}–${sorted[1]}`
  }
  return `Based on pages ${sorted.join(', ')}`
}
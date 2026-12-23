import { useEffect, useRef, useState } from 'react'
import { generateVisual } from '../../services/api'
import { VisualResponse } from '../../types'

const VISUAL_FETCH_TIMEOUT_MS = 22000
const VISUAL_MAX_LOADING_MS = 30000

let _fetchSeq = 0

interface Props {
  sessionId: string
  sectionId: number
  visualType: string
  teacherMessage: string
  onReady?: (ok: boolean) => void
}

export default function VisualTeaching({ sessionId, sectionId, visualType, teacherMessage, onReady }: Props) {
  const [response, setResponse] = useState<VisualResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [imgFailed, setImgFailed] = useState(false)
  const onReadyRef = useRef(onReady)
  onReadyRef.current = onReady

  useEffect(() => {
    const seq = ++_fetchSeq
    let cancelled = false

    console.log(`[VISUAL ${seq}] START session=${sessionId} section=${sectionId}`)
    setResponse(null)
    setImgFailed(false)
    setLoading(true)

    const controller = new AbortController()
    const failTimer = setTimeout(() => {
      console.log(`[VISUAL ${seq}] TIMEOUT frontend abort`)
      controller.abort()
    }, VISUAL_FETCH_TIMEOUT_MS)

    const maxTimer = setTimeout(() => {
      if (!cancelled) {
        console.log(`[VISUAL ${seq}] MAX_TIMEOUT safety net`)
        setLoading(false)
        onReadyRef.current && onReadyRef.current(false)
      }
    }, VISUAL_MAX_LOADING_MS)

    const settle = (ok: boolean) => {
      if (cancelled) return
      console.log(`[VISUAL ${seq}] SETTLE ok=${ok}`)
      setLoading(false)
      onReadyRef.current && onReadyRef.current(ok)
    }

    console.log(`[VISUAL ${seq}] FETCH_START`)
    generateVisual(sessionId, teacherMessage, controller.signal)
      .then((res) => {
        if (cancelled) return
        console.log(`[VISUAL ${seq}] FETCH_RESPONSE status=${res.status}`)
        setResponse(res)
        console.log(`[VISUAL ${seq}] SUCCESS`)
        settle(true)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const name = err instanceof Error ? err.name : String(err)
        console.log(`[VISUAL ${seq}] ERROR ${name}`)
        setResponse(null)
        settle(false)
      })
      .finally(() => {
        console.log(`[VISUAL ${seq}] FINALLY`)
        clearTimeout(failTimer)
        clearTimeout(maxTimer)
      })

    return () => {
      console.log(`[VISUAL ${seq}] CLEANUP`)
      cancelled = true
      clearTimeout(failTimer)
      clearTimeout(maxTimer)
      controller.abort()
    }
  }, [sessionId, sectionId, teacherMessage])

  // The LLM visual is attempted exactly once. Only when generation genuinely
  // fails or times out do we render a built-in educational pipeline diagram
  // (derived from the section's visual_type), so the learner always sees a real
  // educational visual instead of a text placeholder.
  const fallbackSvg = buildPipelineSvg(visualType)
  const llmImgReady = response?.status === 'ready' && !!response.svg && !imgFailed

  return (
    <div className="tm-rise mt-5 rounded-2xl border border-indigo-100 bg-gradient-to-br from-white via-indigo-50/40 to-violet-50/50 shadow-sm p-5">
      <p className="text-xs font-semibold text-violet-700 flex items-center gap-1.5 mb-3">
        <span className="text-violet-500" aria-hidden="true">✦</span>
        <span>Visual explanation</span>
      </p>

      {loading ? (
        <div className="tm-soft-pulse rounded-xl border border-dashed border-indigo-200 bg-white/70 px-5 py-8 flex items-center justify-center gap-3 text-sm text-violet-700">
          <svg className="animate-spin h-5 w-5 text-violet-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span>Creating a visual explanation…</span>
        </div>
      ) : (
        <div className="rounded-xl bg-gradient-to-br from-indigo-100/80 via-white to-violet-100/80 p-1">
          <div className="overflow-hidden rounded-[10px] bg-white">
            {llmImgReady ? (
              <img
                src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(response.svg ?? '')}`}
                alt={response.visual_type || visualType}
                className="w-full h-auto"
                onError={() => {
                  console.log('[VISUAL_IMG_ERROR] SVG data URI failed to render')
                  setImgFailed(true)
                }}
              />
            ) : (
              <img
                src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(fallbackSvg)}`}
                alt={visualType || 'Educational pipeline diagram'}
                className="w-full h-auto"
              />
            )}
          </div>
        </div>
      )}
    </div>
  )
}

// -----------------------------------------------------------------------------
// Built-in fallback: a deterministic "steps in order" pipeline diagram rebuilt
// from the section's visual_type (e.g. "Process diagram: smartphone photo of
// skin, AI model, analysis, prediction" -> four stage boxes with arrows).
// Pure function, no timers/state, StrictMode-safe. Same visual language as the
// LLM prompt (indigo palette, rounded stage boxes, fade-in arrows).
// -----------------------------------------------------------------------------

const STAGE_COLORS = ['#4F46E5', '#7C3AED', '#2563EB', '#059669', '#D97706']

function extractStageLabels(raw: string): string[] {
  if (!raw) return []
  let text = raw.replace(/^[^:]*:\s*/i, '')
  const parts = text.split(/\s*(?:->|→|,|\b(?:then|vs\.?)\b)\s*/i)
  const labels: string[] = []
  for (const part of parts) {
    const s = part.replace(/\s+/g, ' ').trim().replace(/[.!]$/, '')
    if (s.length > 1 && s.length <= 28) labels.push(s)
  }
  return labels
}

const ACRONYMS = new Set(['AI', 'ML', 'CNN', 'RNN', 'UI', 'APP', 'CPU', 'GPU', 'DNA', 'X-RAY', 'MRI'])

function titleCase(s: string): string {
  return s
    .split(' ')
    .map((w) => (ACRONYMS.has(w.toUpperCase()) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(' ')
}

function wrapLabel(s: string, max = 20): string[] {
  const words = s.split(' ')
  const lines: string[] = ['']
  for (const w of words) {
    if ((lines[lines.length - 1] + ' ' + w).trim().length <= max) {
      lines[lines.length - 1] = (lines[lines.length - 1] + ' ' + w).trim()
    } else if (lines.length < 2) {
      lines.push(w)
    } else {
      break
    }
  }
  return lines
}

function buildPipelineSvg(visualType: string): string {
  const labels = extractStageLabels(visualType)
  const stages = labels.length >= 2 ? labels.slice(0, 5).map(titleCase) : ['Input', 'AI Analysis', 'Result']

  const n = stages.length
  const boxW = 150
  const boxH = 76
  const gap = 64
  const totalW = n * boxW + (n - 1) * gap
  const startX = Math.max(20, (800 - totalW) / 2)
  const y = 218
  const title = 'How it works'

  const style = `@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}.fade-in{animation:fadeIn .7s ease forwards;opacity:0}`

  let inner = ''
  inner += `<text x="400" y="64" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="18" font-weight="bold" fill="#1e293b">${title}</text>`

  for (let i = 0; i < n; i++) {
    const color = STAGE_COLORS[i % STAGE_COLORS.length]
    const x = startX + i * (boxW + gap)
    const delay = i * 1.2
    const lines = wrapLabel(stages[i])

    let labelSvg = ''
    if (lines.length === 1) {
      labelSvg = `<text x="${x + boxW / 2}" y="${y + boxH / 2 + 5}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="14" font-weight="bold" fill="#334155">${lines[0]}</text>`
    } else {
      labelSvg = `<text x="${x + boxW / 2}" y="${y + boxH / 2}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13.5" font-weight="bold" fill="#334155">${lines[0]}</text>`
      labelSvg += `<text x="${x + boxW / 2}" y="${y + boxH / 2 + 17}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13.5" font-weight="bold" fill="#334155">${lines[1]}</text>`
    }

    inner += `<g class="fade-in" style="animation-delay:${delay}s">`
    inner += `<rect x="${x}" y="${y}" width="${boxW}" height="${boxH}" rx="12" fill="#ffffff" stroke="${color}" stroke-width="3"/>`
    inner += `<rect x="${x}" y="${y}" width="7" height="${boxH}" rx="3" fill="${color}"/>`
    inner += `<circle cx="${x + 27}" cy="${y + 24}" r="15" fill="${color}"/>`
    inner += `<text x="${x + 27}" y="${y + 29}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13" font-weight="bold" fill="#ffffff">${i + 1}</text>`
    inner += labelSvg
    inner += `</g>`

    if (i < n - 1) {
      const x1 = x + boxW + 2
      const x2 = startX + (i + 1) * (boxW + gap) - 2
      const yMid = y + boxH / 2
      const arrowDelay = Math.max(0, delay - 0.3)
      inner += `<g class="fade-in" style="animation-delay:${arrowDelay}s">`
      inner += `<line x1="${x1}" y1="${yMid}" x2="${x2 - 8}" y2="${yMid}" stroke="#94a3b8" stroke-width="3" stroke-linecap="round"/>`
      inner += `<polygon points="${x2},${yMid} ${x2 - 10},${yMid - 6} ${x2 - 10},${yMid + 6}" fill="#94a3b8"/>`
      inner += `</g>`
    }
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" width="800" height="500"><style>${style}</style>${inner}</svg>`
}
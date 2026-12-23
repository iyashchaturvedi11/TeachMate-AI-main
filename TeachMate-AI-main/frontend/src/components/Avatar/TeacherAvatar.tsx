import { useCallback, useEffect, useRef, useState } from 'react'

interface Props {
  message: string
  /**
   * When false, the voice/presentation is held back (e.g. while a Visual-style
   * visual is being generated first). The teacher transcript is still shown.
   * Once the parent sets this to true, the TTS presentation begins.
   */
  play?: boolean
  /**
   * Fired exactly once per teacher presentation once the presentation has
   * *settled* (voice finished, voice unavailable, or a hard failsafe elapses).
   * The parent may use this to reveal the question — it always fires so the
   * adaptive teaching flow can never be permanently blocked.
   */
  onPresented?: () => void
}

type TtsState = 'idle' | 'speaking' | 'unsupported'

// If the visual/avatar is still settling after this, start the browser voice
// anyway so the teacher never silently stalls.
const PRESENTATION_SETTLE_MS = 1100
// If speech has not actually begun after this, assume the browser blocked
// autoplay and surface a clear "Play Teacher" action (lesson still continues).
const AUTOPLAY_DETECT_MS = 2200
// Absolute failsafe: report the presentation as settled no matter what, so the
// parent's question can never be blocked forever.
const PRESENT_MAX_MS = 40000

// ---------------------------------------------------------------------------
// The permanent AI Teacher identity: an ILLUSTRATED, vector-style female
// teacher (clean cartoon look) drawn inline as an SVG — never a photograph.
// She has a slim young-adult face, medium natural eyes, long dark hair and a
// simple professional indigo blazer. The mouth reacts to the TTS-driven
// mouthLevel (0 closed · 1 slightly open · 2 open · 3 wide), the eyes blink
// via CSS (`.tm-svg-eye`) and a subtle head nod (`.tm-head-nod`) plays while
// she speaks. All geometry lives in FemaleTeacherSvg below.
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Voice selection — prefer an English female voice when the browser provides
// one, never hardcoded to a specific voice that may not exist locally.
// ---------------------------------------------------------------------------

// Substrings commonly found in female voice names across OS voice packs.
const FEMALE_VOICE_MARKERS = [
  'female',
  'woman',
  'girl',
  'samantha',
  'victoria',
  'karen',
  'moira',
  'tessa',
  'fiona',
  'zira',
  'hazel',
  'susan',
  'jenny',
  'aria',
  'ava',
  'emma',
  'nancy',
  'salli',
  'joanna',
  'kendra',
  'kimberly',
  'amy',
  'serena',
  'nova',
  'grace',
  'libby',
  'allison',
  'avery',
  'chloe',
  'sophie',
  'julia',
  'natasha',
  'elena',
  'maria',
  'veena',
  'priya',
  'tanya',
  'ruth',
  'sara',
  'anna',
  'lena',
  'maya',
  'olivia',
  'emily',
  'sophia',
  'isabella',
  'charlotte',
]

function pickEnglishVoice(): SpeechSynthesisVoice | null {
  try {
    const syn = window.speechSynthesis
    const voices = (syn.getVoices && syn.getVoices()) || []
    if (!voices.length) return null
    const en = voices.filter((v) => (v.lang || '').toLowerCase().startsWith('en'))
    const pool = en.length ? en : voices
    const female = pool.find((v) => {
      const name = (v.name || '').toLowerCase()
      return FEMALE_VOICE_MARKERS.some((m) => name.includes(m))
    })
    return female || pool[0]
  } catch {
    return null
  }
}

// ---------------------------------------------------------------------------
// The illustrated female AI teacher (inline SVG, no photos). Slim young-adult
// face, medium natural eyes, long dark hair and a professional indigo blazer.
// The mouth switches between closed / slightly open / open / wider states
// from the speaking mouthLevel, the eyes blink in sync via .tm-svg-eye, and
// while speaking a subtle head nod (.tm-head-nod) is applied. The torso stays
// static so the motion reads as calm, natural teaching — never exaggerated.
// ---------------------------------------------------------------------------
function FemaleTeacherSvg({ mouthLevel, speaking }: { mouthLevel: number; speaking: boolean }) {
  return (
    <svg
      viewBox="0 0 200 200"
      aria-hidden="true"
      className="block h-full w-full"
      preserveAspectRatio="xMidYMid meet"
    >
      {/* soft ground shadow */}
      <ellipse cx="100" cy="187" rx="60" ry="8" fill="#4F46E5" opacity="0.1" />

      {/* professional torso — indigo blazer over a white blouse */}
      <g>
        <path d="M36 200 L36 174 C36 152 64 141 100 141 C136 141 164 152 164 174 L164 200 Z" fill="#4F46E5" />
        <path d="M90 142 L110 142 L100 158 Z" fill="#FFFFFF" />
        <path d="M90 142 L98 142 L96 153 Z" fill="#C7D2FE" />
        <path d="M110 142 L102 142 L104 153 Z" fill="#C7D2FE" />
        <path d="M96 153 L91 200" stroke="#3730A3" strokeWidth="2" fill="none" opacity="0.55" />
        <path d="M104 153 L109 200" stroke="#3730A3" strokeWidth="2" fill="none" opacity="0.55" />
        <path d="M100 158 L100 200" stroke="#3730A3" strokeWidth="2" fill="none" opacity="0.35" />
      </g>

      {/* head group — subtle nod while speaking */}
      <g className={speaking ? 'tm-head-nod' : undefined}>
        {/* long dark hair behind the head */}
        <path d="M61 72 C59 120 62 150 76 168 C82 156 86 146 88 138 L112 138 C114 146 118 156 124 168 C138 150 141 120 139 72 C127 60 73 60 61 72 Z" fill="#41303A" />

        {/* neck */}
        <path d="M89 118 L111 118 L113 143 L87 143 Z" fill="#F0BC92" />

        {/* face — slim oval, medium size (not chubby, not oversized) */}
        <ellipse cx="100" cy="96" rx="29.5" ry="33.5" fill="#F7CBA6" />

        {/* eyebrows */}
        <path d="M80 89.5 Q84.5 86.3 89.5 88" stroke="#5C4237" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        <path d="M110.5 88 Q115.5 86.3 120 89.5" stroke="#5C4237" strokeWidth="1.6" fill="none" strokeLinecap="round" />

        {/* eyes — medium, natural; both blink in sync via .tm-svg-eye */}
        <g className="tm-svg-eye">
          <ellipse cx="84.5" cy="98" rx="6" ry="4.6" fill="#FFFFFF" />
          <ellipse cx="84.5" cy="98.2" rx="3.2" ry="3.2" fill="#5B3A24" />
          <ellipse cx="85.5" cy="96.7" rx="1.2" ry="1.2" fill="#FFFFFF" />
          <path d="M78.5 96.6 Q84.5 93.4 90.5 96.6" stroke="#3B2A20" strokeWidth="1.8" fill="none" strokeLinecap="round" />
        </g>
        <g className="tm-svg-eye">
          <ellipse cx="115.5" cy="98" rx="6" ry="4.6" fill="#FFFFFF" />
          <ellipse cx="115.5" cy="98.2" rx="3.2" ry="3.2" fill="#5B3A24" />
          <ellipse cx="116.5" cy="96.7" rx="1.2" ry="1.2" fill="#FFFFFF" />
          <path d="M109.5 96.6 Q115.5 93.4 121.5 96.6" stroke="#3B2A20" strokeWidth="1.8" fill="none" strokeLinecap="round" />
        </g>

        {/* subtle nose */}
        <path d="M99.2 102.5 Q102.4 107 100 110.2" stroke="#E2A979" strokeWidth="1.4" fill="none" strokeLinecap="round" />

        {/* soft blush */}
        <ellipse cx="80.5" cy="109" rx="4.6" ry="2.2" fill="#EF8CA2" opacity="0.3" />
        <ellipse cx="119.5" cy="109" rx="4.6" ry="2.2" fill="#EF8CA2" opacity="0.3" />

        {/* mouth — animates with the speaking mouthLevel */}
        {mouthLevel === 0 && (
          <path d="M93 117.5 Q100 122 107 117.5" stroke="#B45E56" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        )}
        {mouthLevel === 1 && (
          <path d="M93.5 115.5 Q100 120 106.5 115.5 Q100 123.5 93.5 115.5 Z" fill="#91453A" />
        )}
        {mouthLevel === 2 && (
          <path d="M93 114 Q100 119.5 107 114 Q100 126.5 93 114 Z" fill="#91453A" />
        )}
        {mouthLevel === 3 && (
          <path d="M92 113 Q100 119 108 113 Q100 129 92 113 Z" fill="#7A3A2F" />
        )}

        {/* front hair — swept fringe + long side locks framing the face */}
        <path d="M65 98 C62 66 74 58 100 58 C126 58 138 66 135 98 C132 74 118 68 100 68 C82 68 68 74 65 98 Z" fill="#4A3844" />
        <path d="M65 98 C58 122 58 146 64 164 C69 150 71 136 72 122 Z" fill="#4A3844" />
        <path d="M135 98 C142 122 142 146 136 164 C131 150 129 136 128 122 Z" fill="#4A3844" />
      </g>
    </svg>
  )
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function TeacherAvatar({ message, play = true, onPresented }: Props) {
  const [ttsMuted, setTtsMuted] = useState(false)
  const [ttsState, setTtsState] = useState<TtsState>('idle')
  const [autoplayBlocked, setAutoplayBlocked] = useState(false)
  // Mouth openness level for the speaking overlay: 0 closed · 1 slightly open · 2 open · 3 wide.
  const [mouthLevel, setMouthLevel] = useState(0)
  const [showFull, setShowFull] = useState(false)

  const presentedRef = useRef(false)
  // Set when the student manually pressed Play/Replay: the automatic
  // "autoplay blocked" banner is suppressed for the remainder of this message.
  const manualReplayRef = useRef(false)

  // Report that this teacher presentation has settled exactly once.
  const markPresented = useCallback(() => {
    if (presentedRef.current) return
    presentedRef.current = true
    onPresented?.()
  }, [onPresented])

  const isSpeaking = ttsState === 'speaking' && !ttsMuted && !autoplayBlocked
  const speechSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

  // Keep the voice list fresh (Chrome loads voices asynchronously).
  useEffect(() => {
    if (!speechSupported) return
    const syn = window.speechSynthesis as SpeechSynthesis & {
      addEventListener?: (t: string, cb: () => void) => void
      removeEventListener?: (t: string, cb: () => void) => void
    }
    const refresh = () => {
      try {
        syn.getVoices?.()
      } catch {
        /* best-effort */
      }
    }
    if (typeof syn.addEventListener === 'function') {
      syn.addEventListener('voiceschanged', refresh)
      return () => syn.removeEventListener?.('voiceschanged', refresh)
    }
    refresh()
    return undefined
  }, [speechSupported])

  // ---------------------------------------------------------------------------
  // Reset presentation state whenever a new teacher message arrives.
  // Idempotent, so it is StrictMode-safe (runs twice without harm).
  // ---------------------------------------------------------------------------
  useEffect(() => {
    presentedRef.current = false
    manualReplayRef.current = false
    setTtsState('idle')
    setAutoplayBlocked(false)
    setMouthLevel(0)
    setShowFull(false)
    if (speechSupported) window.speechSynthesis.cancel()
  }, [message, speechSupported])

  // ---------------------------------------------------------------------------
  // Browser TTS — speaks the exact generated teacher message with the selected
  // (female English where available) voice at a natural teaching pace. The
  // "speaking" state is set ONLY from the utterance's onstart event, so the UI
  // can never claim the teacher is speaking while TTS is not actually speaking.
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!play || !message || !message.trim()) {
      return
    }
    if (!speechSupported) {
      setTtsState('unsupported')
      markPresented()
      return
    }
    if (ttsMuted) {
      setTtsState('idle')
      window.speechSynthesis.cancel()
      markPresented()
      return
    }

    let disposed = false
    let settleTimer: number | null = null
    let blockTimer: number | null = null

    const clearTimers = () => {
      if (settleTimer) {
        clearTimeout(settleTimer)
        settleTimer = null
      }
      if (blockTimer) {
        clearTimeout(blockTimer)
        blockTimer = null
      }
    }

    const buildUtterance = () => {
      const utterance = new SpeechSynthesisUtterance(message)
      utterance.lang = 'en-US'
      const voice = pickEnglishVoice()
      if (voice) utterance.voice = voice
      utterance.rate = 0.97
      utterance.pitch = 1.04
      return utterance
    }

    const speak = () => {
      if (disposed) return
      const syn = window.speechSynthesis
      syn.cancel()
      setAutoplayBlocked(false)
      const utterance = buildUtterance()
      utterance.onstart = () => {
        if (disposed) return
        setAutoplayBlocked(false)
        setTtsState('speaking')
      }
      utterance.onend = () => {
        if (disposed) return
        setTtsState('idle')
        markPresented()
      }
      utterance.onerror = () => {
        if (disposed) return
        setTtsState('idle')
        markPresented()
      }
      syn.speak(utterance)

      // Some browsers block programmatic speech (autoplay policy). Detect a
      // stuck utterance and surface a clear "Play Teacher" action. The lesson
      // is still allowed to continue — the presentation never blocks.
      blockTimer = setTimeout(() => {
        if (disposed) return
        if (manualReplayRef.current) return
        if (syn.speaking || syn.pending) return
        setAutoplayBlocked(true)
        setTtsState('idle')
        markPresented()
      }, AUTOPLAY_DETECT_MS)
    }

    settleTimer = setTimeout(speak, PRESENTATION_SETTLE_MS)

    return () => {
      disposed = true
      clearTimers()
      window.speechSynthesis.cancel()
      setTtsState('idle')
    }
  }, [message, play, ttsMuted, speechSupported, markPresented])

  // ---------------------------------------------------------------------------
  // Mouth animation — cycles mouth openness with irregular timing while speech
  // is active, driving the speaking overlay over the real mouth position. The
  // overlay vanishes instantly when speech ends and resets to closed.
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!isSpeaking) {
      setMouthLevel(0)
      return
    }
    let cancelled = false
    let timer: number | null = null
    const levels = [1, 2, 1, 1, 2, 3, 2, 1, 2, 1, 0, 1, 2, 2, 3, 1, 2, 1, 0]
    let i = 0
    const tick = () => {
      if (cancelled) return
      i = (i + 1) % levels.length
      setMouthLevel(levels[i])
      timer = setTimeout(tick, 80 + Math.random() * 130)
    }
    timer = setTimeout(tick, 110)
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [isSpeaking])

  // Absolute presentation failsafe — guarantees onPresented always fires per
  // message, so the adaptive teaching flow can never be permanently blocked.
  useEffect(() => {
    if (!play || !message || !message.trim()) return
    const timer = setTimeout(() => markPresented(), PRESENT_MAX_MS)
    return () => clearTimeout(timer)
  }, [play, message, markPresented])

  // Clean up speech on unmount.
  useEffect(() => {
    return () => {
      if (speechSupported) window.speechSynthesis.cancel()
    }
  }, [speechSupported])

  const handleReplay = () => {
    if (!message || !message.trim()) return
    if (!speechSupported) return
    manualReplayRef.current = true
    setAutoplayBlocked(false)
    setTtsMuted(false)
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(message)
    utterance.lang = 'en-US'
    const voice = pickEnglishVoice()
    if (voice) utterance.voice = voice
    utterance.rate = 0.97
    utterance.pitch = 1.04
    utterance.onstart = () => setTtsState('speaking')
    utterance.onend = () => {
      setTtsState('idle')
      markPresented()
    }
    utterance.onerror = () => {
      setTtsState('idle')
      markPresented()
    }
    window.speechSynthesis.speak(utterance)
  }

  const handleMuteToggle = () => {
    if (ttsMuted) {
      // Unmute -> the TTS effect re-establishes speech for the current message.
      setTtsMuted(false)
      return
    }
    if (speechSupported) {
      window.speechSynthesis.cancel()
      setTtsState('idle')
    }
    setTtsMuted(true)
  }

  const showTtsControls = speechSupported && ttsState !== 'unsupported'

  // Short current-sentence subtitle. Never renders the whole explanation as a
  // giant paragraph; a "Full explanation" toggle reveals the rest if truncated.
  const trimmed = (message || '').replace(/\s+/g, ' ').trim()
  const caption = shortCaption(trimmed, 110)
  const isTruncated = caption !== trimmed && trimmed.length > 0

  const stageStatus: { text: string; tone: 'live' | 'waiting' | 'info' | 'action' } = !play
    ? { text: 'Preparing the explanation…', tone: 'waiting' }
    : autoplayBlocked
      ? { text: 'Tap Play Teacher to hear the explanation', tone: 'action' }
      : ttsState === 'unsupported'
        ? { text: 'Voice is unavailable here — the explanation is shown below.', tone: 'info' }
        : isSpeaking
          ? { text: 'Speaking…', tone: 'live' }
          : { text: 'Explanation ready.', tone: 'info' }

  return (
    <div className="tm-rise rounded-2xl border border-indigo-100 bg-gradient-to-br from-white via-indigo-50/60 to-violet-50/60 overflow-hidden mb-6 shadow-[0_20px_48px_-28px_rgba(79,70,229,0.38)]">
      <div className="bg-gradient-to-r from-indigo-600 via-indigo-600 to-violet-600 px-5 sm:px-6 py-3.5 text-white flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="relative flex h-3 w-3">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-300" />
          </span>
          <span className="font-semibold">AI Teacher</span>
          {isSpeaking && (
            <span className="tm-chip bg-white/15 text-white text-[11px]">
              <span className="tm-soft-pulse" aria-hidden="true">●</span> Speaking…
            </span>
          )}
        </div>
        {showTtsControls && (
          <div className="flex items-center gap-2">
            <button
              onClick={handleReplay}
              className="text-xs px-3 py-1 rounded-lg bg-white/10 hover:bg-white/20 transition-colors"
              title="Play the explanation again"
            >
              Replay
            </button>
            <button
              onClick={handleMuteToggle}
              className="text-xs px-3 py-1 rounded-lg bg-white/10 hover:bg-white/20 transition-colors"
              title={ttsMuted ? 'Unmute the teacher' : 'Mute the teacher'}
            >
              {ttsMuted ? 'Unmute' : 'Mute'}
            </button>
          </div>
        )}
      </div>

      {/* Presentation area — the illustrated female AI teacher stage. */}
      <div className="px-6 pt-6 pb-5 flex flex-col items-center text-center">
        {/* Ambient stage lighting — keeps the teacher the visual centrepiece. */}
        <div className="relative z-0 mb-4 px-2">
          <div className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-64 md:w-72 h-64 md:h-72 rounded-full bg-indigo-400/20 blur-3xl" aria-hidden="true" />
          <div className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-80 md:w-96 h-80 md:h-96 rounded-full bg-violet-400/15 blur-3xl" aria-hidden="true" />

          <p className="relative text-[11px] sm:text-xs font-semibold uppercase tracking-[0.22em] text-indigo-500">
            AI Teacher · Learning with you
          </p>

{/* Illustrated AI teacher, sized to match prior framing. While speaking,
            gentle whole-presenter motion (breathing + micro shift) is applied
            together with the character's own subtle head nod — no exaggeration. */}
          <div
            className={`relative w-72 md:w-80 mt-4 ${isSpeaking ? 'tm-photo-motion' : ''} transition-transform duration-500`}
            role="img"
            aria-label="AI teacher presenting the lesson"
          >
            {isSpeaking && (
              <span className="teaching-ring absolute -inset-1 rounded-full border-4 border-indigo-300" />
            )}
            {isSpeaking && (
              <span
                className="teaching-ring absolute -inset-1 rounded-full border-4 border-purple-300"
                style={{ animationDelay: '1s' }}
              />
            )}
            {isSpeaking && (
              <span
                className="teaching-ring absolute -inset-0.5 rounded-full border-2 border-fuchsia-300/80"
                style={{ animationDelay: '0.5s' }}
              />
            )}
            <div className="absolute -inset-3 rounded-full bg-gradient-to-br from-indigo-400/40 to-purple-400/40 blur-2xl" />
            <div className="relative w-full overflow-hidden rounded-full ring-2 ring-white/80 shadow-xl shadow-indigo-500/10 bg-gradient-to-br from-indigo-100 via-white to-purple-100 aspect-square">
              <FemaleTeacherSvg mouthLevel={mouthLevel} speaking={isSpeaking} />
            </div>
            <div className="pointer-events-none absolute bottom-[-16px] left-1/2 -translate-x-1/2 w-44 h-4 rounded-full bg-indigo-900/10 blur-md" aria-hidden="true" />
          </div>
        </div>

        <div className="mt-6 flex items-center gap-2 min-h-5" aria-live="polite">
          {isSpeaking && (
            <span className="flex items-end gap-1 h-4 mr-1" aria-hidden="true">
              <span className="speak-bar w-1 h-full bg-indigo-500 rounded" style={{ animationDelay: '0ms' }} />
              <span className="speak-bar w-1 h-full bg-purple-500 rounded" style={{ animationDelay: '150ms' }} />
              <span className="speak-bar w-1 h-full bg-indigo-500 rounded" style={{ animationDelay: '300ms' }} />
              <span className="speak-bar w-1 h-full bg-purple-500 rounded" style={{ animationDelay: '450ms' }} />
            </span>
          )}
          <span
            className={`text-sm font-medium ${
              stageStatus.tone === 'live'
                ? 'text-indigo-700'
                : stageStatus.tone === 'action'
                  ? 'text-amber-700'
                  : stageStatus.tone === 'info'
                    ? 'text-gray-600'
                    : 'text-indigo-600'
            }`}
          >
            {stageStatus.text}
          </span>
        </div>

        {autoplayBlocked && (
          <button
            onClick={handleReplay}
            className="tm-btn-primary mt-4 px-6 py-2.5 rounded-full"
          >
            <svg xmlns="http://www.w3.org/2000/svg" className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
            </svg>
            Play Teacher
          </button>
        )}

        {/* Current explanation — a short subtitle-style caption (expands on demand). */}
        {(caption || isTruncated) && (
          <div className="mt-5 w-full max-w-2xl mx-auto bg-white/90 backdrop-blur-sm border border-indigo-100/80 rounded-2xl px-6 py-4 text-slate-800 shadow-sm ring-1 ring-indigo-100/60" dir="auto">
            <div className="text-left text-xs font-semibold text-indigo-500 uppercase tracking-widest mb-1 flex items-center gap-1.5">
              <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
                <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
              </svg>
              Teacher narration
            </div>
            <p className="text-left text-base font-medium leading-snug">
              {showFull ? trimmed : caption}
            </p>
            {isTruncated && (
              <button
                onClick={() => setShowFull((v) => !v)}
                className="mt-2 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                {showFull ? 'Show less' : 'Read full explanation'}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function shortCaption(text: string, max: number): string {
  if (text.length <= max) return text
  const cut = text.slice(0, max)
  const endIdx = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('! '), cut.lastIndexOf('? '))
  if (endIdx > max * 0.4) return text.slice(0, endIdx + 1)
  const withoutTrailing = cut.replace(/\s+\S*$/, '')
  return withoutTrailing + '…'
}
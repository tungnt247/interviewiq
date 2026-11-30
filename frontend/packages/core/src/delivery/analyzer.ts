// On-device delivery analytics (opt-in). Nothing but the final aggregate numbers leaves the
// device: no frames, no audio. Deliberately NO emotion / personality inference — only
// observable, coachable signals: face in frame, looking at the camera, head movement,
// pauses while it's the candidate's turn, and pitch variability (monotone vs lively).
import type { DeliveryMetrics } from '@iq/core/api/features'

// Self-host these in production (CSP / offline): copy node_modules/@mediapipe/tasks-vision/wasm
// and the .task model to your CDN and point the env vars at them.
const WASM = (import.meta as any).env?.VITE_MEDIAPIPE_WASM ?? 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm'
const MODEL = (import.meta as any).env?.VITE_FACE_MODEL ?? 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'

const VISION_EVERY_MS = 250     // 4 fps is plenty and keeps phones cool
const AUDIO_EVERY_MS = 100
const VOICE_RMS = 0.015
const LONG_PAUSE_S = 3

export class DeliveryAnalyzer {
  private timers: number[] = []
  private ctx: AudioContext | null = null
  private landmarker: any = null
  // vision
  private frames = 0; private faceFrames = 0; private eyeFrames = 0; private moveSum = 0; private moveN = 0
  private lastNose: [number, number] | null = null
  // audio
  private speakingS = 0; private silenceS = 0; private longPauses = 0; private run = 0; private turnStarted = false
  private pitches: number[] = []

  constructor(private isAgentSpeaking: () => boolean) {}

  async start(video: HTMLVideoElement | null, mic: MediaStreamTrack | null) {
    if (mic) this.startAudio(mic)
    if (video) await this.startVision(video).catch(() => { this.landmarker = null }) // vision is best-effort
  }

  private startAudio(track: MediaStreamTrack) {
    this.ctx = new AudioContext()
    const src = this.ctx.createMediaStreamSource(new MediaStream([track]))
    const an = this.ctx.createAnalyser()
    an.fftSize = 2048
    src.connect(an)
    const buf = new Float32Array(an.fftSize)
    const dt = AUDIO_EVERY_MS / 1000
    this.timers.push(window.setInterval(() => {
      an.getFloatTimeDomainData(buf)
      let sum = 0
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i]
      const voiced = Math.sqrt(sum / buf.length) > VOICE_RMS
      if (this.isAgentSpeaking()) { this.turnStarted = false; this.run = 0; return }
      if (voiced) {
        if (this.turnStarted && this.run >= LONG_PAUSE_S) this.longPauses++
        this.turnStarted = true; this.run = 0; this.speakingS += dt
        const f0 = pitch(buf, this.ctx!.sampleRate)
        if (f0) this.pitches.push(12 * Math.log2(f0 / 100)) // semitones re 100 Hz
      } else if (this.turnStarted) { this.run += dt; this.silenceS += dt }
    }, AUDIO_EVERY_MS))
  }

  private async startVision(video: HTMLVideoElement) {
    const { FaceLandmarker, FilesetResolver } = await import('@mediapipe/tasks-vision')
    const files = await FilesetResolver.forVisionTasks(WASM)
    this.landmarker = await FaceLandmarker.createFromOptions(files, {
      baseOptions: { modelAssetPath: MODEL, delegate: 'GPU' },
      runningMode: 'VIDEO', numFaces: 1, outputFacialTransformationMatrixes: true,
    })
    this.timers.push(window.setInterval(() => {
      if (!this.landmarker || video.readyState < 2) return
      const r = this.landmarker.detectForVideo(video, performance.now())
      this.frames++
      const lm = r.faceLandmarks?.[0]
      if (!lm) { this.lastNose = null; return }
      this.faceFrames++
      const m = r.facialTransformationMatrixes?.[0]?.data as number[] | undefined
      if (m) {
        // Column-major 4x4 rotation → yaw / pitch in degrees.
        const yaw = Math.atan2(-m[2], Math.hypot(m[0], m[1])) * 57.3
        const pitchDeg = Math.atan2(m[6], m[10]) * 57.3
        if (Math.abs(yaw) < 15 && Math.abs(pitchDeg) < 12) this.eyeFrames++
      }
      const nose: [number, number] = [lm[1].x, lm[1].y]
      if (this.lastNose) { this.moveSum += Math.hypot(nose[0] - this.lastNose[0], nose[1] - this.lastNose[1]); this.moveN++ }
      this.lastNose = nose
    }, VISION_EVERY_MS))
  }

  async stop(): Promise<DeliveryMetrics> {
    this.timers.forEach((t) => clearInterval(t)); this.timers = []
    await this.ctx?.close().catch(() => {}); this.ctx = null
    this.landmarker?.close?.(); 
    const vision = this.frames > 8
    const mean = this.pitches.reduce((a, b) => a + b, 0) / (this.pitches.length || 1)
    const sd = Math.sqrt(this.pitches.reduce((a, b) => a + (b - mean) ** 2, 0) / (this.pitches.length || 1))
    const talk = this.speakingS + this.silenceS
    return {
      samples: Math.max(1, this.frames + Math.round(talk * 10)),
      speaking_time_s: round(this.speakingS),
      face_visible_pct: vision ? round(this.faceFrames / this.frames) : null,
      eye_contact_pct: vision && this.faceFrames ? round(this.eyeFrames / this.faceFrames) : null,
      // ~2% of the frame per tick ≈ fidgety; clamp to 0..1
      head_movement: vision && this.moveN ? round(Math.min(1, this.moveSum / this.moveN / 0.02)) : null,
      pause_ratio: talk ? round(this.silenceS / talk) : 0,
      long_pauses: this.longPauses,
      pitch_variability: this.pitches.length > 20 ? round(Math.min(24, sd)) : null,
    }
  }
}

const round = (x: number) => Math.round(x * 100) / 100

/** Autocorrelation pitch estimate (80–400 Hz) or null when unvoiced/unclear. */
function pitch(buf: Float32Array, rate: number): number | null {
  const minLag = Math.floor(rate / 400), maxLag = Math.floor(rate / 80)
  let best = 0, bestLag = 0
  for (let lag = minLag; lag <= maxLag; lag++) {
    let c = 0
    for (let i = 0; i < buf.length - lag; i++) c += buf[i] * buf[i + lag]
    if (c > best) { best = c; bestLag = lag }
  }
  let e = 0
  for (let i = 0; i < buf.length; i++) e += buf[i] * buf[i]
  return bestLag && best / e > 0.3 ? rate / bestLag : null
}

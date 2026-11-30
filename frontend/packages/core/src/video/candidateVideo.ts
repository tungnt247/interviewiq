// Candidate video pipeline — everything runs in the browser (no server GPU):
//
//   camera ──► touch-up canvas (brightness/contrast/warmth) ──► LocalVideoTrack
//                                                    └─► BackgroundProcessor (blur | scene | image)
//   avatar mode: illustrated avatar canvas, mouth driven by the mic level ──► LocalVideoTrack
//   audio_only:  no video track published
//
// One LocalVideoTrack (source=Camera) stays published across mode changes; we swap its
// underlying MediaStreamTrack with replaceTrack(), so the remote side never renegotiates.
import { LocalVideoTrack, Track, type Room } from 'livekit-client'
import { BackgroundProcessor, supportsBackgroundProcessors, type BackgroundProcessorWrapper } from '@livekit/track-processors'
import { renderAvatarSvg, renderSceneSvg, svgToImage, svgToPngUrl } from '@iq/core/avatar/render'
import type { AvatarSpec, CandidateAppearance, SceneKey } from '@iq/core/avatar/spec'
import { platform } from '@iq/core/platform'

type TouchUp = CandidateAppearance['touch_up']

export function touchUpFilter(t: TouchUp): string {
  // Approximate light/colour correction with CSS canvas filters (cheap, GPU-accelerated).
  const parts = [`brightness(${(1 + t.brightness).toFixed(2)})`, `contrast(${(1 + t.contrast).toFixed(2)})`]
  if (t.warmth > 0) parts.push(`sepia(${(t.warmth * 0.7).toFixed(2)})`, `saturate(${(1 + t.warmth * 0.6).toFixed(2)})`)
  if (t.warmth < 0) parts.push(`hue-rotate(${Math.round(t.warmth * 40)}deg)`, `saturate(${(1 + t.warmth * 0.4).toFixed(2)})`)
  return parts.join(' ')
}

const isNeutral = (t: TouchUp) => !t.brightness && !t.contrast && !t.warmth

/** Draws frames on a canvas via requestVideoFrameCallback (or a timer) and exposes it as a track. */
function canvasPipeline(width: number, height: number, fps: number, draw: (ctx: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d', { alpha: false })!
  const track = canvas.captureStream(fps).getVideoTracks()[0]
  // Timer, not requestAnimationFrame: rAF pauses in background tabs and would freeze video.
  const timer = window.setInterval(() => draw(ctx), 1000 / fps)
  return { track, stop: () => { window.clearInterval(timer); track.stop() } }
}

function touchUpPipeline(camera: MediaStreamTrack, initial: TouchUp) {
  const video = document.createElement('video')
  video.muted = true
  video.playsInline = true
  video.srcObject = new MediaStream([camera])
  void video.play()
  const { width = 1280, height = 720 } = camera.getSettings()
  let filter = touchUpFilter(initial)
  const p = canvasPipeline(width, height, 30, (ctx) => {
    if (video.readyState < 2) return
    ctx.filter = filter
    ctx.drawImage(video, 0, 0, width, height)
  })
  return { track: p.track, set: (t: TouchUp) => { filter = touchUpFilter(t) }, stop: () => { p.stop(); video.srcObject = null } }
}

async function avatarPipeline(spec: AvatarSpec, scene: SceneKey, micLevel: () => number) {
  // Pre-render the 6 frames once (3 mouth states × blink) — per-frame work is one drawImage.
  const frames = await Promise.all(([0, 1, 2] as const).flatMap((mouth) => [false, true].map((blink) =>
    svgToImage(renderAvatarSvg(spec, { background: scene, mouth, blink, demeanor: 'warm', idPrefix: `me${mouth}${+blink}` })))))
  let blinkUntil = 0
  let nextBlink = performance.now() + 2500
  return canvasPipeline(1280, 720, 20, (ctx) => {
    const now = performance.now()
    if (now > nextBlink) { blinkUntil = now + 130; nextBlink = now + 2500 + Math.random() * 3500 }
    const level = micLevel()
    const mouth = level > 0.12 ? 2 : level > 0.04 ? 1 : 0
    ctx.drawImage(frames[mouth * 2 + (now < blinkUntil ? 1 : 0)], 0, 0, 1280, 720)
  })
}

/** RMS level 0..1 of the local microphone, for avatar lip-sync. */
function micMeter(mic: MediaStreamTrack) {
  const ac = new AudioContext()
  const analyser = ac.createAnalyser()
  analyser.fftSize = 512
  ac.createMediaStreamSource(new MediaStream([mic])).connect(analyser)
  const buf = new Float32Array(analyser.fftSize)
  return {
    level: () => { analyser.getFloatTimeDomainData(buf); return Math.sqrt(buf.reduce((s, v) => s + v * v, 0) / buf.length) },
    close: () => ac.close(),
  }
}

export class CandidateVideo {
  private published: LocalVideoTrack | null = null
  private camera: MediaStreamTrack | null = null
  private touchUp: ReturnType<typeof touchUpPipeline> | null = null
  private avatar: { track: MediaStreamTrack; stop: () => void } | null = null
  private meter: ReturnType<typeof micMeter> | null = null
  private bg: BackgroundProcessorWrapper | null = null
  private sceneUrls = new Map<SceneKey, string>()
  current: CandidateAppearance | null = null

  constructor(private room: Room, private resolveImageUrl: (a: CandidateAppearance) => string | null) {}

  /** Apply (or re-apply) an appearance; safe to call repeatedly during the call. */
  async apply(a: CandidateAppearance): Promise<void> {
    const prev = this.current
    this.current = a
    if (a.video_mode === 'audio_only') return this.unpublish()

    let source: MediaStreamTrack
    if (a.video_mode === 'avatar') {
      const sameAvatar = prev?.video_mode === 'avatar' && JSON.stringify([prev.avatar, prev.avatar_background]) === JSON.stringify([a.avatar, a.avatar_background])
      if (!sameAvatar || !this.avatar) {
        this.avatar?.stop()
        this.meter ??= micMeter(await this.micTrack())
        this.avatar = await avatarPipeline(a.avatar!, a.avatar_background, () => this.meter!.level())
      }
      this.stopCamera()
      source = this.avatar.track
    } else {
      this.avatar?.stop(); this.avatar = null
      this.camera ??= (await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 } })).getVideoTracks()[0]
      if (isNeutral(a.touch_up)) {
        this.touchUp?.stop(); this.touchUp = null
        source = this.camera
      } else {
        this.touchUp ??= touchUpPipeline(this.camera, a.touch_up)
        this.touchUp.set(a.touch_up)
        source = this.touchUp.track
      }
    }

    if (!this.published) {
      this.published = new LocalVideoTrack(source, undefined, true)
      await this.room.localParticipant.publishTrack(this.published, { source: Track.Source.Camera })
    } else if (this.published.mediaStreamTrack !== source) {
      // Re-create the background processor on the new source rather than relying on
      // processor restart semantics across replaceTrack.
      if (this.bg) { await this.published.stopProcessor(); this.bg = null }
      await this.published.replaceTrack(source, true)
    }
    await this.applyBackground(a)
  }

  private async applyBackground(a: CandidateAppearance) {
    const t = this.published!
    const want = a.video_mode === 'camera' ? a.background.mode : 'none'
    // Low-end phones: skip WebGL segmentation entirely (video still goes out, unprocessed).
    if (want === 'none' || !supportsBackgroundProcessors() || !platform().supportsHeavyVideoEffects()) {
      if (this.bg) { await t.stopProcessor(); this.bg = null }
      return
    }
    const opts = want === 'blur'
      ? { mode: 'background-blur' as const, blurRadius: a.background.blur_radius }
      : { mode: 'virtual-background' as const, imagePath: want === 'scene' ? await this.sceneUrl(a.background.scene!) : this.resolveImageUrl(a)! }
    if (!this.bg) {
      this.bg = BackgroundProcessor(opts)
      await t.setProcessor(this.bg)
    } else {
      await this.bg.switchTo(opts) // no flicker when changing blur ↔ image
    }
  }

  private async sceneUrl(scene: SceneKey) {
    if (!this.sceneUrls.has(scene)) this.sceneUrls.set(scene, await svgToPngUrl(renderSceneSvg(scene)))
    return this.sceneUrls.get(scene)!
  }

  private async micTrack(): Promise<MediaStreamTrack> {
    const pub = this.room.localParticipant.getTrackPublication(Track.Source.Microphone)
    return pub?.track?.mediaStreamTrack ?? (await navigator.mediaDevices.getUserMedia({ audio: true })).getAudioTracks()[0]
  }

  private stopCamera() {
    this.touchUp?.stop(); this.touchUp = null
    this.camera?.stop(); this.camera = null
  }

  private async unpublish() {
    if (this.published) {
      await this.room.localParticipant.unpublishTrack(this.published, true)
      this.published = null
      this.bg = null
    }
    this.avatar?.stop(); this.avatar = null
    this.stopCamera()
  }

  /** The track to attach to the self-view <video> (mirror it with CSS if mirror_self_view). */
  get selfView(): LocalVideoTrack | null { return this.published }

  async dispose() {
    await this.unpublish()
    this.meter?.close(); this.meter = null
    this.sceneUrls.forEach((u) => URL.revokeObjectURL(u))
    this.sceneUrls.clear()
  }
}

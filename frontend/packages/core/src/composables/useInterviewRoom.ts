// Video/voice mock interview over LiveKit (npm i livekit-client @livekit/track-processors).
// The AI interviewer joins the same room as an agent participant (audio only); its face is
// the illustrated avatar rendered here from the interview's appearance snapshot, lip-synced
// to its audio level. Our own video goes through CandidateVideo (touch-up, background,
// avatar mode, audio-only) and can be changed mid-call.
import { ref, shallowRef, onBeforeUnmount } from 'vue'
import { Room, RoomEvent, Track, type Participant, type RemoteParticipant, type RemoteTrack, type TranscriptionSegment } from 'livekit-client'
import { absUrl, api } from '@iq/core/api/client'
import type { CandidateAppearance, InterviewerAppearance } from '@iq/core/avatar/spec'
import { CandidateVideo } from '@iq/core/video/candidateVideo'
import { useInterviewerAvatar } from '@iq/core/composables/useInterviewerAvatar'

export function useInterviewRoom(interviewId: string) {
  const room = shallowRef<Room | null>(null)
  const agent = shallowRef<Participant | null>(null)
  const state = ref<'idle' | 'connecting' | 'live' | 'ended' | 'error'>('idle')
  const captions = ref<{ who: 'ai' | 'me'; text: string; final: boolean; id: string }[]>([])
  const error = ref('')
  const interviewerLook = ref<InterviewerAppearance | null>(null)
  const myLook = ref<CandidateAppearance | null>(null)
  const micEnabled = ref(true)
  /** Panel interviews: persona key of whoever is speaking (agent data message). */
  const speaker = ref<string | null>(null)
  let bgUrl: string | null = null
  let video: CandidateVideo | null = null

  const { svg: interviewerSvg, speaking: agentSpeaking } = useInterviewerAvatar(interviewerLook, agent)

  async function join(selfViewEl?: HTMLVideoElement) {
    state.value = 'connecting'
    try {
      const [{ url, token }, look] = await Promise.all([api.realtimeToken(interviewId), api.appearance.forInterview(interviewId)])
      interviewerLook.value = look.interviewer
      myLook.value = look.candidate
      bgUrl = look.candidate_background_url

      const r = new Room({ adaptiveStream: true, dynacast: true })
      r.on(RoomEvent.ParticipantConnected, (p: RemoteParticipant) => { agent.value ??= p })
      r.on(RoomEvent.TrackSubscribed, (track: RemoteTrack, _pub, p: RemoteParticipant) => {
        agent.value ??= p
        if (track.kind === Track.Kind.Audio) document.body.appendChild(track.attach())
      })
      r.on(RoomEvent.TranscriptionReceived, (segments: TranscriptionSegment[], p?: Participant) => {
        const who = p?.identity === r.localParticipant.identity ? 'me' : 'ai'
        for (const s of segments) {
          const existing = captions.value.find((c) => c.id === s.id)
          if (existing) { existing.text = s.text; existing.final = s.final }
          else captions.value.push({ id: s.id, who, text: s.text, final: s.final })
        }
      })
      r.on(RoomEvent.DataReceived, (payload: Uint8Array, _p?: Participant, _k?: unknown, topic?: string) => {
        if (topic !== 'interview') return
        try {
          const msg = JSON.parse(new TextDecoder().decode(payload))
          if (msg.type === 'speaker') speaker.value = msg.persona ?? null
        } catch { /* ignore malformed */ }
      })
      r.on(RoomEvent.Disconnected, () => { state.value = 'ended' })

      await r.connect(url, token)
      agent.value = [...r.remoteParticipants.values()][0] ?? null
      await r.localParticipant.setMicrophoneEnabled(true)
      video = new CandidateVideo(r, () => (bgUrl ? absUrl(bgUrl) : null))
      await video.apply(look.candidate)
      attachSelfView(selfViewEl)
      room.value = r
      state.value = 'live'
    } catch (e: any) {
      state.value = 'error'; error.value = e?.message ?? String(e)
    }
  }

  function attachSelfView(el?: HTMLVideoElement) {
    if (!el) return
    const t = video?.selfView
    if (t) t.attach(el)
    el.style.transform = myLook.value?.mirror_self_view ? 'scaleX(-1)' : ''
  }

  /** Change my look mid-call (blur on, switch to avatar, go audio-only…). */
  async function updateMyLook(next: CandidateAppearance, selfViewEl?: HTMLVideoElement) {
    const saved = await api.appearance.patchInterview(interviewId, { candidate: next })
    myLook.value = saved.candidate
    bgUrl = saved.candidate_background_url
    await video?.apply(saved.candidate)
    attachSelfView(selfViewEl)
  }

  /** Tweak the interviewer's look mid-call (purely visual; rendered locally). */
  async function updateInterviewerLook(next: InterviewerAppearance) {
    interviewerLook.value = (await api.appearance.patchInterview(interviewId, { interviewer: next })).interviewer
  }

  async function toggleMic() {
    if (!room.value) return
    micEnabled.value = !micEnabled.value
    await room.value.localParticipant.setMicrophoneEnabled(micEnabled.value)
  }

  /** Signal the agent (e.g. {type:'speak'} after a code submission added new turns). */
  async function sendData(msg: Record<string, unknown>) {
    await room.value?.localParticipant.publishData(new TextEncoder().encode(JSON.stringify(msg)), { reliable: true, topic: 'interview' })
  }
  const micTrack = () => room.value?.localParticipant.getTrackPublication(Track.Source.Microphone)?.track?.mediaStreamTrack ?? null

  async function leave(endInterview = true) {
    await video?.dispose(); video = null
    await room.value?.disconnect()
    room.value = null
    if (endInterview) await api.endInterview(interviewId) // idempotent server-side
    state.value = 'ended'
  }

  onBeforeUnmount(() => { void video?.dispose(); room.value?.disconnect() })
  return { state, agentSpeaking, captions, error, interviewerSvg, interviewerLook, myLook, micEnabled, speaker, toggleMic, join, leave, sendData, micTrack, updateMyLook, updateInterviewerLook }
}

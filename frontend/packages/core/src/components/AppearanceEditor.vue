<script setup lang="ts">
// Appearance editor: the AI interviewer's look and the candidate's own video setup.
// Usage:  <AppearanceEditor lang="vi" @apply="onApply" />   (store: useAppearanceStore)
//  - before an interview: pass store.interviewer / store.candidate to api.createInterview
//  - during a call: onApply → useInterviewRoom().updateMyLook / updateInterviewerLook
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { createLocalVideoTrack, type LocalVideoTrack } from 'livekit-client'
import { BackgroundProcessor, supportsBackgroundProcessors, type BackgroundProcessorWrapper } from '@livekit/track-processors'
import { renderAvatarSvg, renderSceneSvg, svgToPngUrl } from '@iq/core/avatar/render'
import { CLOTH, HAIR, SKIN, type AvatarSpec, type CandidateAppearance, type InterviewerAppearance, type SceneKey } from '@iq/core/avatar/spec'
import { useAppearanceStore } from '@iq/core/stores/appearance'
import { touchUpFilter } from '@iq/core/video/candidateVideo'

const props = withDefaults(defineProps<{ lang?: 'vi' | 'en'; initialTab?: 'interviewer' | 'candidate' }>(), { lang: 'vi', initialTab: 'interviewer' })
const emit = defineEmits<{ apply: [payload: { interviewer?: InterviewerAppearance; candidate?: CandidateAppearance }] }>()

const store = useAppearanceStore()
const tab = ref(props.initialTab)
const t = (vi: string, en: string) => (props.lang === 'vi' ? vi : en)

const FIELD_TITLES: Record<keyof AvatarSpec, [string, string]> = {
  skin_tone: ['Màu da', 'Skin tone'], hair_style: ['Kiểu tóc', 'Hair'], hair_color: ['Màu tóc', 'Hair colour'],
  facial_hair: ['Râu', 'Facial hair'], eyewear: ['Kính', 'Glasses'], outfit: ['Trang phục', 'Outfit'],
  outfit_color: ['Màu trang phục', 'Outfit colour'], accessory: ['Phụ kiện', 'Accessory'], age: ['Độ tuổi', 'Age'],
}
const SWATCHES: Partial<Record<keyof AvatarSpec, Record<string, string>>> = { skin_tone: SKIN, hair_color: HAIR, outfit_color: CLOTH }
const avatarFields = computed(() => Object.keys(store.options?.avatar ?? {}) as (keyof AvatarSpec)[])

// The avatar being edited: interviewer's, or mine in avatar mode.
const editingAvatar = computed<AvatarSpec | null>(() =>
  tab.value === 'interviewer' ? store.interviewer.avatar : store.candidate.video_mode === 'avatar' ? store.candidate.avatar : null)
function setField(field: keyof AvatarSpec, value: string) {
  if (editingAvatar.value) (editingAvatar.value as unknown as Record<string, string>)[field] = value
}

// ---- previews
const talking = ref(false)
const mouth = ref<0 | 1 | 2>(0)
const talkTimer = window.setInterval(() => { mouth.value = talking.value ? ([0, 1, 2, 1] as const)[Math.floor(Math.random() * 4)] : 0 }, 120)
const interviewerPreview = computed(() => renderAvatarSvg(store.interviewer.avatar, {
  background: store.interviewer.background, demeanor: store.interviewer.demeanor, mouth: mouth.value, idPrefix: 'edi' }))
const myAvatarPreview = computed(() => store.candidate.avatar
  ? renderAvatarSvg(store.candidate.avatar, { background: store.candidate.avatar_background, demeanor: 'warm', mouth: mouth.value, idPrefix: 'edc' }) : '')
const sceneThumbs = computed(() => Object.fromEntries((store.options?.scenes ?? []).map((s) =>
  [s.key, renderSceneSvg(s.key as SceneKey, `th-${s.key}`)])))

// ---- live camera preview with the real processors (what the interviewer will see)
const videoEl = ref<HTMLVideoElement | null>(null)
const camTrack = shallowRef<LocalVideoTrack | null>(null)
let processor: BackgroundProcessorWrapper | null = null
const sceneUrls = new Map<string, string>()
const camError = ref('')

async function ensureCamera() {
  if (camTrack.value || tab.value !== 'candidate' || store.candidate.video_mode !== 'camera') return
  try {
    camTrack.value = await createLocalVideoTrack({ resolution: { width: 1280, height: 720 } })
    if (videoEl.value) camTrack.value.attach(videoEl.value)
    await syncBackground()
  } catch (e: any) { camError.value = e?.message ?? String(e) }
}
async function stopCamera() {
  processor = null
  camTrack.value?.stop()
  camTrack.value = null
}
async function syncBackground() {
  const track = camTrack.value
  const bg = store.candidate.background
  if (!track || !supportsBackgroundProcessors()) return
  if (bg.mode === 'none') { if (processor) { await track.stopProcessor(); processor = null } return }
  let imagePath = ''
  if (bg.mode === 'scene' && bg.scene) {
    if (!sceneUrls.has(bg.scene)) sceneUrls.set(bg.scene, await svgToPngUrl(renderSceneSvg(bg.scene)))
    imagePath = sceneUrls.get(bg.scene)!
  }
  if (bg.mode === 'image') imagePath = store.backgrounds.find((b) => b.id === bg.image_id)?.url ?? ''
  if ((bg.mode === 'scene' || bg.mode === 'image') && !imagePath) return
  const opts = bg.mode === 'blur'
    ? { mode: 'background-blur' as const, blurRadius: bg.blur_radius }
    : { mode: 'virtual-background' as const, imagePath }
  if (!processor) { processor = BackgroundProcessor(opts); await track.setProcessor(processor, true) }
  else await processor.switchTo(opts)
}
watch(() => [tab.value, store.candidate.video_mode], async () => {
  if (tab.value === 'candidate' && store.candidate.video_mode === 'camera') await ensureCamera()
  else await stopCamera()
})
watch(() => store.candidate.background, syncBackground, { deep: true })
const previewFilter = computed(() => touchUpFilter(store.candidate.touch_up))

// ---- presets & uploads
const presetName = ref('')
const presetDefault = ref(false)
const presetForPersona = ref(false)
const busy = ref(false)
async function savePreset() {
  if (!presetName.value.trim()) return
  busy.value = true
  try { await store.savePreset(tab.value, presetName.value.trim(), { isDefault: presetDefault.value, forPersona: presetForPersona.value }); presetName.value = '' }
  finally { busy.value = false }
}
const uploadError = ref('')
async function onUpload(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  uploadError.value = ''
  try { await store.uploadBackground(file) } catch (err: any) { uploadError.value = err?.message ?? String(err) }
}
function apply() {
  emit('apply', tab.value === 'interviewer'
    ? { interviewer: structuredClone(store.interviewer) }
    : { candidate: structuredClone(store.candidate) })
}

onMounted(async () => { if (!store.options) await store.load(); await ensureCamera() })
onBeforeUnmount(() => { window.clearInterval(talkTimer); void stopCamera(); sceneUrls.forEach((u) => URL.revokeObjectURL(u)) })
</script>

<template>
  <section class="ae">
    <nav class="ae-tabs" role="tablist">
      <button role="tab" :aria-selected="tab === 'interviewer'" @click="tab = 'interviewer'">{{ t('Người phỏng vấn', 'Interviewer') }}</button>
      <button role="tab" :aria-selected="tab === 'candidate'" @click="tab = 'candidate'">{{ t('Tôi (ứng viên)', 'Me (candidate)') }}</button>
    </nav>

    <div v-if="!store.options" class="ae-loading">…</div>
    <div v-else class="ae-body">
      <!-- ================= preview ================= -->
      <div class="ae-preview">
        <template v-if="tab === 'interviewer'">
          <div class="ae-stage" v-html="interviewerPreview" />
        </template>
        <template v-else-if="store.candidate.video_mode === 'camera'">
          <video ref="videoEl" class="ae-stage" autoplay muted playsinline
                 :style="{ filter: previewFilter, transform: store.candidate.mirror_self_view ? 'scaleX(-1)' : '' }" />
          <p v-if="camError" class="ae-error">{{ camError }}</p>
        </template>
        <template v-else-if="store.candidate.video_mode === 'avatar'">
          <div class="ae-stage" v-html="myAvatarPreview" />
        </template>
        <div v-else class="ae-stage ae-audio">🎙 {{ t('Chỉ âm thanh — người phỏng vấn sẽ không thấy hình bạn', 'Audio only — the interviewer will not see you') }}</div>
        <label v-if="tab === 'interviewer' || store.candidate.video_mode === 'avatar'" class="ae-inline">
          <input v-model="talking" type="checkbox"> {{ t('Thử nhép môi', 'Preview talking') }}
        </label>
      </div>

      <!-- ================= controls ================= -->
      <div class="ae-controls">
        <template v-if="tab === 'candidate'">
          <h4>{{ t('Chế độ hình ảnh', 'Video mode') }}</h4>
          <div class="ae-chips">
            <button v-for="m in store.options.video_modes" :key="m.key" :aria-pressed="store.candidate.video_mode === m.key"
                    @click="store.setVideoMode(m.key as CandidateAppearance['video_mode'])">{{ m.label[lang] }}</button>
          </div>
        </template>

        <!-- avatar parts (interviewer, or me in avatar mode) -->
        <template v-if="editingAvatar">
          <div v-for="field in avatarFields" :key="field" class="ae-field">
            <h4>{{ FIELD_TITLES[field][lang === 'vi' ? 0 : 1] }}</h4>
            <div class="ae-chips">
              <button v-for="o in store.options.avatar[field]" :key="o.key" :title="o.label[lang]"
                      :aria-pressed="editingAvatar[field] === o.key" :class="{ swatch: SWATCHES[field] }"
                      :style="SWATCHES[field] ? { background: SWATCHES[field]![o.key] } : undefined"
                      @click="setField(field, o.key)">
                <span v-if="!SWATCHES[field]">{{ o.label[lang] }}</span>
              </button>
            </div>
          </div>
        </template>

        <!-- scene (interviewer background / my avatar background) -->
        <template v-if="tab === 'interviewer' || store.candidate.video_mode === 'avatar'">
          <h4>{{ t('Phông nền', 'Background') }}</h4>
          <div class="ae-scenes">
            <button v-for="s in store.options.scenes" :key="s.key" :title="s.label[lang]"
                    :aria-pressed="(tab === 'interviewer' ? store.interviewer.background : store.candidate.avatar_background) === s.key"
                    @click="tab === 'interviewer' ? (store.interviewer.background = s.key as SceneKey) : (store.candidate.avatar_background = s.key as SceneKey)">
              <span v-html="sceneThumbs[s.key]" />
            </button>
          </div>
        </template>

        <template v-if="tab === 'interviewer'">
          <h4>{{ t('Thái độ', 'Demeanor') }}</h4>
          <div class="ae-chips">
            <button v-for="d in store.options.demeanors" :key="d.key" :aria-pressed="store.interviewer.demeanor === d.key"
                    @click="store.interviewer.demeanor = d.key as InterviewerAppearance['demeanor']">{{ d.label[lang] }}</button>
          </div>
        </template>

        <!-- camera background + touch-up -->
        <template v-if="tab === 'candidate' && store.candidate.video_mode === 'camera'">
          <h4>{{ t('Phông nền camera', 'Camera background') }}</h4>
          <div class="ae-chips">
            <button v-for="m in store.options.background_modes" :key="m.key" :aria-pressed="store.candidate.background.mode === m.key"
                    @click="store.candidate.background.mode = m.key as CandidateAppearance['background']['mode']">{{ m.label[lang] }}</button>
          </div>
          <label v-if="store.candidate.background.mode === 'blur'" class="ae-slider">
            {{ t('Độ mờ', 'Blur') }}
            <input v-model.number="store.candidate.background.blur_radius" type="range"
                   :min="store.options.blur_radius.min" :max="store.options.blur_radius.max">
          </label>
          <div v-if="store.candidate.background.mode === 'scene'" class="ae-scenes">
            <button v-for="s in store.options.scenes" :key="s.key" :title="s.label[lang]"
                    :aria-pressed="store.candidate.background.scene === s.key" @click="store.candidate.background.scene = s.key as SceneKey">
              <span v-html="sceneThumbs[s.key]" />
            </button>
          </div>
          <div v-if="store.candidate.background.mode === 'image'" class="ae-images">
            <figure v-for="b in store.backgrounds" :key="b.id" :aria-pressed="store.candidate.background.image_id === b.id">
              <img :src="b.url" alt="" @click="store.candidate.background.image_id = b.id">
              <button :title="t('Xoá', 'Delete')" @click="store.deleteBackground(b.id)">✕</button>
            </figure>
            <label class="ae-upload">+ {{ t('Tải ảnh', 'Upload') }}
              <input type="file" :accept="store.options.upload.types.join(',')" hidden @change="onUpload">
            </label>
            <p v-if="uploadError" class="ae-error">{{ uploadError }}</p>
          </div>

          <h4>{{ t('Ánh sáng & màu', 'Light & colour') }}</h4>
          <label v-for="(range, key) in store.options.touch_up" :key="key" class="ae-slider">
            {{ { brightness: t('Độ sáng', 'Brightness'), contrast: t('Tương phản', 'Contrast'), warmth: t('Ấm / lạnh', 'Warmth') }[key] }}
            <input v-model.number="store.candidate.touch_up[key]" type="range" :min="range.min" :max="range.max" :step="range.step">
          </label>
          <label class="ae-inline"><input v-model="store.candidate.mirror_self_view" type="checkbox">
            {{ t('Lật ảnh khi tự xem (người khác vẫn thấy đúng chiều)', 'Mirror my self-view (others see it unmirrored)') }}</label>
        </template>

        <!-- presets -->
        <h4>{{ t('Mẫu đã lưu', 'Saved looks') }}</h4>
        <div class="ae-chips">
          <span v-for="p in (tab === 'interviewer' ? store.interviewerPresets : store.candidatePresets)" :key="p.id" class="ae-preset">
            <button @click="store.applyPreset(p)">{{ p.is_default ? '★ ' : '' }}{{ p.name }}</button>
            <button :title="t('Xoá', 'Delete')" @click="store.deletePreset(p.id)">✕</button>
          </span>
        </div>
        <div class="ae-save">
          <input v-model="presetName" maxlength="60" :placeholder="t('Tên mẫu…', 'Look name…')">
          <label class="ae-inline"><input v-model="presetDefault" type="checkbox"> {{ t('Mặc định', 'Default') }}</label>
          <label v-if="tab === 'interviewer' && store.persona" class="ae-inline">
            <input v-model="presetForPersona" type="checkbox"> {{ t('Chỉ cho chuyên gia này', 'Only for this expert') }}</label>
          <button :disabled="busy || !presetName.trim()" @click="savePreset">{{ t('Lưu mẫu', 'Save look') }}</button>
        </div>

        <button class="ae-apply" @click="apply">{{ t('Áp dụng', 'Apply') }}</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.ae { display: flex; flex-direction: column; gap: 12px; font-size: 14px; }
.ae-tabs { display: flex; gap: 4px; }
.ae-tabs button[aria-selected="true"] { font-weight: 600; border-bottom: 2px solid currentColor; }
.ae-body { display: grid; grid-template-columns: minmax(280px, 1.2fr) 1fr; gap: 20px; }
@media (max-width: 800px) {
  .ae-body { grid-template-columns: 1fr; }
  /* Phones: one page scroll (no nested scroll); keep the preview pinned while editing. */
  .ae-controls { max-height: none; overflow: visible; }
  .ae-preview { z-index: 2; background: var(--iq-surface); padding-bottom: 8px; }
}
.ae-preview { position: sticky; top: 0; align-self: start; display: flex; flex-direction: column; gap: 8px; }
.ae-stage { width: 100%; aspect-ratio: 16 / 9; border-radius: 12px; overflow: hidden; background: #111; object-fit: cover; display: block; }
.ae-stage :deep(svg) { width: 100%; height: 100%; display: block; }
.ae-audio { display: grid; place-items: center; color: #ddd; padding: 16px; text-align: center; }
.ae-controls { display: flex; flex-direction: column; gap: 6px; max-height: 70vh; overflow: auto; padding-right: 4px; }
.ae-controls h4 { margin: 10px 0 2px; font-size: 13px; opacity: .75; }
.ae-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.ae-chips button { border: 1px solid #ccd; border-radius: 999px; padding: 4px 10px; background: #fff; cursor: pointer; }
.ae-chips button[aria-pressed="true"] { border-color: #4f8cff; box-shadow: 0 0 0 2px #4f8cff33; }
.ae-chips .swatch { width: 26px; height: 26px; padding: 0; border-radius: 50%; }
.ae-scenes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.ae-scenes button { padding: 0; border: 2px solid transparent; border-radius: 8px; overflow: hidden; cursor: pointer; }
.ae-scenes button[aria-pressed="true"] { border-color: #4f8cff; }
.ae-scenes :deep(svg) { width: 100%; height: auto; display: block; }
.ae-images { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.ae-images figure { position: relative; margin: 0; width: 96px; aspect-ratio: 16 / 9; border-radius: 6px; overflow: hidden; border: 2px solid transparent; }
.ae-images figure[aria-pressed="true"] { border-color: #4f8cff; }
.ae-images img { width: 100%; height: 100%; object-fit: cover; cursor: pointer; }
.ae-images figure button { position: absolute; top: 2px; right: 2px; font-size: 10px; }
.ae-upload { cursor: pointer; border: 1px dashed #99a; border-radius: 6px; padding: 10px; }
.ae-slider { display: grid; grid-template-columns: 110px 1fr; align-items: center; gap: 8px; }
.ae-inline { display: inline-flex; gap: 6px; align-items: center; }
.ae-preset { display: inline-flex; }
.ae-save { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 4px; }
.ae-apply { margin-top: 12px; align-self: flex-start; padding: 8px 18px; border-radius: 8px; background: #4f8cff; color: #fff; border: 0; cursor: pointer; }
.ae-error { color: #c0392b; margin: 4px 0; }
</style>

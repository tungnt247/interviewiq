// Avatar & appearance spec — keys MUST match backend app/appearance/schemas.py
// (enforced by backend test tests/test_appearance.py::test_frontend_spec_in_sync).
// Labels (vi/en) come from GET /appearance/options; this file owns keys + colours only.

export const SKIN_TONES = ['light', 'fair', 'medium', 'olive', 'tan', 'deep'] as const
export const HAIR_STYLES = ['short', 'buzz', 'side_part', 'long_straight', 'long_wavy', 'bob', 'bun', 'ponytail', 'curly', 'bald'] as const
export const HAIR_COLORS = ['black', 'dark_brown', 'brown', 'auburn', 'blonde', 'gray'] as const
export const FACIAL_HAIR = ['none', 'stubble', 'beard', 'mustache'] as const
export const EYEWEAR = ['none', 'round', 'square'] as const
export const OUTFITS = ['suit', 'blazer', 'shirt', 'polo', 'sweater', 'hoodie'] as const
export const OUTFIT_COLORS = ['navy', 'charcoal', 'black', 'white', 'light_blue', 'burgundy', 'beige', 'green'] as const
export const ACCESSORIES = ['none', 'headset', 'lanyard', 'earrings'] as const
export const AGES = ['young', 'adult', 'senior'] as const
export const BACKGROUNDS = ['modern_office', 'meeting_room', 'home_office', 'japanese_office', 'coworking', 'plain_light', 'plain_dark'] as const
export const DEMEANORS = ['warm', 'neutral', 'serious'] as const

export type SkinTone = (typeof SKIN_TONES)[number]
export type HairStyle = (typeof HAIR_STYLES)[number]
export type HairColor = (typeof HAIR_COLORS)[number]
export type FacialHair = (typeof FACIAL_HAIR)[number]
export type Eyewear = (typeof EYEWEAR)[number]
export type Outfit = (typeof OUTFITS)[number]
export type OutfitColor = (typeof OUTFIT_COLORS)[number]
export type Accessory = (typeof ACCESSORIES)[number]
export type Age = (typeof AGES)[number]
export type SceneKey = (typeof BACKGROUNDS)[number]
export type Demeanor = (typeof DEMEANORS)[number]

export interface AvatarSpec {
  skin_tone: SkinTone
  hair_style: HairStyle
  hair_color: HairColor
  facial_hair: FacialHair
  eyewear: Eyewear
  outfit: Outfit
  outfit_color: OutfitColor
  accessory: Accessory
  age: Age
}

export interface InterviewerAppearance {
  renderer: 'illustrated' | 'provider_video'
  avatar: AvatarSpec
  background: SceneKey
  demeanor: Demeanor
}

export interface CandidateAppearance {
  video_mode: 'camera' | 'avatar' | 'audio_only'
  avatar: AvatarSpec | null
  avatar_background: SceneKey
  background: { mode: 'none' | 'blur' | 'scene' | 'image'; blur_radius: number; scene: SceneKey | null; image_id: string | null }
  touch_up: { brightness: number; contrast: number; warmth: number }
  mirror_self_view: boolean
}

export const SKIN: Record<SkinTone, string> = {
  light: '#F6D7C3', fair: '#EEC1A0', medium: '#D9A07A', olive: '#C68E5F', tan: '#A86B45', deep: '#6E4530',
}
export const HAIR: Record<HairColor, string> = {
  black: '#1E1B1A', dark_brown: '#3B2A20', brown: '#6B4630', auburn: '#8A3B24', blonde: '#D8B46A', gray: '#A9A9A9',
}
export const CLOTH: Record<OutfitColor, string> = {
  navy: '#1F2E4D', charcoal: '#3A3F47', black: '#16181C', white: '#F2F2F0', light_blue: '#9EC3E6', burgundy: '#6E1F2E', beige: '#CDB89A', green: '#2F5D50',
}

export const DEFAULT_AVATAR: AvatarSpec = {
  skin_tone: 'medium', hair_style: 'short', hair_color: 'black', facial_hair: 'none', eyewear: 'none',
  outfit: 'shirt', outfit_color: 'light_blue', accessory: 'none', age: 'adult',
}

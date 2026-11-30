// Illustrated avatar renderer: AvatarSpec → SVG string (16:9, 640×360, video-tile shaped).
// Pure function, no DOM — used for the interviewer tile, the editor preview, and to
// pre-render frames for the candidate "avatar mode" video track.
// All characters are composed from generic parts; there is no way to upload a face,
// so avatars can't be made to impersonate a real person.
import { CLOTH, HAIR, SKIN, type AvatarSpec, type Demeanor, type SceneKey } from './spec'

export interface RenderOptions {
  background?: SceneKey | null // null → transparent (e.g. overlay use)
  demeanor?: Demeanor
  mouth?: 0 | 1 | 2 // 0 closed, 1 half open, 2 open (driven by speech level)
  blink?: boolean
  idPrefix?: string // unique per instance: gradient ids must not collide on a page
}

const CX = 320
const shade = (hex: string, amt: number): string => {
  const n = parseInt(hex.slice(1), 16)
  const f = (c: number) => Math.max(0, Math.min(255, Math.round(c + (amt < 0 ? c : 255 - c) * amt)))
  const r = f(n >> 16), g = f((n >> 8) & 255), b = f(n & 255)
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1).toUpperCase()}`
}
const isLight = (hex: string) => {
  const n = parseInt(hex.slice(1), 16)
  return (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) > 170
}

// ------------------------------------------------------------------ scenes
function scene(key: SceneKey, id: string): string {
  switch (key) {
    case 'modern_office':
      return `<defs><linearGradient id="${id}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#BFDDF7"/><stop offset="1" stop-color="#EEF6FD"/></linearGradient></defs>
<rect width="640" height="360" fill="#E7EAEE"/>
<rect x="420" y="28" width="190" height="210" rx="4" fill="url(#${id}sky)" stroke="#C9CFD6" stroke-width="6"/>
<path d="M515 28V238M420 133H610" stroke="#C9CFD6" stroke-width="5"/>
<path d="M440 238 L470 180 L500 238Z M480 238 L520 160 L560 238Z" fill="#D7E3EE" opacity=".8"/>
<rect x="0" y="300" width="640" height="60" fill="#D9DDE2"/>
<rect x="62" y="250" width="44" height="52" rx="6" fill="#B8C0C8"/>
<g fill="#4F8A62"><ellipse cx="72" cy="226" rx="12" ry="30" transform="rotate(-22 72 226)"/><ellipse cx="96" cy="222" rx="12" ry="32" transform="rotate(20 96 222)"/><ellipse cx="84" cy="212" rx="11" ry="36"/></g>`
    case 'meeting_room':
      return `<rect width="640" height="360" fill="#EFEDE8"/>
<rect x="36" y="36" width="210" height="128" rx="6" fill="#FFFFFF" stroke="#BFC4C9" stroke-width="5"/>
<path d="M60 70H180M60 92H220M60 114H150" stroke="#7AA7D8" stroke-width="4" stroke-linecap="round"/>
<path d="M60 136H120" stroke="#E08A6B" stroke-width="4" stroke-linecap="round"/>
<rect x="470" y="40" width="120" height="80" rx="4" fill="#3A3F47"/><rect x="478" y="48" width="104" height="64" fill="#5C7FA6"/>
<rect x="0" y="318" width="640" height="42" fill="#8B6B4A"/><rect x="0" y="318" width="640" height="6" fill="#A2805C"/>`
    case 'home_office':
      return `<rect width="640" height="360" fill="#F2E4D3"/>
<rect x="440" y="96" width="170" height="8" fill="#9B7A57"/><rect x="440" y="190" width="170" height="8" fill="#9B7A57"/>
<g><rect x="452" y="54" width="14" height="42" fill="#6E1F2E"/><rect x="468" y="60" width="12" height="36" fill="#2F5D50"/><rect x="482" y="50" width="16" height="46" fill="#1F2E4D"/><rect x="500" y="62" width="12" height="34" fill="#CDB89A"/>
<rect x="456" y="150" width="16" height="40" fill="#D08C4F"/><rect x="474" y="144" width="12" height="46" fill="#3A3F47"/><circle cx="560" cy="172" r="16" fill="#4F8A62"/><rect x="550" y="176" width="20" height="14" rx="3" fill="#B8865B"/></g>
<rect x="40" y="60" width="110" height="80" rx="3" fill="#FFFFFF" stroke="#9B7A57" stroke-width="6"/><path d="M52 128 L82 92 L104 116 L120 100 L138 128Z" fill="#9EC3E6"/>`
    case 'japanese_office':
      return `<rect width="640" height="360" fill="#F4F0E6"/>
<g stroke="#BFA984" stroke-width="4" fill="#FBF8F1"><rect x="430" y="24" width="180" height="250"/></g>
<path d="M490 24V274M550 24V274M430 86H610M430 148H610M430 210H610" stroke="#BFA984" stroke-width="3"/>
<rect x="0" y="300" width="640" height="60" fill="#E2D7C1"/>
<rect x="60" y="262" width="50" height="40" rx="4" fill="#5A5048"/>
<path d="M85 262 C82 236, 70 226, 58 222 M85 262 C88 232, 104 220, 118 218 M85 262 V214" stroke="#5A4636" stroke-width="5" fill="none" stroke-linecap="round"/>
<g fill="#5E8C5A"><ellipse cx="58" cy="218" rx="20" ry="10"/><ellipse cx="118" cy="214" rx="22" ry="11"/><ellipse cx="85" cy="208" rx="18" ry="10"/></g>`
    case 'coworking':
      return `<rect width="640" height="360" fill="#E4E0D8"/>
<g fill="#CFC6B8">${Array.from({ length: 8 }, (_, i) => `<rect x="${i * 82}" y="0" width="70" height="360" opacity="${i % 2 ? 0.35 : 0.18}"/>`).join('')}</g>
<g stroke="#3A3F47" stroke-width="2"><path d="M110 0V70M520 0V90"/></g>
<g fill="#2B2F36"><path d="M90 70 H130 L122 92 H98Z"/><path d="M500 90 H540 L532 112 H508Z"/></g>
<g fill="#FFE7A8" opacity=".85"><ellipse cx="110" cy="96" rx="12" ry="5"/><ellipse cx="520" cy="116" rx="12" ry="5"/></g>`
    case 'plain_dark':
      return `<defs><radialGradient id="${id}bg" cx=".5" cy=".4" r=".8"><stop offset="0" stop-color="#353B45"/><stop offset="1" stop-color="#181B20"/></radialGradient></defs><rect width="640" height="360" fill="url(#${id}bg)"/>`
    case 'plain_light':
    default:
      return `<defs><radialGradient id="${id}bg" cx=".5" cy=".4" r=".8"><stop offset="0" stop-color="#F7F9FB"/><stop offset="1" stop-color="#DDE3EA"/></radialGradient></defs><rect width="640" height="360" fill="url(#${id}bg)"/>`
  }
}

// ------------------------------------------------------------------ body / outfit
const BODY = 'M150 360 C160 302, 222 274, 292 264 L348 264 C418 274, 480 302, 490 360 Z'

function outfit(s: AvatarSpec, skin: string): string {
  const c = CLOTH[s.outfit_color]
  const dark = shade(c, -0.25)
  const line = isLight(c) ? shade(c, -0.35) : shade(c, 0.25)
  const body = `<path d="${BODY}" fill="${c}"/>`
  switch (s.outfit) {
    case 'suit': {
      const tie = s.outfit_color === 'burgundy' ? CLOTH.navy : CLOTH.burgundy
      return `${body}<path d="M294 264 L346 264 L320 340Z" fill="#F4F4F2"/>
<path d="M300 262 L320 282 L298 290Z M340 262 L320 282 L342 290Z" fill="#FFFFFF" stroke="#D5D5D2" stroke-width="1"/>
<path d="M314 280 L326 280 L331 322 L320 340 L309 322Z" fill="${tie}"/><path d="M313 272 L327 272 L325 282 L315 282Z" fill="${shade(tie, -0.2)}"/>
<path d="M292 264 L320 342 L276 300 L286 270Z M348 264 L320 342 L364 300 L354 270Z" fill="${dark}"/>`
    }
    case 'blazer': {
      const inner = isLight(c) ? '#2B2F36' : '#F4F4F2'
      return `${body}<path d="M296 264 Q320 286 344 264 L340 360 L300 360Z" fill="${inner}"/>
<path d="M292 264 L314 360 L272 300 L284 270Z M348 264 L326 360 L368 300 L356 270Z" fill="${dark}"/>`
    }
    case 'shirt':
      return `${body}<path d="M298 258 L320 278 L302 292 L290 268Z M342 258 L320 278 L338 292 L350 268Z" fill="${shade(c, 0.12)}" stroke="${line}" stroke-width="1.5"/>
<path d="M320 280 V360" stroke="${line}" stroke-width="2"/><g fill="${line}"><circle cx="320" cy="298" r="2.4"/><circle cx="320" cy="322" r="2.4"/><circle cx="320" cy="346" r="2.4"/></g>`
    case 'polo':
      return `${body}<path d="M300 260 L320 274 L306 284 L294 270Z M340 260 L320 274 L334 284 L346 270Z" fill="${shade(c, 0.1)}" stroke="${line}" stroke-width="1.5"/>
<path d="M320 274 V312" stroke="${line}" stroke-width="2"/><g fill="${line}"><circle cx="320" cy="288" r="2.2"/><circle cx="320" cy="302" r="2.2"/></g>`
    case 'sweater':
      return `${body}<path d="M292 266 Q320 292 348 266" stroke="${dark}" stroke-width="9" fill="none" stroke-linecap="round"/>
<path d="M210 360 V330 M430 360 V330" stroke="${dark}" stroke-width="3" opacity=".5"/>`
    case 'hoodie':
    default:
      return `${body}<path d="M262 276 Q320 306 378 276 Q366 252 320 250 Q274 252 262 276Z" fill="${dark}"/>
<path d="M292 268 Q320 286 348 268" stroke="${skin}" stroke-width="0" fill="none"/>
<path d="M306 286 L302 330 M334 286 L338 330" stroke="${line}" stroke-width="3" stroke-linecap="round"/>
<g fill="${line}"><circle cx="302" cy="332" r="3"/><circle cx="338" cy="332" r="3"/></g>`
  }
}

// ------------------------------------------------------------------ hair
function hairBack(s: AvatarSpec, h: string): string {
  switch (s.hair_style) {
    case 'long_straight':
      return `<path d="M256 140 C250 82, 290 60, 320 60 C350 60, 390 82, 384 140 L392 288 C372 298, 352 294, 340 286 L300 286 C288 294, 268 298, 248 288Z" fill="${shade(h, -0.12)}"/>`
    case 'long_wavy':
      return `<path d="M256 140 C250 82, 290 60, 320 60 C350 60, 390 82, 384 140 C392 180, 382 200, 394 236 C404 264, 384 292, 362 288 C350 296, 336 284, 330 290 L310 290 C304 284, 290 296, 278 288 C256 292, 236 264, 246 236 C258 200, 248 180, 256 140Z" fill="${shade(h, -0.12)}"/>`
    case 'bob':
      return `<path d="M252 150 C248 82, 290 62, 320 62 C350 62, 392 82, 388 150 L392 226 Q372 240 352 230 L288 230 Q268 240 248 226Z" fill="${shade(h, -0.1)}"/>`
    case 'bun':
      return `<circle cx="320" cy="60" r="24" fill="${h}"/><circle cx="312" cy="54" r="6" fill="${shade(h, 0.15)}" opacity=".5"/>`
    case 'ponytail':
      return `<path d="M360 92 C404 102, 414 166, 398 232 C392 254, 378 252, 376 236 C386 180, 380 132, 350 104Z" fill="${shade(h, -0.08)}"/>`
    case 'curly':
      return `<g fill="${shade(h, -0.1)}"><circle cx="258" cy="168" r="16"/><circle cx="382" cy="168" r="16"/><circle cx="262" cy="196" r="12"/><circle cx="378" cy="196" r="12"/></g>`
    default:
      return ''
  }
}

function hairFront(s: AvatarSpec, h: string): string {
  const hi = shade(h, 0.18)
  switch (s.hair_style) {
    case 'short':
      return `<path d="M259 150 C254 94, 285 66, 322 66 C360 66, 388 94, 381 150 C376 120, 362 104, 342 98 C320 110, 290 106, 268 118 C264 128, 261 138, 259 150Z" fill="${h}"/><path d="M300 76 C320 70, 346 74, 360 86" stroke="${hi}" stroke-width="3" fill="none" opacity=".5"/>`
    case 'buzz':
      return `<path d="M263 140 C262 92, 290 74, 320 74 C350 74, 378 92, 377 140 C372 112, 352 98, 320 98 C288 98, 268 112, 263 140Z" fill="${h}" opacity=".9"/>`
    case 'side_part':
      return `<path d="M257 152 C251 96, 284 62, 326 64 C366 66, 389 98, 383 152 C379 124, 369 108, 352 100 C330 94, 300 104, 282 96 C272 110, 263 128, 257 152Z" fill="${h}"/><path d="M302 70 Q296 84 284 96" stroke="${shade(h, -0.3)}" stroke-width="2.5" fill="none"/><path d="M314 70 C336 66, 360 74, 372 92" stroke="${hi}" stroke-width="3" fill="none" opacity=".5"/>`
    case 'long_straight':
    case 'long_wavy':
      return `<path d="M260 152 C256 96, 290 68, 320 68 C350 68, 384 96, 380 152 C374 116, 352 90, 322 86 L318 86 C288 90, 266 116, 260 152Z" fill="${h}"/>
<path d="M262 124 C254 172, 258 222, 252 262 L270 264 C268 222, 268 172, 276 132Z M378 124 C386 172, 382 222, 388 262 L370 264 C372 222, 372 172, 364 132Z" fill="${h}"/>`
    case 'bob':
      return `<path d="M260 150 C258 92, 290 70, 320 70 C350 70, 382 92, 380 150 C372 120, 352 112, 320 114 C288 112, 268 120, 260 150Z" fill="${h}"/>
<path d="M262 130 C256 170, 258 204, 254 226 L270 228 C268 200, 268 168, 274 138Z M378 130 C384 170, 382 204, 386 226 L370 228 C372 200, 372 168, 366 138Z" fill="${h}"/>`
    case 'bun':
    case 'ponytail':
      return `<path d="M262 142 C260 90, 290 70, 320 70 C350 70, 380 90, 378 142 C370 110, 350 96, 320 96 C290 96, 270 110, 262 142Z" fill="${h}"/><path d="M296 80 C312 74, 336 74, 352 84" stroke="${hi}" stroke-width="3" fill="none" opacity=".45"/>`
    case 'curly':
      return `<g fill="${h}">${[[266, 132, 20], [274, 102, 22], [296, 82, 24], [322, 74, 25], [348, 82, 24], [368, 102, 22], [376, 132, 20], [308, 98, 14], [336, 98, 14]].map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}"/>`).join('')}</g>`
    case 'bald':
      return `<ellipse cx="300" cy="96" rx="18" ry="9" fill="#FFFFFF" opacity=".18" transform="rotate(-18 300 96)"/>`
    default:
      return ''
  }
}

// ------------------------------------------------------------------ face
function face(s: AvatarSpec, o: Required<Pick<RenderOptions, 'demeanor' | 'mouth' | 'blink'>>): string {
  const skin = SKIN[s.skin_tone]
  const line = shade(skin, -0.45)
  const brow = s.hair_style === 'bald' ? shade(HAIR[s.hair_color], -0.1) : shade(HAIR[s.hair_color], -0.05)
  const eyes = [298, 342].map((x) => o.blink
    ? `<path d="M${x - 6} 149 Q${x} 153 ${x + 6} 149" stroke="#2A2A2A" stroke-width="2.5" fill="none" stroke-linecap="round"/>`
    : `<ellipse cx="${x}" cy="148" rx="5.5" ry="6.5" fill="#2A2A2A"/><circle cx="${x + 1.8}" cy="145.6" r="1.7" fill="#FFFFFF"/>`).join('')
  const brows = {
    warm: 'M287 133 Q298 125 309 131 M331 131 Q342 125 353 133',
    neutral: 'M288 131 L309 129 M331 129 L352 131',
    serious: 'M288 127 L309 133 M331 133 L352 127',
  }[o.demeanor]
  const lips = shade(skin, -0.3)
  const mouth = o.mouth === 0
    ? `<path d="${{ warm: 'M304 194 Q320 207 336 194', neutral: 'M306 197 Q320 202 334 197', serious: 'M307 198 L333 198' }[o.demeanor]}" stroke="${lips}" stroke-width="3" fill="none" stroke-linecap="round"/>`
    : `<ellipse cx="320" cy="198" rx="${o.mouth === 1 ? 9 : 11}" ry="${o.mouth === 1 ? 4 : 7.5}" fill="#5A2A2A"/><path d="M${o.mouth === 1 ? 312 : 310} 195 H${o.mouth === 1 ? 328 : 330}" stroke="#FFFFFF" stroke-width="2" opacity=".85"/>`
  const cheeks = o.demeanor === 'warm'
    ? `<g fill="#E07A6E" opacity=".16"><circle cx="288" cy="178" r="10"/><circle cx="352" cy="178" r="10"/></g>` : ''
  const age = s.age === 'senior'
    ? `<g stroke="${line}" stroke-width="1.6" fill="none" opacity=".45" stroke-linecap="round"><path d="M298 110 Q320 105 342 110 M302 118 Q320 114 338 118"/><path d="M300 180 Q296 190 300 200 M340 180 Q344 190 340 200"/><path d="M284 152 l-6 2 M356 152 l6 2"/></g>`
    : s.age === 'young' ? '' : `<path d="M300 182 Q298 188 301 194 M340 182 Q342 188 339 194" stroke="${line}" stroke-width="1.2" fill="none" opacity=".2"/>`
  return `${cheeks}${age}${eyes}<path d="${brows}" stroke="${brow}" stroke-width="4" fill="none" stroke-linecap="round"/>
<path d="M320 152 Q314 172 318 178 Q322 180 326 177" stroke="${line}" stroke-width="2" fill="none" stroke-linecap="round" opacity=".55"/>${mouth}`
}

function facialHair(s: AvatarSpec, h: string): string {
  switch (s.facial_hair) {
    case 'stubble':
      return `<path d="M270 170 C276 205, 298 222, 320 222 C342 222, 364 205, 370 170 C360 196, 344 208, 320 208 C296 208, 280 196, 270 170Z" fill="${h}" opacity=".22"/>`
    case 'beard':
      return `<path d="M266 160 C268 212, 294 238, 320 238 C346 238, 372 212, 374 160 C366 186, 350 192, 338 190 Q320 184 302 190 C290 192, 274 186, 266 160Z" fill="${h}"/>`
    case 'mustache':
      return `<path d="M302 189 Q312 182 320 186 Q328 182 338 189 Q330 194 320 191 Q310 194 302 189Z" fill="${h}"/>`
    default:
      return ''
  }
}

function eyewear(s: AvatarSpec): string {
  const frame = `stroke="#2B2B2B" stroke-width="2.5" fill="#FFFFFF" fill-opacity=".08"`
  const temples = `<path d="M285 146 L264 143 M355 146 L376 143" stroke="#2B2B2B" stroke-width="2.5"/>`
  if (s.eyewear === 'round')
    return `<circle cx="298" cy="148" r="13" ${frame}/><circle cx="342" cy="148" r="13" ${frame}/><path d="M311 147 Q320 142 329 147" stroke="#2B2B2B" stroke-width="2.5" fill="none"/>${temples}`
  if (s.eyewear === 'square')
    return `<rect x="284" y="138" width="28" height="20" rx="5" ${frame}/><rect x="328" y="138" width="28" height="20" rx="5" ${frame}/><path d="M312 146 Q320 142 328 146" stroke="#2B2B2B" stroke-width="2.5" fill="none"/>${temples}`
  return ''
}

function accessory(s: AvatarSpec): string {
  switch (s.accessory) {
    case 'headset':
      return `<path d="M258 150 C254 58, 386 58, 382 150" stroke="#2B2B2B" stroke-width="7" fill="none" stroke-linecap="round"/>
<rect x="248" y="134" width="18" height="34" rx="7" fill="#2B2B2B"/><rect x="374" y="134" width="18" height="34" rx="7" fill="#2B2B2B"/>
<path d="M258 166 Q266 200 298 204" stroke="#2B2B2B" stroke-width="3.5" fill="none" stroke-linecap="round"/><circle cx="300" cy="204" r="4.5" fill="#2B2B2B"/>`
    case 'earrings':
      return `<g fill="#D4AF37"><circle cx="262" cy="170" r="3.5"/><circle cx="378" cy="170" r="3.5"/></g>`
    case 'lanyard':
      return `<path d="M300 264 L313 326 M340 264 L327 326" stroke="#2C6DB5" stroke-width="4"/>
<rect x="304" y="322" width="32" height="38" rx="3" fill="#FFFFFF" stroke="#C9CFD6"/><rect x="304" y="322" width="32" height="9" rx="3" fill="#2C6DB5"/>`
    default:
      return ''
  }
}

export function renderAvatarSvg(spec: AvatarSpec, opts: RenderOptions = {}): string {
  const id = opts.idPrefix ?? 'av'
  const o = { demeanor: opts.demeanor ?? 'neutral', mouth: opts.mouth ?? 0, blink: opts.blink ?? false } as const
  const skin = SKIN[spec.skin_tone]
  const skinShade = shade(skin, -0.14)
  const hair = HAIR[spec.hair_color]
  const bg = opts.background === null ? '' : scene(opts.background ?? 'plain_light', id)
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="640" height="360" role="img" aria-label="Interview avatar">
${bg}
${hairBack(spec, hair)}
${outfit(spec, skin)}
<path d="M296 196 H344 V262 Q320 276 296 262Z" fill="${skinShade}"/>
<ellipse cx="262" cy="152" rx="9" ry="15" fill="${skinShade}"/><ellipse cx="378" cy="152" rx="9" ry="15" fill="${skinShade}"/>
<path d="M262 140 C262 90, 290 78, ${CX} 78 C350 78, 378 90, 378 140 C378 190, 352 222, ${CX} 222 C288 222, 262 190, 262 140Z" fill="${skin}"/>
${facialHair(spec, hair)}
${face(spec, o)}
${hairFront(spec, hair)}
${eyewear(spec)}
${accessory(spec)}
</svg>`
}

/** Scene only (no person) — used as a built-in virtual background for the camera. */
export function renderSceneSvg(key: SceneKey, idPrefix = 'sc'): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="1280" height="720">${scene(key, idPrefix)}</svg>`
}

/** Rasterise an SVG string to a PNG object URL (WebGL/segmentation need a bitmap). */
export async function svgToPngUrl(svg: string, width = 1280, height = 720): Promise<string> {
  const img = await svgToImage(svg)
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  canvas.getContext('2d')!.drawImage(img, 0, 0, width, height)
  const blob = await new Promise<Blob>((res, rej) => canvas.toBlob((b) => (b ? res(b) : rej(new Error('toBlob failed'))), 'image/png'))
  return URL.createObjectURL(blob)
}

export function svgToImage(svg: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
  })
}

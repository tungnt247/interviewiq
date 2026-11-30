// E2E for the v0.6 AI features (run after web.mjs: same user, one evaluated interview).
import puppeteer from 'puppeteer-core'

const BASE = process.env.BASE ?? 'http://localhost:5173'
const API = 'http://localhost:8000'
const TAG = process.env.TAG ?? 'ai'
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new',
  args: ['--no-sandbox', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--lang=vi-VN'] })
const page = await browser.newPage()
const errors = []
const out = {}
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
page.on('console', (m) => { if (m.type() === 'error' && !/favicon|fonts\.g/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)) })
page.on('dialog', (d) => d.accept())
await page.setViewport({ width: 1440, height: 900 })
await page.evaluateOnNewDocument(() => { if (!localStorage.getItem('iq.locale')) localStorage.setItem('iq.locale', 'vi') })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const shot = (n, full = false) => page.screenshot({ path: `/tmp/e2e/shots/${TAG}-${n}.png`, fullPage: full })
const waitText = (text, timeout = 20000) => page.waitForFunction((t) => document.body.innerText.includes(t), { timeout }, text)
const go = (p) => page.goto(`${BASE}${p}`, { waitUntil: 'networkidle0' })
async function clickText(text, sel = 'button, a') {
  const ok = await page.evaluate((text, sel) => {
    const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().includes(text) && !e.disabled)
    if (el) { el.click(); return true } return false
  }, text, sel)
  if (!ok) throw new Error(`clickText: ${text}`)
}
async function step(name, fn) {
  try { await fn(); out[name] = 'ok' } catch (e) { out[name] = 'FAIL: ' + e.message.slice(0, 200); await shot(`fail-${name}`) }
}

// login (same user as web.mjs)
await go('/login')
await page.type('input[autocomplete="username"]', 'tzung@example.com')
await clickText('Vào ứng dụng')
await waitText('Xin chào')
const token = await page.evaluate(() => JSON.parse(localStorage.getItem('iq.session')).token)
const api = async (path, init = {}) => {
  const r = await fetch(API + path, { ...init, headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', ...(init.headers ?? {}) } })
  if (!r.ok) throw new Error(`${path} ${r.status} ${await r.text()}`)
  return r.status === 204 ? null : r.json()
}
const ivs = await api('/interviews?limit=10')
const evaluated = ivs.find((i) => i.status === 'evaluated')
await sleep(500)
await shot('00-dashboard-daily')

await step('drill', async () => {
  await go('/daily')
  await waitText('Mức thành thạo')
  await sleep(500)
  await shot('01-hub', true)
  await page.click('[data-test="start-drill"]')
  await page.waitForSelector('[data-test="drill-item"] textarea', { timeout: 20000 })
  await shot('02-drill')
  await page.type('[data-test="drill-item"] textarea', 'Em sẽ đo p99, xác định bottleneck bằng tracing, thêm cache Redis với TTL và invalidation theo sự kiện, đánh đổi là dữ liệu có thể cũ vài giây.')
  await page.click('[data-test="drill-submit"]')
  await waitText('Điểm ', 20000)
  await sleep(300)
  await shot('03-drill-scored')
})

await step('stories', async () => {
  await go('/stories')
  await waitText('Kho câu chuyện STAR')
  await sleep(400)
  out.storiesCount = await page.$$eval('.story', (e) => e.length)
  await page.click('[data-test="story-add"]')
  await page.type('[data-test="story-title"]', 'Giảm lỗi trùng giao dịch')
  await page.evaluate(() => {
    const ta = [...document.querySelectorAll('.editor textarea')]
    const vals = ['Hệ thống thanh toán bị trùng giao dịch khi retry', 'Em được giao giảm lỗi trùng', 'Áp dụng idempotency key + outbox', '']
    ta.forEach((t, i) => { t.value = vals[i]; t.dispatchEvent(new Event('input')) })
  })
  await page.click('[data-test="story-save"]')
  await waitText('Thiếu: Kết quả (R)')
  await page.type('.suggest input', 'Kể về một lần bạn xử lý sự cố production')
  await clickText('Gợi ý')
  await page.waitForSelector('.matches li', { timeout: 15000 })
  await sleep(300)
  await shot('04-stories', true)
})

await step('onsite', async () => {
  await go('/onsite')
  await waitText('Số vòng')
  await sleep(800)
  await page.waitForFunction(() => !document.querySelector('[data-test="onsite-create"]').disabled, { timeout: 10000 })
  await page.click('[data-test="onsite-create"]')
  await page.waitForSelector('[data-test="round-0"]', { timeout: 30000 })
  await page.waitForSelector('[data-test="round-start-0"]', { timeout: 30000 })
  await sleep(300)
  await shot('05-onsite', true)
  await clickText('Nhắn tin', 'button.iq-choice')
  await page.click('[data-test="round-start-0"]')
  await page.waitForSelector('.ti textarea', { timeout: 15000 })
  out.onsiteRoundUrl = page.url().replace(BASE, '')
})

await step('interp', async () => {
  await go('/interpretation')
  await waitText('Luyện dịch')
  await sleep(500)
  await page.click('[data-test="interp-create"]')
  await page.waitForSelector('[data-test="interp-item"]', { timeout: 20000 })
  await clickText('Hiện văn bản')
  await page.type('[data-test="interp-draft"]', 'Do thay đổi đặc tả, chúng tôi xin lùi ngày release một tuần. Phạm vi ảnh hưởng là module thanh toán.')
  await page.click('[data-test="interp-score"]')
  await page.waitForSelector('[data-test="interp-result"]', { timeout: 20000 })
  await sleep(300)
  await shot('06-interp', true)
  await page.click('[data-test="interp-tab-glossary"]')
  await clickText('Tạo glossary')
  await page.waitForSelector('[data-test="flashcard"]', { timeout: 20000 })
  await page.click('[data-test="flashcard"]')
  await sleep(300)
  await shot('07-glossary')
  await page.click('[data-test="interp-tab-stats"]')
  await waitText('Lượt dịch')
  await shot('08-interp-stats')
})

await step('cvDoctor', async () => {
  await go('/cv-doctor')
  await page.waitForFunction(() => !document.querySelector('[data-test="cv-run"]')?.disabled, { timeout: 15000 })
  await page.click('[data-test="cv-run"]')
  await page.waitForSelector('[data-test="cv-suggestion"]', { timeout: 30000 })
  await sleep(300)
  out.cvDropped = await page.evaluate(() => document.body.innerText.match(/Đã loại (\d+)/)?.[1] ?? '0')
  await shot('09-cvdoctor', true)
})

await step('selfIntro', async () => {
  await go('/self-intro')
  await waitText('Mức trang trọng')
  await sleep(500)
  await page.click('[data-test="intro-create"]')
  await page.waitForSelector('[data-test="intro-script"]', { timeout: 20000 })
  const script = await page.$eval('[data-test="intro-script"] .text', (e) => e.textContent)
  await page.type('[data-test="intro-transcript"]', script.slice(0, Math.floor(script.length * 0.6)))
  await page.click('[data-test="intro-submit"]')
  await page.waitForSelector('[data-test="intro-result"]', { timeout: 20000 })
  await sleep(300)
  await shot('10-selfintro', true)
})

await step('orgMentor', async () => {
  await go('/org')
  await waitText('Tạo tổ chức')
  await page.type('[data-test="org-name"]', 'Trung tâm IT Phú Thọ')
  await page.click('[data-test="org-create"]')
  await page.waitForSelector('[data-test="join-code"]', { timeout: 15000 })
  const code = await page.$eval('[data-test="join-code"]', (e) => e.textContent.split(':').pop().trim())
  const [org] = await api('/orgs/mine')
  // learner: ask for a mentor review on the evaluated interview
  await go(`/results/${evaluated.id}`)
  await page.waitForSelector('[data-test="mentor-request"]', { timeout: 20000 })
  await page.type('.mr textarea', 'Em muốn được góp ý phần system design')
  await page.click('[data-test="mentor-request"]')
  await waitText('Chờ mentor')
  // a second person joins with the code; the admin promotes them to mentor
  const mctx = await browser.createBrowserContext()
  const m = await mctx.newPage()
  await m.setViewport({ width: 1440, height: 900 })
  await m.evaluateOnNewDocument(() => localStorage.setItem('iq.locale', 'vi'))
  m.on('dialog', (d) => d.accept())
  await m.goto(`${BASE}/login`, { waitUntil: 'networkidle0' })
  await m.type('input[autocomplete="username"]', 'mentor.lan@example.com')
  await m.evaluate(() => [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Vào ứng dụng')).click())
  await m.waitForFunction(() => document.body.innerText.includes('Xin chào'))
  await m.goto(`${BASE}/org`, { waitUntil: 'networkidle0' })
  await m.type('[data-test="join-input"]', code)
  await m.type('.forms form:first-child input:nth-of-type(2)', 'Cô Lan')
  await m.evaluate(() => document.querySelector('.forms form:first-child button').click())
  await m.waitForFunction(() => document.body.innerText.includes('Học viên'), { timeout: 10000 })
  const dash = await api(`/orgs/${org.id}/dashboard`)
  const mentorId = dash.members.find((x) => x.display_name === 'Cô Lan').user_id
  await api(`/orgs/${org.id}/members/${mentorId}`, { method: 'PATCH', body: JSON.stringify({ role: 'mentor' }) })
  await go('/org')
  await page.waitForSelector('[data-test="org-members"]', { timeout: 15000 })
  await sleep(300)
  await shot('11-org-admin', true)
  // mentor: queue → claim → comment on a flagged moment → complete
  await m.goto(`${BASE}/org`, { waitUntil: 'networkidle0' })
  await m.waitForSelector('[data-test^="review-open-"]', { timeout: 15000 })
  await m.click('[data-test^="review-open-"]')
  await m.waitForSelector('[data-test="review-claim"]', { timeout: 15000 })
  await m.click('[data-test="review-claim"]')
  await m.waitForSelector('[data-test="comment-0"]', { timeout: 10000 })
  await m.type('[data-test="comment-0"]', 'Phần này nên nêu số liệu cụ thể (QPS, p99) trước khi chọn kiến trúc.')
  await m.evaluate(() => document.querySelector('[data-test="comment-0"]').closest('form').querySelector('button').click())
  await m.waitForFunction(() => document.body.innerText.includes('QPS, p99'), { timeout: 10000 })
  await m.type('.iq-stack textarea', 'Nền tảng tốt. Ưu tiên luyện system design có số liệu.')
  await m.click('[data-test="review-complete"]')
  await m.waitForFunction(() => document.body.innerText.includes('Đã xong'), { timeout: 10000 })
  await sleep(300)
  await m.screenshot({ path: `/tmp/e2e/shots/${TAG}-12-mentor-review.png`, fullPage: true })
  // learner sees the completed review (read-only)
  const [rev] = await api(`/interviews/${evaluated.id}/mentor-reviews`)
  out.reviewStatus = rev.status
  out.reviewComments = rev.comments.length
  await mctx.close()
})

await step('panelCoding', async () => {
  const meta = await api('/meta/interviewers?domain=it&language=vi')
  const [cv] = await api('/documents?kind=cv&limit=1'); const [jd] = await api('/documents?kind=jd&limit=1')
  let qs = await api('/question-sets', { method: 'POST', body: JSON.stringify({ cv_id: cv.id, jd_id: jd.id, domain: 'it', language: 'vi', question_count: 4, style: 'live_coding', persona: meta[0].key }) })
  for (let i = 0; i < 30 && qs.status !== 'ready'; i++) { await sleep(500); qs = await api(`/question-sets/${qs.id}`) }
  out.codingQuestions = qs.questions.filter((q) => q.type === 'coding').length
  const iv = await api('/interviews', { method: 'POST', body: JSON.stringify({ question_set_id: qs.id, mode: 'text', panel: [meta[1].key] }) })
  out.panel = iv.panel
  await go(`/interview/${iv.id}`)
  await page.waitForSelector('[data-test="speaker"]', { timeout: 20000 })
  await sleep(600)
  await shot('13-panel')
  for (let i = 0; i < 12; i++) {
    if (await page.$('[data-test="open-code"]')) break
    if (await page.$('.finished')) break
    await page.waitForFunction(() => !document.querySelector('.ti textarea')?.disabled, { timeout: 15000 })
    await page.type('.ti textarea', 'Em sẽ phân tích yêu cầu, chọn cấu trúc dữ liệu phù hợp, cân nhắc độ phức tạp thời gian và bộ nhớ, rồi viết test cho edge case.')
    await page.keyboard.press('Enter')
    await sleep(900)
  }
  await page.click('[data-test="open-code"]')
  await page.waitForSelector('[data-test="code-editor"]')
  await page.evaluate(() => { const ta = document.querySelector('[data-test="code-editor"]'); ta.value = 'function sumEven(nums) {\n  return nums.filter((n) => n % 2 === 0).reduce((a, b) => a + b, 0)\n}\n'; ta.dispatchEvent(new Event('input')) })
  await page.click('[data-test="code-run-btn"]')
  await page.waitForSelector('[data-test="code-run"]')
  out.codeRun = await page.$eval('[data-test="code-run"] strong', (e) => e.textContent)
  await shot('14-code-run')
  // infinite loop must be killed by the worker timeout
  await page.evaluate(() => { const ta = document.querySelector('[data-test="code-editor"]'); ta.value = 'function sumEven(nums) { while (true) {} }'; ta.dispatchEvent(new Event('input')) })
  await page.click('[data-test="code-run-btn"]')
  await page.waitForFunction(() => document.querySelector('[data-test="code-run"] strong')?.textContent.includes('Quá thời gian'), { timeout: 8000 })
  out.codeTimeout = 'killed'
  await page.evaluate(() => { const ta = document.querySelector('[data-test="code-editor"]'); ta.value = 'function sumEven(nums) {\n  return nums.filter((n) => n % 2 === 0).reduce((a, b) => a + b, 0)\n}\n'; ta.dispatchEvent(new Event('input')) })
  await page.click('[data-test="code-run-btn"]')
  await page.click('[data-test="code-submit"]')
  await page.waitForFunction(() => !document.querySelector('[data-test="code-panel"]'), { timeout: 20000 })
  await sleep(600)
  await shot('15-after-code')
})

await step('delivery', async () => {
  await api(`/interviews/${evaluated.id}/delivery`, { method: 'POST', body: JSON.stringify({ samples: 600, speaking_time_s: 212, face_visible_pct: 0.93, eye_contact_pct: 0.38, head_movement: 0.22, pause_ratio: 0.18, long_pauses: 4, pitch_variability: 1.2, consent: true }) })
  await go(`/results/${evaluated.id}`)
  await page.waitForSelector('[data-test="delivery-card"]', { timeout: 20000 })
  await page.$eval('[data-test="delivery-card"]', (e) => e.scrollIntoView({ block: 'start' }))
  await sleep(300)
  await shot('16-delivery')
})

console.log(JSON.stringify({ ...out, errors }, null, 1))
await browser.close()

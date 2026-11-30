// E2E: mobile app (Ionic) in an iPhone-sized viewport.
import puppeteer from 'puppeteer-core'

const BASE = 'http://localhost:5174'
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new',
  args: ['--no-sandbox', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] })
const page = await browser.newPage()
const errors = []
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
page.on('console', (m) => { if (m.type() === 'error' && !/favicon|fonts\.g/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)) })
page.on('dialog', (d) => d.accept())
await page.emulate({
  viewport: { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
  userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
})
await page.evaluateOnNewDocument(() => { if (!localStorage.getItem('iq.locale')) localStorage.setItem('iq.locale', 'vi') })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const shot = (n) => page.screenshot({ path: `/tmp/e2e/shots/m-${n}.png` })
const visible = (sel) => `[...document.querySelectorAll(${JSON.stringify(sel)})].filter((e) => e.offsetParent !== null || e.getClientRects().length)`
async function tap(text, sel = 'button, a, ion-tab-button, ion-item') {
  const ok = await page.evaluate((text, sel) => {
    const els = [...document.querySelectorAll(sel)].filter((e) => !e.closest('.ion-page-hidden') && e.getClientRects().length && !e.disabled)
    const el = els.find((e) => e.textContent.trim().includes(text))
    if (el) { el.click(); return true } return false
  }, text, sel)
  if (!ok) throw new Error(`tap: ${text}`)
  await sleep(450) // page transition
}
const waitText = (t, timeout = 20000) => page.waitForFunction((t) => document.body.innerText.includes(t), { timeout }, t)

await page.goto(`${BASE}/`, { waitUntil: 'networkidle0' })
await waitText('Đăng nhập')
await shot('01-login')
await page.type('input[autocomplete="username"]', 'tzung-mobile@example.com')
await tap('Vào ứng dụng')
await waitText('Xin chào')
await sleep(500)
await shot('02-home-empty')

// Practice tab
await tap('Luyện tập', 'ion-tab-button')
await waitText('CV của bạn')
const inputs = await page.$$('.ion-page:not(.ion-page-hidden) input[type=file]')
await inputs[0].uploadFile('/tmp/e2e/cv.txt')
await inputs[1].uploadFile('/tmp/e2e/jd.txt')
await page.waitForFunction(() => document.body.innerText.split('Đã phân tích').length - 1 >= 2, { timeout: 20000 })
await sleep(300)
await shot('03-docs')
await tap('Tiếp tục')
await tap('Nhắn tin')
await shot('04-setup')
await tap('Tiếp tục')
await waitText('Để hệ thống chọn theo JD')
await sleep(400)
await shot('05-expert')
await tap('Tiếp tục')
await tap('Chuyên nghiệp (chuẩn)')
await shot('06-style')
await tap('Tạo bộ câu hỏi')
await waitText('Mức độ phù hợp với JD', 30000)
await sleep(400)
await shot('07-review')

// Interview (pushed over tabs)
await tap('Bắt đầu phỏng vấn')
await page.waitForSelector('.ti textarea', { timeout: 15000 })
await sleep(900)
await shot('08-chat')
const A = 'Em dùng Spring Boot với PostgreSQL, outbox pattern và Kafka để đảm bảo at-least-once delivery; trade-off là độ trễ và chi phí vận hành nhưng có thể replay sự kiện, em đo p99 latency và tinh chỉnh connection pool.'
for (let i = 0; i < 14; i++) {
  if (await page.evaluate(() => !!document.querySelector('.finished'))) break
  await page.waitForFunction(() => !document.querySelector('.ti textarea')?.disabled, { timeout: 15000 })
  await page.type('.ti textarea', A)
  await page.keyboard.press('Enter')
  await sleep(700)
}
await waitText('Buổi phỏng vấn đã kết thúc')
await shot('09-chat-done')
await tap('Xem kết quả')
await waitText('Điểm tổng', 30000)
await waitText('Học & theo dõi trên roadmap.sh', 30000)
await sleep(600)
await shot('10-results-top')
await page.evaluate(() => document.querySelector('.ion-page:not(.ion-page-hidden) ion-content')?.scrollToPoint(0, 1700))
await sleep(500)
await shot('11-results-plan')

// Back to tabs → Home shows the session
await page.evaluate(() => document.querySelector('.ion-page:not(.ion-page-hidden) ion-back-button')?.click())
await sleep(800)
await tap('Trang chủ', 'ion-tab-button')
await waitText('Buổi gần đây')
await sleep(800)
await shot('12-home')
await tap('Lộ trình', 'ion-tab-button')
await waitText('roadmap.sh')
await sleep(500)
await shot('13-plan')
await tap('Tài khoản', 'ion-tab-button')
await sleep(400)
await shot('14-profile')
await tap('Ngoại hình', 'ion-item')
await waitText('Kiểu tóc')
await sleep(500)
await shot('15-appearance')

// Video pre-join on mobile
const token = await page.evaluate(() => JSON.parse(localStorage.getItem('iq.session')).token)
const qs = await (await fetch('http://localhost:8000/question-sets', { headers: { Authorization: `Bearer ${token}` } })).json()
const iv = await (await fetch('http://localhost:8000/interviews', { method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ question_set_id: qs[0].id, mode: 'video', persona: 'hr_talent', style: 'supportive' }) })).json()
await page.goto(`${BASE}/interview/${iv.id}`, { waitUntil: 'networkidle0' })
await waitText('Vào phòng phỏng vấn')
await sleep(500)
await shot('16-video-prejoin')
console.log(JSON.stringify({ errors }, null, 1))
await browser.close()

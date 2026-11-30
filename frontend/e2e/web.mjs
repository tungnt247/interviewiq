// E2E: full user journey on the web app (desktop viewport).
import puppeteer from 'puppeteer-core'

const BASE = process.env.BASE ?? 'http://localhost:5173'
const W = Number(process.env.W ?? 1440), H = Number(process.env.H ?? 900)
const TAG = process.env.TAG ?? 'web'
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new',
  args: ['--no-sandbox', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--lang=vi-VN'] })
const page = await browser.newPage()
const errors = []
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
page.on('console', (m) => { if (m.type() === 'error' && !m.text().includes('favicon') && !m.text().includes('fonts.g')) errors.push('console: ' + m.text().slice(0, 200)) })
page.on('dialog', (d) => d.accept())
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 })
await page.evaluateOnNewDocument(() => { if (!localStorage.getItem('iq.locale')) localStorage.setItem('iq.locale', 'vi') })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const shot = (n, full = false) => page.screenshot({ path: `/tmp/e2e/shots/${TAG}-${n}.png`, fullPage: full })
async function clickText(text, sel = 'button, a') {
  const ok = await page.evaluate((text, sel) => {
    const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().includes(text) && !e.disabled)
    if (el) { el.click(); return true } return false
  }, text, sel)
  if (!ok) throw new Error(`clickText: ${text}`)
}
const waitText = (text, timeout = 20000) => page.waitForFunction((t) => document.body.innerText.includes(t), { timeout }, text)

// 1. login
await page.goto(`${BASE}/`, { waitUntil: 'networkidle0' })
await waitText('Đăng nhập')
await shot('01-login')
await page.type('input[autocomplete="username"]', 'tzung@example.com')
await clickText('Vào ứng dụng')
await waitText('Xin chào')
await sleep(500)
await shot('02-dashboard-empty')

// 2. prep wizard
await clickText('Luyện tập mới')
await waitText('Tài liệu')
const inputs = await page.$$('input[type=file]')
await inputs[0].uploadFile('/tmp/e2e/cv.txt')
await inputs[1].uploadFile('/tmp/e2e/jd.txt')
await page.waitForFunction(() => document.body.innerText.split('Đã phân tích').length - 1 >= 2, { timeout: 20000 })
await shot('03-docs')
await clickText('Tiếp tục')
await waitText('Ngôn ngữ phỏng vấn')
await clickText('Nhắn tin')
await shot('04-setup')
await clickText('Tiếp tục')
await waitText('Để hệ thống chọn theo JD')
await sleep(400)
await shot('05-expert')
await clickText('Tiếp tục')
await waitText('Mặc định của chuyên gia')
await clickText('Chuyên nghiệp (chuẩn)')
await shot('06-style')
await clickText('Tạo bộ câu hỏi')
await waitText('Mức độ phù hợp với JD', 30000)
await sleep(500)
await shot('07-review', true)

// 3. text interview
await clickText('Bắt đầu phỏng vấn')
await page.waitForSelector('.ti textarea', { timeout: 15000 })
await sleep(800)
const ANSWER = 'Trong dự án thanh toán, em dùng Spring Boot với PostgreSQL, áp dụng outbox pattern và Kafka để đảm bảo at-least-once delivery. Trade-off là tăng độ trễ và chi phí vận hành nhưng đổi lại có thể replay sự kiện. Em đo p99 latency và tinh chỉnh connection pool cho phù hợp.'
let turns = 0
await page.type('.ti textarea', 'Em dùng Spring.')
await page.keyboard.press('Enter')
await sleep(900)
await shot('08-chat-followup')
while (turns++ < 14) {
  const done = await page.evaluate(() => !!document.querySelector('.finished'))
  if (done) break
  await page.waitForFunction(() => !document.querySelector('.ti textarea')?.disabled, { timeout: 15000 })
  await page.type('.ti textarea', ANSWER)
  await page.keyboard.press('Enter')
  await sleep(700)
}
await waitText('Buổi phỏng vấn đã kết thúc')
await shot('09-chat-done')

// 4. results
await clickText('Xem kết quả')
await waitText('Điểm tổng', 30000)
await waitText('Học & theo dõi trên roadmap.sh', 30000)
await sleep(800)
await shot('10-results', true)
// mastery check: a task only counts as done after passing its quiz (server-verified)
const pctBefore = await page.$eval('.lp-progress strong', (e) => e.textContent)
await page.click('[data-test^="quiz-"]')
await page.waitForSelector('[data-test="task-quiz"] input[type=radio]', { timeout: 15000 })
await page.evaluate(() => {
  const qs = [...document.querySelectorAll('[data-test="task-quiz"] li')]
  qs[0].querySelectorAll('input[type=radio]')[0].click()
  qs[1].querySelectorAll('input[type=radio]')[1].click()
})
await page.type('[data-test="task-quiz"] textarea', 'It decouples services so the purpose is resilience, the trade-off is latency')
await page.click('[data-test="quiz-submit"]')
await waitText('nhiệm vụ đã hoàn thành')
await sleep(300)
await shot('10b-quiz-passed')
// tutor
await page.click('[data-test^="tutor-"]')
await page.type('[data-test="tutor-input"]', 'Giải thích outbox pattern ngắn gọn?')
await page.keyboard.press('Enter')
await page.waitForFunction(() => document.querySelectorAll('[data-test="tutor"] .assistant').length > 0 && !document.querySelector('[data-test="tutor"] .iq-spinner'), { timeout: 15000 })
await shot('10c-tutor')
// retake one question → before/after
await page.evaluate(() => document.querySelector('.qd').open = true)
await page.click('[data-test="retake-open"]')
await page.type('[data-test="retake-answer"]', 'Em sẽ trả lời theo STAR: bối cảnh hệ thống thanh toán, nhiệm vụ giảm lỗi trùng giao dịch, hành động là áp dụng idempotency key và outbox pattern với Kafka, kết quả giảm 90% lỗi trùng và p99 latency giảm 30%. Trade-off là thêm bảng và job dọn dẹp.')
await page.click('[data-test="retake-submit"]')
await page.waitForSelector('[data-test="retake-result"]', { timeout: 15000 })
await sleep(300)
const retake = await page.$eval('[data-test="retake-result"]', (e) => e.innerText.replace(/\s+/g, ' '))
await page.$eval('[data-test="retake-result"]', (e) => e.scrollIntoView({ block: 'center' }))
await shot('10d-retake')

// 5. dashboard with history
await page.goto(`${BASE}/`, { waitUntil: 'networkidle0' })
await waitText('Buổi gần đây')
await sleep(600)
await shot('11-dashboard')

// 6. plan page (persisted progress)
await page.goto(`${BASE}/plan`, { waitUntil: 'networkidle0' })
await waitText('Học & theo dõi trên roadmap.sh')
await sleep(500)
const pctAfter = await page.$eval('.lp-progress strong', (e) => e.textContent)
await shot('12-plan', true)

// 7. appearance
await page.goto(`${BASE}/appearance`, { waitUntil: 'networkidle0' })
await waitText('Kiểu tóc')
await shot('13-appearance')

// 8. video pre-join (new interview in video mode from the same question set via API)
const token = await page.evaluate(() => JSON.parse(localStorage.getItem('iq.session')).token)
const qsList = await (await fetch('http://localhost:8000/question-sets', { headers: { Authorization: `Bearer ${token}` } })).json()
const iv = await (await fetch('http://localhost:8000/interviews', { method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ question_set_id: qsList[0].id, mode: 'video', style: 'stress' }) })).json()
await page.goto(`${BASE}/interview/${iv.id}`, { waitUntil: 'networkidle0' })
await waitText('Vào phòng phỏng vấn')
await sleep(400)
await shot('14-video-prejoin')

// 9. language switch → English
await page.goto(`${BASE}/`, { waitUntil: 'networkidle0' })
await clickText('EN')
await waitText('Recent sessions')
await shot('15-dashboard-en')

console.log(JSON.stringify({ planProgress: [pctBefore, pctAfter], retake, errors }, null, 1))
await browser.close()

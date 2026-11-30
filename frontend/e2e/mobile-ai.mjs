// Mobile (Ionic) smoke test for the AI tools: daily tab, drill, tool pages via Profile.
import puppeteer from 'puppeteer-core'
const BASE = 'http://localhost:5174'
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] })
const page = await browser.newPage()
const errors = [], out = {}
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
page.on('console', (m) => { if (m.type() === 'error' && !/favicon|fonts\.g/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)) })
page.on('dialog', (d) => d.accept())
await page.emulate({ viewport: { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
  userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' })
await page.evaluateOnNewDocument(() => { if (!localStorage.getItem('iq.locale')) localStorage.setItem('iq.locale', 'vi') })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const shot = (n) => page.screenshot({ path: `/tmp/e2e/shots/m-ai-${n}.png` })
async function tap(text, sel = 'button, a, ion-tab-button, ion-item') {
  const ok = await page.evaluate((text, sel) => {
    const els = [...document.querySelectorAll(sel)].filter((e) => !e.closest('.ion-page-hidden') && e.getClientRects().length && !e.disabled)
    const el = els.find((e) => e.textContent.trim().includes(text)); if (el) { el.click(); return true } return false
  }, text, sel)
  if (!ok) throw new Error(`tap: ${text}`)
  await sleep(500)
}
const waitText = (t, timeout = 20000) => page.waitForFunction((t) => [...document.querySelectorAll('.ion-page:not(.ion-page-hidden)')].some((p) => p.innerText.includes(t)), { timeout }, t)

await page.goto(`${BASE}/`, { waitUntil: 'networkidle0' })
await page.type('input[autocomplete="username"]', 'tzung@example.com') // same user as the web run → has data
await tap('Vào ứng dụng')
await waitText('Xin chào')
await sleep(600)
await shot('01-home')
await tap('Luyện mỗi ngày', 'ion-tab-button')
await waitText('Mức thành thạo')
await sleep(500)
await shot('02-daily')
await tap('Bắt đầu')
await waitText('câu')
await sleep(800)
await shot('03-drill')
await page.evaluate(() => history.back()); await sleep(700)
for (const [label, expect, n] of [['Phòng lab Comtor', 'Luyện dịch', '04-interp'], ['Onsite nhiều vòng', 'Số vòng', '05-onsite'], ['Tổ chức & Mentor', 'Tham gia', '06-org']]) {
  await tap('Tài khoản', 'ion-tab-button')
  await tap(label, 'ion-item')
  await waitText(expect)
  await sleep(700)
  await shot(n)
  out[label] = 'ok'
  await page.evaluate(() => document.querySelector('.ion-page:not(.ion-page-hidden) ion-back-button')?.click()); await sleep(700)
}
console.log(JSON.stringify({ ...out, errors }, null, 1))
await browser.close()

// FEAT-001 — SDLC simulation E2E (web 1440×900 + mobile 390×844). Needs API + dev servers.
import puppeteer from 'puppeteer-core'

const WEB = 'http://localhost:5173', MOB = 'http://localhost:5174'
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] })
const errors = [], out = {}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function open(base, mobile) {
  const page = await browser.newPage()
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
  page.on('console', (m) => { if (m.type() === 'error' && !/favicon|fonts\.g/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)) })
  if (mobile) await page.emulate({ viewport: { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' })
  else await page.setViewport({ width: 1440, height: 900 })
  await page.evaluateOnNewDocument(() => localStorage.setItem('iq.locale', 'vi'))
  await page.goto(`${base}/login`, { waitUntil: 'networkidle0' })
  await page.type('input[autocomplete="username"]', mobile ? 'sdlc-mobile@example.com' : 'sdlc-web@example.com')
  await page.evaluate(() => [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Vào ứng dụng')).click())
  await page.waitForFunction(() => document.body.innerText.includes('Xin chào'), { timeout: 20000 })
  return page
}
const typeInto = (page, sel, text) => page.evaluate((sel, text) => {
  const el = [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length); el.value = text; el.dispatchEvent(new Event('input'))
}, sel, text)
const click = (page, sel) => page.evaluate((sel) => [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length).click(), sel)
const wait = (page, sel, timeout = 20000) => page.waitForFunction((sel) => [...document.querySelectorAll(sel)].some((e) => e.getClientRects().length), { timeout }, sel)

const REQ = 'Yêu cầu: đặt lịch khung 30 phút trong giờ làm việc; mỗi bác sĩ tối đa 16 lượt mỗi ngày. AC-1 Given khung trống When đặt Then thành công. AC-2 Given đủ 16 lượt Then từ chối. NFR: cao điểm 2.000 lượt mỗi phút.'

// ---- web: full QA journey (requirements → test_cases → deploy → report)
const page = await open(WEB, false)
await page.goto(`${WEB}/sdlc`, { waitUntil: 'networkidle0' })
await page.select('[data-test="sdlc-role"]', 'qa')
await click(page, '[data-test="sdlc-create"]')
await wait(page, '[data-test="sdlc-chat"]')                       // @ac FEAT-001:AC-15 — session screen with stakeholder chat
await page.screenshot({ path: '/tmp/e2e/shots/sdlc-01-start.png' })
for (const q of ['Mỗi bác sĩ được tối đa bao nhiêu lượt?', 'Giờ cao điểm có bao nhiêu lượt đặt?']) {
  await typeInto(page, '[data-test="sdlc-question"]', q)
  await page.keyboard.press('Enter').catch(() => {})
  await page.evaluate(() => document.querySelector('[data-test="sdlc-chat"] form').requestSubmit())
  await page.waitForFunction((n) => document.querySelectorAll('[data-test="sdlc-chat"] .msgs .stakeholder').length >= n, { timeout: 15000 }, 0)
  await sleep(600)
}
out.questionsLeft = await page.$eval('[data-test="sdlc-left"]', (e) => e.textContent.trim())
await typeInto(page, '[data-test="sdlc-draft"]', REQ)
await page.screenshot({ path: '/tmp/e2e/shots/sdlc-02-chat.png' })
await click(page, '[data-test="sdlc-submit"]')
await wait(page, '[data-test="sdlc-revealed"]')                   // missed facts revealed after the stage
await page.screenshot({ path: '/tmp/e2e/shots/sdlc-03-req-result.png', fullPage: true })
await click(page, '[data-test="sdlc-next"]')
await typeInto(page, '[data-test="sdlc-draft"]', 'TC1 đặt lịch thành công vào khung còn trống. TC2 bác sĩ đã đủ 16 lượt thì từ chối. TC3 hai yêu cầu đồng thời cùng khung giờ.')
await click(page, '[data-test="sdlc-submit"]')
await wait(page, '[data-test="stage-test_cases"] [data-test="sdlc-result"]')
await click(page, '[data-test="sdlc-next"]')
await typeInto(page, '[data-test="sdlc-draft"]', 'Migration expand-only, bật feature flag theo từng phòng khám, theo dõi tỉ lệ lỗi đặt lịch, rollback bằng tắt flag và deploy bản trước.')
await click(page, '[data-test="sdlc-submit"]')
await wait(page, '[data-test="sdlc-report"]')                     // @ac FEAT-001:AC-15 — final report
await page.$eval('[data-test="sdlc-report"]', (e) => e.scrollIntoView())
await sleep(300)
await page.screenshot({ path: '/tmp/e2e/shots/sdlc-04-report.png' })
out.report = await page.$eval('[data-test="sdlc-report"] h2', (e) => e.textContent)

// ---- web: implement stage with the in-browser test runner (backend role)
await page.goto(`${WEB}/sdlc`, { waitUntil: 'networkidle0' })
await click(page, '[data-test="sdlc-create"]')
await wait(page, '[data-test="sdlc-chat"]')
for (const key of ['requirements', 'design', 'code_design']) {
  await typeInto(page, '[data-test="sdlc-draft"]', REQ + ' — ' + key)
  await click(page, '[data-test="sdlc-submit"]')
  await wait(page, `[data-test="stage-${key}"] [data-test="sdlc-result"]`)
  await click(page, '[data-test="sdlc-next"]')
}
await wait(page, '[data-test="sdlc-code"]')
await typeInto(page, '[data-test="sdlc-code"]', 'function countAvailableSlots(booked, maxPerDay) {\n  return Math.max(0, maxPerDay - new Set(booked).size)\n}\n')
await click(page, '[data-test="sdlc-run"]')
await wait(page, '[data-test="sdlc-run-result"]')
out.run = await page.$eval('[data-test="sdlc-run-result"]', (e) => e.textContent.trim())
await typeInto(page, '[data-test="sdlc-draft"]', 'Dùng Set loại giờ trùng, trừ khỏi giới hạn, không âm. O(n).')
await page.screenshot({ path: '/tmp/e2e/shots/sdlc-05-implement.png' })
await click(page, '[data-test="sdlc-submit"]')
await wait(page, '[data-test="stage-implement"] [data-test="sdlc-result"]')
out.implement = await page.$eval('[data-test="stage-implement"] [data-test="sdlc-result"] .iq-pill', (e) => e.textContent.trim())

// ---- mobile: create + stepper renders inside the Ionic shell
const m = await open(MOB, true)
await m.goto(`${MOB}/sdlc`, { waitUntil: 'networkidle0' })
await wait(m, '[data-test="sdlc-create"]')
await click(m, '[data-test="sdlc-create"]')
await wait(m, '[data-test="sdlc-steps"]')                          // @ac FEAT-001:AC-15 — mobile
await sleep(800)
await m.screenshot({ path: '/tmp/e2e/shots/sdlc-06-mobile.png' })
out.mobile = 'ok'

console.log(JSON.stringify({ ...out, errors }, null, 1))
await browser.close()

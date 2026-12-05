/* Record a short screen tour of the built site.
 *
 *   $env:NODE_PATH="$env:LOCALAPPDATA\npm-cache\_npx\e41f203b7505f1fb\node_modules"
 *   $env:CHROME_PATH="$env:LOCALAPPDATA\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
 *   node web/scripts/trailer.cjs http://localhost:8088/ media/indiaciv-trailer.webm
 */
const { chromium } = require('playwright')
const fs = require('fs')
const path = require('path')

const url = process.argv[2] || 'http://localhost:8088/'
const out = process.argv[3] || 'media/indiaciv-trailer.webm'

const wait = (ms) => new Promise((r) => setTimeout(r, ms))

;(async () => {
  fs.mkdirSync(path.dirname(out), { recursive: true })
  fs.mkdirSync('media/_raw', { recursive: true })
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    headless: true,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  })
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    locale: 'en-IN',
    recordVideo: { dir: 'media/_raw', size: { width: 1280, height: 720 } },
  })
  const page = await context.newPage()
  const video = page.video()

  await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 })
  await page.waitForSelector('.side-stats', { timeout: 45000 })
  await wait(3000)
  for (const t of ['Cities', 'Heritage & parks', 'Power plants', 'Ports & airports', 'Defence']) {
    const el = page.locator('label.toggle', { hasText: t }).first()
    if (await el.count()) await el.locator('input').uncheck().catch(() => {})
  }
  await page.evaluate(() => {
    const s = document.querySelector('.sidebar-scroll')
    if (s) s.scrollTop = 0
  })
  await wait(1200)

  // India, population
  await page.mouse.move(600, 350)
  await page.mouse.wheel(0, -240)
  await wait(1800)
  await page.mouse.click(600, 350)
  await wait(3200)

  // literacy and economy
  await page.locator('.lens-btn', { hasText: 'Literacy' }).click()
  await wait(2500)
  await page.locator('.lens-btn', { hasText: 'Economy' }).click()
  await wait(2500)

  // Mumbai city view
  await page.locator('input.search').fill('Mumbai')
  await wait(800)
  const result = page.locator('.search-results button').first()
  if (await result.count()) await result.click()
  await wait(5000)

  // Explorer
  await page.getByRole('button', { name: 'Explorer', exact: true }).click()
  await wait(4500)
  await page.mouse.wheel(0, 420)
  await wait(2500)
  await page.keyboard.press('Escape')
  await wait(700)

  // Advisors
  await page.getByRole('button', { name: 'Advisors', exact: true }).click()
  await wait(4500)
  await page.keyboard.press('Escape')
  await wait(700)

  // Gaps register
  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await wait(1500)
  await page.getByRole('button', { name: 'Gaps', exact: true }).click()
  await wait(4500)
  await page.keyboard.press('Escape')
  await wait(700)

  // Back to population, India view
  await page.locator('.lens-btn', { hasText: 'Population' }).click()
  await wait(1200)
  await page.mouse.click(800, 400)
  await wait(3500)

  await page.close()
  await context.close()
  await browser.close()

  const raw = await video.path()
  fs.copyFileSync(raw, out)
  console.log('saved', out, fs.statSync(out).size, 'bytes')
})().catch((e) => { console.error(e); process.exit(1) })


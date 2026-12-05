/* Capture a preview screenshot with Playwright.
 *
 *   $env:NODE_PATH="$env:LOCALAPPDATA\npm-cache\_npx\e41f203b7505f1fb\node_modules"
 *   node web/scripts/capture.cjs http://localhost:5177/?lens=population&hex=H+0132+0085 public/preview.png
 */
const { chromium } = require('playwright')

const url = process.argv[2] || 'http://localhost:5177/?lens=population&hex=H+0132+0085'
const out = process.argv[3] || 'public/preview.png'

;(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    headless: true,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  })
  const page = await browser.newPage({
    viewport: { width: 1600, height: 1000 },
    deviceScaleFactor: 1.5,
    locale: 'en-IN',
  })
  const errors = []
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push(String(e)))
  await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 })
  await page.waitForSelector('.maplibregl-canvas', { timeout: 30000 })
  await page.waitForSelector('.side-stats', { timeout: 30000 })
  await page.waitForFunction(() => document.body.innerText.includes('2,197'), { timeout: 30000 })
  await page.waitForTimeout(3500)
  if (process.env.PREVIEW_CLEAN !== '0') {
    for (const t of ['Cities', 'Heritage & parks', 'Power plants', 'Ports & airports', 'Defence']) {
      const el = page.locator('label.toggle', { hasText: t }).first()
      if (await el.count()) await el.locator('input').uncheck().catch(() => {})
    }
  }
  const zoom = Number(process.env.PREVIEW_ZOOM || 0)
  if (zoom) {
    await page.mouse.move(970, 500)
    await page.mouse.wheel(0, -zoom)
    await page.waitForTimeout(1800)
  }
  await page.evaluate(() => {
    const s = document.querySelector('.sidebar-scroll')
    if (s) s.scrollTop = 0
  })
  await page.waitForTimeout(300)
  await page.screenshot({ path: out, fullPage: false })
  console.log('saved', out)
  if (errors.length) console.log('console errors:\n' + errors.slice(0, 10).join('\n'))
  await browser.close()
})().catch((e) => { console.error(e); process.exit(1) })

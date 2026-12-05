/* Smoke-test the built site in a headless browser.
 *
 *   $env:NODE_PATH="$env:LOCALAPPDATA\npm-cache\_npx\e41f203b7505f1fb\node_modules"
 *   $env:CHROME_PATH="$env:LOCALAPPDATA\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
 *   node web/scripts/qa.cjs http://localhost:8088/
 */
const { chromium } = require('playwright')

const url = process.argv[2] || 'http://localhost:8088/'
const errors = []
let failed = 0

function check(name, ok, extra = '') {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? ' - ' + extra : ''}`)
  if (!ok) failed++
}

;(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    headless: true,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: 'en-IN' })
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push(String(e)))

  await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 })
  await page.waitForSelector('.side-stats', { timeout: 45000 })
  await page.waitForTimeout(2500)

  const body = await page.locator('body').innerText()
  check('hex count visible', body.includes('2,197'))
  check('district count visible', body.includes('640'))
  check('city count visible', body.includes('2,978'))
  check('source count visible', body.includes('40'))
  check('19 lenses listed', (await page.locator('.lens-btn').count()) === 19,
    String(await page.locator('.lens-btn').count()))

  await page.getByRole('button', { name: 'Explorer', exact: true }).click()
  await page.waitForTimeout(600)
  const ex = await page.locator('.modal-back').innerText()
  check('explorer opens', ex.includes('640') && /district/i.test(ex))
  check('explorer has rows', (await page.locator('table tbody tr').count()) > 100,
    String(await page.locator('table tbody tr').count()))
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)

  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await page.waitForTimeout(400)
  const help = await page.locator('.modal-back').innerText()
  check('help opens', help.includes('Help & methodology') || help.includes('What this atlas is'))
  await page.getByRole('button', { name: 'Gaps', exact: true }).click()
  await page.waitForTimeout(300)
  const gaps = await page.locator('.modal-back').innerText()
  check('gap register has 19', gaps.includes('19 registered gaps'))
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)

  await page.getByRole('button', { name: 'Advisors', exact: true }).click()
  await page.waitForTimeout(400)
  check('advisor cards', (await page.locator('.advisor-card').count()) === 9,
    String(await page.locator('.advisor-card').count()))
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)

  await page.locator('.lens-btn', { hasText: 'Literacy' }).click()
  await page.waitForTimeout(600)
  check('lens switches to literacy', (await page.locator('.map-lens').innerText()).includes('Literacy'))

  await page.mouse.click(680, 450)
  await page.waitForTimeout(900)
  const ins = await page.locator('.right-panel').innerText()
  check('hex inspector opens', !ins.includes('Click any hex'))
  check('url carries hex state', /[?&]hex=H%2B/.test(page.url()), page.url())

  await page.reload({ waitUntil: 'networkidle' })
  await page.waitForSelector('.side-stats', { timeout: 45000 })
  await page.waitForTimeout(1800)
  const restored = await page.locator('.right-panel').innerText()
  check('hex state restores after reload', !restored.includes('Click any hex'))

  check('no console errors', errors.length === 0, errors.slice(0, 3).join(' | '))

  await browser.close()
  console.log(failed ? `\n${failed} check(s) failed` : '\nall checks passed')
  process.exit(failed ? 1 : 0)
})().catch((e) => { console.error(e); process.exit(1) })


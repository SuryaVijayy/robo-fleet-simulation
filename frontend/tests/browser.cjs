const { chromium } = require('playwright')
const assert = require('node:assert/strict')
;(async () => {
  const browser = await chromium.launch({ channel: process.env.CHANNEL })
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 1030 },
    })
    const errors = []
    page.on('pageerror', (e) => errors.push(String(e)))
    page.setDefaultTimeout(45000)
    const open = (mode) => page.goto('http://127.0.0.1:5173/?mode=' + mode)
    const button = (name) => page.getByRole('button', { name, exact: true })
    const shot = (name) =>
      process.env.SCREENS &&
      page.screenshot({ path: '../docs/screens/' + name + '.png' })
    await open('overview')
    await page.getByText('Delivery', { exact: false }).first().waitFor()
    await page.locator('tbody tr').first().waitFor()
    assert.match(await page.locator('table').innerText(), /16.45/)
    await shot('overview')
    await page
      .getByRole('combobox', { name: 'Study' })
      .selectOption('dock_probe')
    await page.getByText('20.25', { exact: true }).first().waitFor()
    await Promise.all([
      page.waitForEvent('download'),
      page.getByText('Download study JSON ↓').click(),
    ])
    await button('Open physical simulator →').click()
    await page.getByText('Layout and station access validated.').waitFor()
    await button('Simulate').click()
    await page.waitForSelector('.transport')
    await button('Play').click()
    await button('Pause').click()
    await page.getByLabel('Simulation time').fill('114')
    await page.evaluate(() => window.scrollTo(0, 0))
    await shot('physical')
    console.log('Study download, generation and simulation passed')
    for (const mode of ['single', 'fleet', 'operations']) {
      await open(mode)
      await page.locator('main h1').first().waitFor()
      assert.equal(await page.locator('nav [aria-current]').count(), 1)
    }
    await open('experiments')
    await page
      .getByLabel('Scenario batch · JSON')
      .fill(JSON.stringify({ Valid: { active: 2, observe: 45 } }))
    await page.getByLabel('Values').fill('6,16')
    await button('Run batch').click()
    await button('Cancel').click()
    await page.getByText('cancelled', { exact: true }).waitFor()
    await button('Resume').click()
    await page.getByText('complete', { exact: true }).waitFor()
    console.log('Experiment cancel and resume passed')
    await open('optimize')
    await page.getByText('Open physical simulator ↗').click()
    await page.getByText('Layout and station access validated.').waitFor()
    await open('optimize')
    await page.getByText('Prices & inputs', { exact: false }).click()
    const uploaded = page.waitForResponse((r) =>
      r.url().endsWith('/decision/import'),
    )
    await page.getByLabel('Import observed inputs').setInputFiles({
      name: 'inputs.json',
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify({
          source: { kind: 'hypothetical', reference: 'UI test' },
          prices: { labor_h: 9 },
        }),
      ),
    })
    assert.equal((await uploaded).status(), 200)
    await page
      .getByLabel('Labor / hour', { exact: true })
      .evaluate((el) => el.blur())
    await page.waitForFunction(() =>
      Array.from(document.querySelectorAll('input')).some(
        (el) => el.value === '9',
      ),
    )
    await button('Run search').click()
    await button('Cancel').click()
    await button('Resume').click()
    await page
      .getByText('Open physical simulator ↗')
      .waitFor({ timeout: 120000 })
    await shot('decision')
    const [file] = await Promise.all([
      page.waitForEvent('download'),
      page.getByText('Report ↓').click(),
    ])
    const report = JSON.parse(
      require('node:fs').readFileSync(await file.path(), 'utf8'),
    )
    assert.equal(report.problem.prices.labor_h, 9)
    assert.deepEqual(errors, [])
    console.log('Import, search recovery, replay handoff and export passed')
  } finally {
    await browser.close()
  }
})()

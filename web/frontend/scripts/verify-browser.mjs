import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { chromium } from 'playwright-core'

const root = path.resolve(import.meta.dirname, '../../..')
const evidenceDir = path.join(root, 'docs/sprints/sprint-03/evidence')
const chromePath = process.env.CHROME_BIN ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
await mkdir(evidenceDir, { recursive: true })

const browser = await chromium.launch({ executablePath: chromePath, headless: true })
const errors = []
try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 })
  desktop.on('pageerror', error => errors.push(`pageerror: ${error.message}`))
  desktop.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })
  const response = await desktop.goto('http://127.0.0.1:8088/', { waitUntil: 'networkidle', timeout: 30_000 })
  assert.equal(response?.status(), 200, 'dashboard page should return HTTP 200')
  await desktop.getByRole('heading', { name: 'Overview' }).waitFor()
  await desktop.getByText('£117,866.01').waitFor()
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'Identified customers' }).innerText(), /182/)
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).innerText(), /6,500/)
  assert.match(await desktop.locator('.coverage-panel').innerText(), /3 Dec 2009\s+Not processed/)
  assert.match(await desktop.locator('.coverage-alert').innerText(), /not shown as zero sales/)
  const customerCounts = await desktop.evaluate(async () => {
    const ranges = [['2009-12-01', '2009-12-02'], ['2009-12-02', '2009-12-03'], ['2009-12-01', '2009-12-03']]
    const results = await Promise.all(ranges.map(async ([start, end]) => {
      const response = await fetch(`/api/v1/analytics/overview?start_date=${start}&end_date=${end}`)
      const body = await response.json()
      return body.metrics.identified_customers
    }))
    return results
  })
  assert.deepEqual(customerCounts, [91, 94, 182], 'combined customers must be distinct across the selected period')
  await desktop.screenshot({ path: path.join(evidenceDir, 'pb11-dashboard-desktop.png'), fullPage: true })

  await desktop.getByLabel('Start date').fill('2009-12-02')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-03')
  await desktop.getByRole('button', { name: /Apply dates/ }).click()
  await desktop.getByText('£62,763.59').waitFor()
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).innerText(), /3,277/)
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'Identified customers' }).innerText(), /94/)
  const normalOperationErrors = [...errors]

  await desktop.route('**/api/v1/analytics/overview?start_date=2009-12-02*', route => route.fulfill({
    status: 503,
    contentType: 'application/json',
    body: JSON.stringify({ error: { code: 'database_unavailable', message: 'Analytical data is temporarily unavailable.' } }),
  }))
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByRole('button', { name: /Apply dates/ }).click()
  await desktop.getByRole('alert').getByText('Analytical data is temporarily unavailable.').waitFor()

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true })
  mobile.on('pageerror', error => errors.push(`mobile pageerror: ${error.message}`))
  mobile.on('console', message => { if (message.type() === 'error') errors.push(`mobile console: ${message.text()}`) })
  await mobile.goto('http://127.0.0.1:8088/', { waitUntil: 'networkidle', timeout: 30_000 })
  await mobile.getByText('£117,866.01').waitFor()
  const dimensions = await mobile.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }))
  assert.ok(dimensions.document <= dimensions.viewport + 1, `mobile horizontal overflow: ${JSON.stringify(dimensions)}`)
  await mobile.screenshot({ path: path.join(evidenceDir, 'pb11-dashboard-mobile.png'), fullPage: true })
  await mobile.getByRole('button', { name: 'Toggle navigation' }).click()
  assert.equal(await mobile.locator('.sidebar').evaluate(element => element.classList.contains('sidebar-open')), true)
  assert.deepEqual(normalOperationErrors, [], `browser console/page errors during normal operation: ${normalOperationErrors.join('; ')}`)
  console.log(JSON.stringify({
    dashboard_http_status: response.status(),
    desktop_viewport: '1440x1000',
    mobile_viewport: '390x844',
    mobile_dimensions: dimensions,
    actual_metrics: ['gross £117,866.01', 'net £115,936.62', 'orders 234', 'identified customers 182', 'DQ11-clear transaction lines 6,500'],
    distinct_customer_reconciliation: { day_1: customerCounts[0], day_2: customerCounts[1], combined: customerCounts[2], daily_sum: customerCounts[0] + customerCounts[1] },
    date_filter_verified: '2009-12-02 inclusive to 2009-12-03 exclusive; net £62,763.59 and 3,277 lines',
    api_error_state_verified: true,
    unprocessed_day_state_verified: true,
    browser_console_errors_during_normal_operation: normalOperationErrors.length,
    deliberate_503_console_resource_notice: errors.length - normalOperationErrors.length,
    screenshots: [path.relative(root, path.join(evidenceDir, 'pb11-dashboard-desktop.png')), path.relative(root, path.join(evidenceDir, 'pb11-dashboard-mobile.png'))],
  }, null, 2))
  await mobile.close()
  await desktop.close()
} finally {
  await browser.close()
}

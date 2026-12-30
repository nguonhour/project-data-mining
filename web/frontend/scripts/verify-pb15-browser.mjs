import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { chromium } from 'playwright-core'

const root = path.resolve(import.meta.dirname, '../../..')
const evidenceDir = process.env.PB15_EVIDENCE_DIR ?? path.join(root, 'docs/sprints/sprint-04/evidence')
const baseUrl = process.env.PB15_BASE_URL ?? 'http://127.0.0.1:8088/'
const chromePath = process.env.CHROME_BIN ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
await mkdir(evidenceDir, { recursive: true })

async function readCancellations(page, start, end, stockCode) {
  const url = new URL(`/api/v1/analytics/cancellations?start_date=${start}&end_date=${end}`, page.url())
  if (stockCode) url.searchParams.set('stock_code', stockCode)
  const response = await page.request.get(url.toString())
  assert.equal(response.status(), 200, await response.text())
  return response.json()
}

function displayGbp(amount) {
  return '£' + amount.replace(/\B(?=(\d{3})+\.)/g, ',')
}

async function checkCancellationMetrics(page, metrics) {
  const cards = page.getByRole('region', { name: 'Cancellation metrics' })
  await cards.getByText(displayGbp(metrics.cancellation_amount_gbp), { exact: true }).waitFor()
  await cards.getByText(displayGbp(metrics.cancellation_signed_gbp), { exact: true }).waitFor()
  await cards.getByText(String(metrics.cancellation_invoices), { exact: true }).waitFor()
  await page.getByText(`${metrics.cancellation_invoices} of ${metrics.eligible_invoices} eligible invoice IDs`, { exact: true }).waitFor()
  await page.getByText(`${metrics.cancellation_invoice_share_percent}%`, { exact: true }).waitFor()
  await page.locator('.share-chart').waitFor()
}

const browser = await chromium.launch({ executablePath: chromePath, headless: true })
const errors = []
try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 })
  desktop.on('pageerror', error => errors.push(`pageerror: ${error.message}`))
  desktop.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })
  const response = await desktop.goto(baseUrl, { waitUntil: 'networkidle', timeout: 30_000 })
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

  await desktop.getByLabel('Start date').fill('2009-12-02')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-03')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.locator('.metric-card').filter({ hasText: 'Net sales' }).getByText('£62,763.59').waitFor()
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).innerText(), /3,277/)
  assert.match(await desktop.locator('.metric-card').filter({ hasText: 'Identified customers' }).innerText(), /94/)
  await desktop.getByLabel('Start date').fill('2009-12-01')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.locator('.metric-card').filter({ hasText: 'Net sales' }).getByText('£115,936.62').waitFor()

  await desktop.getByLabel('Exclusive end date').fill('2009-12-03')
  await desktop.getByLabel('Product code').fill('85123A')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).getByText('38').waitFor()
  await desktop.locator('.metric-card').filter({ hasText: 'Gross sales' }).getByText('£2,656.41').waitFor()
  await desktop.locator('.metric-card').filter({ hasText: 'Net sales' }).getByText('£2,653.46').waitFor()
  const filteredChartGross = await desktop.locator('.sales-chart .gross-bar title').allTextContents()
  const filteredChartNet = await desktop.locator('.sales-chart .net-bar title').allTextContents()
  assert.deepEqual(filteredChartGross, ['Gross sales: £702.4200', 'Gross sales: £1953.9900'])
  assert.deepEqual(filteredChartNet, ['Net sales: £699.4700', 'Net sales: £1953.9900'])
  assert.match(await desktop.locator('.coverage-scope-note').innerText(), /warehouse-wide ingestion/)
  await desktop.screenshot({ path: path.join(evidenceDir, 'pb15-product-filter-desktop.png'), fullPage: true, animations: 'disabled' })
  await desktop.getByRole('link', { name: 'Sales analytics' }).click()
  await desktop.locator('.trend-coverage').getByText(/£699.47/).waitFor()
  await desktop.locator('.trend-coverage').getByText(/£1,953.99/).waitFor()
  await desktop.getByRole('link', { name: 'Product analytics' }).click()
  await desktop.getByRole('row').filter({ hasText: '85123A' }).waitFor()
  assert.match(await desktop.locator('.analytics-table').innerText(), /1,011/)
  await desktop.getByRole('link', { name: 'Country analytics' }).click()
  await desktop.getByRole('row').filter({ hasText: 'Netherlands' }).getByText('£1,224.00').waitFor()
  await desktop.getByRole('link', { name: 'Cancellation analytics' }).click()
  const filteredCancellation = await readCancellations(desktop, '2009-12-01', '2009-12-03', '85123A')
  await checkCancellationMetrics(desktop, filteredCancellation.metrics)
  assert.equal(filteredCancellation.metrics.cancellation_amount_gbp, '2.9500')
  await desktop.getByRole('link', { name: 'Overview' }).click()

  await desktop.getByRole('button', { name: 'Reset filters' }).click()
  await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).getByText('6,500').waitFor()
  assert.deepEqual(await desktop.locator('.sales-chart .gross-bar title').allTextContents(), ['Gross sales: £54513.5000', 'Gross sales: £63352.5100'])
  assert.deepEqual(await desktop.locator('.sales-chart .net-bar title').allTextContents(), ['Net sales: £53173.0300', 'Net sales: £62763.5900'])
  assert.equal(await desktop.getByLabel('Product code').inputValue(), '')
  assert.equal(await desktop.getByLabel('Start date').inputValue(), '2009-12-01')
  assert.equal(await desktop.getByLabel('Exclusive end date').inputValue(), '2009-12-04')
  await desktop.getByLabel('Product code').fill('x'.repeat(65))
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.getByRole('alert').getByText(/Product code must be 1 to 64 printable characters/).waitFor()
  await desktop.getByLabel('Product code').fill('')
  await desktop.getByLabel('Start date').fill('2009-12-03')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-03')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.getByRole('alert').getByText(/Choose a start date before the exclusive end date/).waitFor()
  await desktop.getByLabel('Start date').fill('2009-12-01')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByLabel('Product code').fill('NO-MATCH-PB14')
  const noMatchOverviewResponse = desktop.waitForResponse(response => response.url().includes('/api/v1/analytics/overview') && response.url().includes('stock_code=NO-MATCH-PB14'))
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  assert.equal((await (await noMatchOverviewResponse).json()).metrics.eligible_transaction_lines, 0)
  await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).getByText('0', { exact: true }).waitFor()
  const noMatchResponse = desktop.waitForResponse(response => response.url().includes('/api/v1/analytics/top-products') && response.url().includes('stock_code=NO-MATCH-PB14'))
  await desktop.getByRole('link', { name: 'Product analytics' }).click()
  const emptyProductsResponse = await noMatchResponse
  assert.deepEqual(emptyProductsResponse.status(), 200)
  assert.deepEqual((await emptyProductsResponse.json()).products, [])
  await desktop.getByText('No eligible product sales in this range').waitFor()
  await desktop.getByRole('button', { name: 'Reset filters' }).click()
  await desktop.getByRole('link', { name: 'Overview' }).click()
  await desktop.locator('.metric-card').filter({ hasText: 'DQ11-clear transaction lines' }).getByText('6,500').waitFor()

  await desktop.getByRole('link', { name: 'Sales analytics' }).click()
  await desktop.getByRole('heading', { name: 'Sales trends' }).waitFor()
  await desktop.locator('.trend-coverage').getByText(/£62,763.59/).waitFor()
  assert.match(await desktop.locator('.trend-coverage').innerText(), /Not processed/)
  assert.ok(await desktop.locator('.analytics-chart rect.amount').count() >= 2, 'daily trend D3 bars should render')

  await desktop.getByRole('link', { name: 'Product analytics' }).click()
  await desktop.getByRole('heading', { name: 'Top products' }).waitFor()
  await desktop.locator('.analytics-table tbody tr').first().waitFor()
  assert.ok(await desktop.locator('.ranking-chart rect').count() >= 10, 'product ranking D3 bars should render')

  await desktop.getByRole('link', { name: 'Country analytics' }).click()
  await desktop.getByRole('heading', { name: 'Sales by country' }).waitFor()
  await desktop.locator('.analytics-table tbody tr').first().waitFor()
  assert.ok(await desktop.locator('.ranking-chart rect').count() >= 10, 'country D3 bars should render')
  assert.match(await desktop.locator('.contract-note').innerText(), /customer-country/)
  const trendApi = await desktop.evaluate(async () => (await (await fetch('/api/v1/analytics/sales-trend?start_date=2009-12-01&end_date=2009-12-04&granularity=day&metric=net_sales_gbp')).json()).points)
  const productApi = await desktop.evaluate(async () => (await (await fetch('/api/v1/analytics/top-products?start_date=2009-12-01&end_date=2009-12-03&measure=units&limit=3')).json()).products)
  const countryApi = await desktop.evaluate(async () => (await (await fetch('/api/v1/analytics/countries?start_date=2009-12-01&end_date=2009-12-03&limit=100')).json()).countries)
  assert.deepEqual(trendApi.slice(0, 3).map(point => point.amount_gbp), ['53173.0300', '62763.5900', null])
  assert.equal(productApi.length, 3)
  assert.ok(countryApi.some(row => row.country_name === 'United Kingdom'))
  await desktop.getByLabel('Start date').fill('2012-01-01')
  await desktop.getByLabel('Exclusive end date').fill('2012-01-02')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.getByText('No eligible country sales in this range').waitFor()
  await desktop.getByRole('link', { name: 'Product analytics' }).click()
  await desktop.getByText('No eligible product sales in this range').waitFor()
  await desktop.getByRole('link', { name: 'Sales analytics' }).click()
  await desktop.getByText('Outside source', { exact: true }).waitFor()
  await desktop.getByLabel('Start date').fill('2009-12-01')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.locator('.trend-coverage').getByText(/£62,763.59/).waitFor()
  await desktop.getByRole('link', { name: 'Cancellation analytics' }).click()
  const partial = await readCancellations(desktop, '2009-12-01', '2009-12-04')
  await checkCancellationMetrics(desktop, partial.metrics)
  await desktop.getByRole('heading', { name: 'Partially processed range' }).waitFor()
  await desktop.screenshot({ path: path.join(evidenceDir, 'pb15-cancellations-desktop.png'), fullPage: true, animations: 'disabled' })

  await desktop.getByLabel('Exclusive end date').fill('2009-12-02')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  const dayOne = await readCancellations(desktop, '2009-12-01', '2009-12-02')
  await checkCancellationMetrics(desktop, dayOne.metrics)
  assert.equal(await desktop.getByRole('heading', { name: 'Partially processed range' }).count(), 0)

  await desktop.getByLabel('Start date').fill('2009-12-03')
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.getByText('No committed dates in this range.').waitFor()
  assert.equal(await desktop.getByRole('region', { name: 'Cancellation metrics' }).count(), 0)
  await desktop.getByLabel('Start date').fill('2009-12-01')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await checkCancellationMetrics(desktop, partial.metrics)
  const normalOperationErrors = [...errors]

  await desktop.getByRole('link', { name: 'Overview' }).click()
  await desktop.route('**/api/v1/analytics/overview?start_date=2009-12-01*', route => route.fulfill({
    status: 503,
    contentType: 'application/json',
    body: JSON.stringify({ error: { code: 'database_unavailable', message: 'Analytical data is temporarily unavailable.' } }),
  }))
  await desktop.getByLabel('Exclusive end date').fill('2009-12-04')
  await desktop.getByRole('button', { name: /Apply filters/ }).click()
  await desktop.getByRole('alert').getByText('Analytical data is temporarily unavailable.').waitFor()

  const mobileChecks = []
  const screenshots = []
  const pages = [
    ['Overview', 'overview', '.sales-chart .gross-bar'],
    ['Sales analytics', 'sales-trend', '.analytics-chart rect.amount'],
    ['Product analytics', 'products', '.ranking-chart rect'],
    ['Country analytics', 'countries', '.ranking-chart rect'],
    ['Cancellation analytics', 'cancellations', '.share-chart'],
  ]

  for (const width of [360, 390, 430]) {
    const mobile = await browser.newPage({
      viewport: { width, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true,
    })
    mobile.setDefaultTimeout(8_000)
    const mobileErrors = []
    mobile.on('pageerror', error => mobileErrors.push(error.message))
    mobile.on('console', message => {
      if (message.type() === 'error') mobileErrors.push(message.text())
    })
    await mobile.goto(baseUrl, { waitUntil: 'networkidle' })
    const menu = mobile.getByRole('button', { name: 'Toggle navigation' })
    const drawer = mobile.locator('#site-navigation')
    const close = mobile.getByRole('button', { name: 'Close navigation' })
    const backdrop = mobile.locator('.drawer-backdrop')

    await menu.tap()
    await close.waitFor()
    assert.equal(await close.evaluate(element => document.activeElement === element), true)
    assert.equal(await mobile.locator('.main-content').evaluate(element => element.inert), true)
    await mobile.keyboard.press('Shift+Tab')
    assert.equal(await drawer.getByRole('link', { name: /API documentation/ }).evaluate(element => document.activeElement === element), true)
    await mobile.keyboard.press('Escape')
    await drawer.waitFor({ state: 'hidden' })
    assert.equal(await menu.evaluate(element => document.activeElement === element), true)
    await menu.tap()
    await backdrop.tap({ position: { x: width - 12, y: 65 } })
    await drawer.waitFor({ state: 'hidden' })
    await menu.tap()
    await close.tap()
    await drawer.waitFor({ state: 'hidden' })

    for (const [title, slug, bar] of pages) {
      await menu.tap()
      await drawer.getByRole('link', { name: title, exact: true }).tap()
      await drawer.waitFor({ state: 'hidden' })
      await backdrop.waitFor({ state: 'detached' })
      assert.equal(await menu.getAttribute('aria-expanded'), 'false')
      await mobile.getByRole('heading', { name: title, level: 1 }).waitFor()
      await mobile.locator(bar).first().waitFor()
      await mobile.getByText(/Partially processed range/).waitFor()
      if (slug === 'cancellations') {
        await checkCancellationMetrics(mobile, partial.metrics)
      }
      if (slug === 'sales-trend') {
        await mobile.getByLabel('Period').selectOption('month')
        await mobile.getByText(/Partial total \(2 of 3 selected dates processed\)/).waitFor()
        await mobile.getByText(/£115,936.62.*Partial total/).waitFor()
      }
      if (slug === 'countries') {
        const japan = mobile.getByRole('row').filter({ hasText: 'Japan' })
        assert.match(await japan.innerText(), /£-208\.75/)
        const values = await mobile.evaluate(async () => {
          const response = await fetch('/api/v1/analytics/countries?start_date=2009-12-01&end_date=2009-12-04')
          return (await response.json()).countries.find(row => row.country_name === 'Japan').net_sales_gbp
        })
        assert.equal(values, '-208.7500')
      }

      for (const selector of ['h1', 'input[type=date]', 'input[aria-label="Product code"]', '.apply-button', '.reset-button', '.analytics-controls select', 'main svg[role=img]', 'main table']) {
        for (const element of await mobile.locator(selector).all()) {
          await element.scrollIntoViewIfNeeded()
          const reachable = await element.evaluate(node => {
            const rect = node.getBoundingClientRect()
            const hit = document.elementFromPoint(
              rect.left + rect.width / 2, Math.max(0, rect.top) + Math.min(rect.height, innerHeight - Math.max(0, rect.top)) / 2,
            )
            return rect.width > 0 && rect.left >= 0 && rect.right <= innerWidth + 1 && node.contains(hit)
          })
          assert.ok(reachable, `${width}px ${title} ${selector} must fit and be unobstructed`)
        }
      }
      const layout = await mobile.evaluate(() => ({
        viewport: innerWidth,
        main: document.querySelector('.main-content').getBoundingClientRect().width,
        document: document.documentElement.scrollWidth,
        drawer: getComputedStyle(document.querySelector('.sidebar')).display,
        drawerAnimations: document.querySelector('.sidebar').getAnimations().length,
      }))
      assert.deepEqual(layout, { viewport: width, main: width, document: width, drawer: 'none', drawerAnimations: 0 })
      mobileChecks.push({ width, title, ...layout })
      const name = `pb15-${slug}-${width}.png`
      await mobile.evaluate(() => window.scrollTo(0, 0))
      await mobile.screenshot({ path: path.join(evidenceDir, name), fullPage: true, animations: 'disabled' })
      screenshots.push(name)
    }
    assert.deepEqual(mobileErrors, [], `mobile errors at ${width}px`)
    await mobile.close()
  }
  assert.deepEqual(normalOperationErrors, [], 'desktop normal-operation browser errors')
  console.log(JSON.stringify({ mobileChecks, screenshots: ['pb15-product-filter-desktop.png', ...screenshots], partial, dayOne, normalOperationErrors: normalOperationErrors.length }, null, 2))
  await desktop.close()
} finally {
  await browser.close()
}

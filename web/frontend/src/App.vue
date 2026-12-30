<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import SalesChart from './components/SalesChart.vue'
import TrendPage from './components/TrendPage.vue'
import ProductsPage from './components/ProductsPage.vue'
import CancellationsPage from './components/CancellationsPage.vue'
import CountriesPage from './components/CountriesPage.vue'
import { addOneDay, fetchOverview, formatDate, formatGbp } from './api'
import type { OverviewFilters, OverviewResponse } from './api'

const loading = ref(true)
const applying = ref(false)
const error = ref('')
const overview = ref<OverviewResponse | null>(null)
const startDate = ref('')
const endDate = ref('')
const productCodeDraft = ref('')
const appliedStockCode = ref('')
const filterError = ref('')
const defaultStartDate = ref('')
const defaultEndDate = ref('')
const mobileNavOpen = ref(false)
const menuButton = ref<HTMLButtonElement | null>(null)
const closeButton = ref<HTMLButtonElement | null>(null)
let mobileLayout: MediaQueryList | undefined

async function openNavigation() {
  mobileNavOpen.value = true
  await nextTick()
  closeButton.value?.focus()
}

async function closeNavigation() {
  if (!mobileNavOpen.value) return
  mobileNavOpen.value = false
  await nextTick()
  menuButton.value?.focus()
}

function onLayoutChange(event: MediaQueryListEvent) {
  if (!event.matches && mobileNavOpen.value) {
    mobileNavOpen.value = false
    void nextTick(() => document.querySelector<HTMLElement>('.nav-link.active')?.focus())
  }
}

function onDrawerKey(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    event.preventDefault()
    void closeNavigation()
  }
  if (event.key !== 'Tab') return
  const controls = (event.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('button, a[href]')
  const first = controls[0]
  const last = controls[controls.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}
const hasLoadedRange = ref(false)
const activePage = ref<'overview'|'sales'|'products'|'countries'|'cancellations'>('overview')
const pageTitle = computed(() => ({ overview: 'Overview', sales: 'Sales analytics', products: 'Product analytics', countries: 'Country analytics', cancellations: 'Cancellation analytics' })[activePage.value])

const days = computed(() => overview.value?.date_processing ?? [])
const processedDays = computed(() => days.value.filter(day => day.status === 'processed'))
const unprocessedDays = computed(() => days.value.filter(day => day.status === 'not_processed'))
const emptyDays = computed(() => days.value.filter(day => day.status === 'processed_empty'))
const sourceDateSpan = computed(() => {
  if (!overview.value) return 0
  const first = Date.parse(`${overview.value.source.data_start_date}T00:00:00Z`)
  const last = Date.parse(`${overview.value.source.data_end_date_exclusive}T00:00:00Z`)
  return Math.max(1, Math.round((last - first) / 86_400_000))
})
const rangeLabel = computed(() => {
  if (!overview.value?.filters.start_date || !overview.value.filters.end_date_exclusive) return 'All committed dates'
  return `${formatDate(overview.value.filters.start_date)} – ${formatDate(addPreviousDay(overview.value.filters.end_date_exclusive))}`
})

function addPreviousDay(value: string): string {
  const date = new Date(`${value}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() - 1)
  return date.toISOString().slice(0, 10)
}

function nextDay(value: string): string {
  const parsed = new Date(`${value}T00:00:00Z`)
  parsed.setUTCDate(parsed.getUTCDate() + 1)
  return parsed.toISOString().slice(0, 10)
}

async function load(filters?: OverviewFilters, initial = false) {
  error.value = ''
  if (initial) loading.value = true
  else applying.value = true
  try {
    const response = await fetchOverview(filters)
    overview.value = response
    if (filters) appliedStockCode.value = filters.stockCode?.trim() ?? ''
    if (!hasLoadedRange.value) {
      const first = response.source.data_start_date
      const last = response.source.latest_committed_event_date
        ? addOneDay(nextDay(response.source.latest_committed_event_date))
        : nextDay(first)
      startDate.value = first
      endDate.value = last
      defaultStartDate.value = first
      defaultEndDate.value = last
      hasLoadedRange.value = true
      if (!filters) {
        await load({ startDate: first, endDateExclusive: last })
        return
      }
    }
  } catch (failure) {
    error.value = failure instanceof Error ? failure.message : 'The analytics service could not be reached.'
  } finally {
    loading.value = false
    applying.value = false
  }
}

function applyDateRange() {
  if (!startDate.value || !endDate.value || startDate.value >= endDate.value) {
    filterError.value = 'Choose a start date before the exclusive end date.'
    error.value = ''
    return
  }
  const productCode = productCodeDraft.value.trim()
  if (productCode.length > 64 || /[\x00-\x1f\x7f]/.test(productCode)) {
    filterError.value = 'Product code must be 1 to 64 printable characters.'
    error.value = ''
    return
  }
  filterError.value = ''
  void load({ startDate: startDate.value, endDateExclusive: endDate.value, stockCode: productCode || undefined })
}

function resetFilters() {
  if (!defaultStartDate.value || !defaultEndDate.value) return
  startDate.value = defaultStartDate.value
  endDate.value = defaultEndDate.value
  productCodeDraft.value = ''
  filterError.value = ''
  void load({ startDate: defaultStartDate.value, endDateExclusive: defaultEndDate.value })
}

onMounted(() => {
  mobileLayout = window.matchMedia?.('(max-width: 780px)')
  mobileLayout?.addEventListener('change', onLayoutChange)
  void load(undefined, true)
})
onBeforeUnmount(() => mobileLayout?.removeEventListener('change', onLayoutChange))

function metricCards(data: OverviewResponse) {
  return [
    { label: 'Gross sales', value: formatGbp(data.metrics.gross_sales_gbp), note: 'Positive qualifying sales · GBP', icon: '↗', tone: 'blue' },
    { label: 'Net sales', value: formatGbp(data.metrics.net_sales_gbp), note: 'Sales less cancellations · GBP', icon: '⌁', tone: 'teal' },
    { label: 'Cancellations', value: formatGbp(data.metrics.cancellation_amount_gbp), note: `${data.metrics.cancellation_invoices.toLocaleString()} cancellation invoices · GBP`, icon: '↶', tone: 'amber' },
    { label: 'Orders', value: data.metrics.qualifying_orders.toLocaleString(), note: 'Distinct qualifying invoices', icon: '▤', tone: 'navy' },
    { label: 'Identified customers', value: data.metrics.identified_customers.toLocaleString(), note: 'Distinct known customers in selected range', icon: '◎', tone: 'violet' },
    { label: 'DQ11-clear transaction lines', value: data.metrics.eligible_transaction_lines.toLocaleString(), note: 'Committed rows with DQ11 status clear', icon: '≡', tone: 'slate' },
  ]
}
</script>

<template>
  <div class="app-shell">
    <div v-if="mobileNavOpen" class="drawer-backdrop" aria-hidden="true" @click="closeNavigation" />
    <aside id="site-navigation" class="sidebar" :class="{ 'sidebar-open': mobileNavOpen }"
      :role="mobileNavOpen ? 'dialog' : undefined" :aria-modal="mobileNavOpen || undefined"
      :aria-label="mobileNavOpen ? 'Navigation' : undefined" @keydown="mobileNavOpen && onDrawerKey($event)">
      <button v-if="mobileNavOpen" ref="closeButton" class="drawer-close" type="button" aria-label="Close navigation" @click="closeNavigation">×</button>
      <a class="brand" href="#overview" aria-label="RetailInsight home" @click="activePage = 'overview'; closeNavigation()">
        <span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 19V9m5 10V5m5 14v-7m5 7V3M2 19h20M3 7l5-3 5 5 7-7" /></svg></span>
        <span>Retail<span>Insight</span><small>RETAIL INTELLIGENCE</small></span>
      </a>
      <div class="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        <a class="nav-link" :class="{active:activePage==='overview'}" :aria-current="activePage === 'overview' ? 'page' : undefined" href="#overview" @click="activePage='overview';closeNavigation()"><span class="nav-icon" aria-hidden="true">▦</span>Overview</a>
        <a class="nav-link" :class="{active:activePage==='sales'}" :aria-current="activePage === 'sales' ? 'page' : undefined" href="#sales" @click="activePage='sales';closeNavigation()"><span class="nav-icon" aria-hidden="true">◫</span>Sales analytics</a>
        <a class="nav-link" :class="{active:activePage==='products'}" :aria-current="activePage === 'products' ? 'page' : undefined" href="#products" @click="activePage='products';closeNavigation()"><span class="nav-icon" aria-hidden="true">◇</span>Product analytics</a>
        <a class="nav-link" :class="{active:activePage==='countries'}" :aria-current="activePage === 'countries' ? 'page' : undefined" href="#countries" @click="activePage='countries';closeNavigation()"><span class="nav-icon" aria-hidden="true">◎</span>Country analytics</a>
        <a class="nav-link" :class="{active:activePage==='cancellations'}" :aria-current="activePage === 'cancellations' ? 'page' : undefined" href="#cancellations" @click="activePage='cancellations';closeNavigation()"><span class="nav-icon" aria-hidden="true">↶</span>Cancellation analytics</a>
      </nav>
      <div class="sidebar-bottom">
        <div class="data-note"><span class="pulse" />Historical data<br /><strong>Warehouse connected</strong></div>
        <a class="docs-link" href="/docs" target="_blank" rel="noreferrer">API documentation <span>↗</span></a>
      </div>
    </aside>

    <main id="overview" class="main-content" :inert="mobileNavOpen">
      <header class="topbar">
        <button ref="menuButton" class="mobile-menu" type="button" aria-label="Toggle navigation" aria-controls="site-navigation" :aria-expanded="mobileNavOpen" @click="openNavigation">☰</button>
        <div class="breadcrumb">Workspace <span>/</span> <strong>{{ pageTitle }}</strong></div>
        <div class="topbar-right"><span class="environment-tag"><i />Live warehouse</span><span class="avatar">RI</span></div>
      </header>

      <div class="page-wrap">
        <section class="page-heading">
          <div><p class="eyebrow">RETAIL PERFORMANCE</p><h1>{{ pageTitle }}</h1><p class="subheading">A clear view of committed sales activity across your historical data.</p></div>
          <div class="range-chip"><span class="calendar-icon">▦</span><span>{{ rangeLabel }}</span><span class="range-caret">⌄</span></div>
        </section>

        <section class="filter-panel" aria-label="Date range filter">
          <div class="filter-title"><span class="filter-icon">◷</span><div><strong>Reporting period</strong><small>Start date included · end date excluded</small></div></div>
          <div class="filter-controls">
            <label>From <input v-model="startDate" aria-label="Start date" type="date" /></label>
            <span class="filter-arrow">→</span>
            <label>To <input v-model="endDate" aria-label="Exclusive end date" type="date" /></label>
            <label class="product-filter">Product code <input v-model="productCodeDraft" aria-label="Product code" type="search" placeholder="Any product" @keyup.enter="applyDateRange" /></label>
            <div class="filter-actions">
              <button class="reset-button" type="button" :disabled="loading || applying" @click="resetFilters">Reset filters</button>
              <button class="apply-button" type="button" :disabled="loading || applying" @click="applyDateRange">{{ applying ? 'Updating…' : 'Apply filters' }} <span>→</span></button>
            </div>
          </div>
        </section>

        <div v-if="filterError" class="inline-error" role="alert">{{ filterError }}</div>
        <div v-if="loading" class="state-panel loading-state" role="status"><span class="spinner" />Loading committed warehouse analytics…</div>
        <div v-else-if="error && !overview" class="state-panel error-panel" role="alert"><span class="state-symbol">!</span><div><strong>Analytics could not be loaded</strong><p>{{ error }}</p><button class="retry-button" @click="load(undefined, true)">Try again</button></div></div>
        <template v-else-if="overview">
          <div v-if="error" class="inline-error" role="alert"><strong>Could not update the reporting period.</strong> {{ error }} <button @click="error = ''" aria-label="Dismiss error">×</button></div>
          <div v-if="activePage !== 'cancellations' && unprocessedDays.length" class="coverage-alert" role="status"><span>◷</span><div><strong><template v-if="days.some(day => day.status.startsWith('processed'))">Partially processed range. </template>{{ unprocessedDays.length }} date{{ unprocessedDays.length === 1 ? '' : 's' }} in this range {{ unprocessedDays.length === 1 ? 'is' : 'are' }} not processed</strong><p>Those dates are not shown as zero sales. Current totals include committed records only.</p></div></div>
          <TrendPage v-if="activePage==='sales'" :start-date="overview.filters.start_date || startDate" :end-date-exclusive="overview.filters.end_date_exclusive || endDate" :stock-code="appliedStockCode" />
          <ProductsPage v-else-if="activePage==='products'" :start-date="overview.filters.start_date || startDate" :end-date-exclusive="overview.filters.end_date_exclusive || endDate" :stock-code="appliedStockCode" />
          <CountriesPage v-else-if="activePage==='countries'" :start-date="overview.filters.start_date || startDate" :end-date-exclusive="overview.filters.end_date_exclusive || endDate" :stock-code="appliedStockCode" />
          <CancellationsPage v-else-if="activePage==='cancellations'" :start-date="overview.filters.start_date || startDate" :end-date-exclusive="overview.filters.end_date_exclusive || endDate" :stock-code="appliedStockCode" />
          <template v-else>
          <div v-if="emptyDays.length" class="empty-day-alert" role="status"><span>✓</span><div><strong>{{ emptyDays.length }} processed date{{ emptyDays.length === 1 ? '' : 's' }} had no source records</strong><p>These are completed empty windows, separate from dates that have not been processed.</p></div></div>

          <section class="metric-grid" aria-label="Overview metrics">
            <article v-for="card in metricCards(overview)" :key="card.label" class="metric-card">
              <div class="metric-top"><span>{{ card.label }}</span><span class="metric-icon" :class="`icon-${card.tone}`">{{ card.icon }}</span></div>
              <strong class="metric-value" :class="{ 'money-value': card.label.includes('sales') || card.label === 'Cancellations' }">{{ card.value }}</strong>
              <span class="metric-note">{{ card.note }}</span>
              <div class="metric-accent" :class="`accent-${card.tone}`" />
            </article>
          </section>

          <section class="dashboard-grid">
            <article class="panel sales-panel">
              <header class="panel-header"><div><p class="eyebrow">SALES PERFORMANCE</p><h2>Gross and net sales</h2></div><span class="unit-pill">GBP · Daily</span></header>
              <div v-if="!processedDays.length" class="chart-empty"><span>▤</span><strong>No processed dates in this range</strong><p>Choose dates with committed historical windows to see sales.</p></div>
              <SalesChart v-else :days="days" />
            </article>
            <article class="panel coverage-panel">
              <header class="panel-header"><div><p class="eyebrow">DATA FRESHNESS</p><h2>Historical coverage</h2></div><span class="status-pill"><i />{{ overview.source.committed_window_count }} committed</span></header>
              <div class="coverage-summary"><div><small>Source period</small><strong>{{ formatDate(overview.source.data_start_date) }}</strong><span>through {{ formatDate(addPreviousDay(overview.source.data_end_date_exclusive)) }}</span></div><div class="coverage-count"><strong>{{ overview.source.committed_window_count }} <small>/ {{ sourceDateSpan }}</small></strong><span>daily windows committed</span></div></div>
              <p class="coverage-scope-note">Window and row counts reflect warehouse-wide ingestion. KPI and chart amounts follow the selected filters.</p>
              <div class="progress-track" role="progressbar" :aria-valuenow="overview.source.committed_window_count" :aria-valuemax="sourceDateSpan" aria-label="Committed historical windows"><span :style="{ width: `${Math.max(1, overview.source.committed_window_count / sourceDateSpan * 100)}%` }" /></div>
              <div class="latest-row"><span><i class="check-dot">✓</i>Latest committed event</span><strong>{{ overview.source.latest_committed_event_date ? formatDate(overview.source.latest_committed_event_date) : 'No committed events' }}</strong></div>
              <div class="date-status-list"><div v-for="day in days" :key="day.event_date" class="date-status-row"><span>{{ formatDate(day.event_date) }}</span><span v-if="day.status === 'processed'" class="date-badge done">Processed · {{ day.accepted_rows.toLocaleString() }} lines</span><span v-else-if="day.status === 'processed_empty'" class="date-badge empty">Processed · no source rows</span><span v-else-if="day.status === 'not_processed'" class="date-badge pending">Not processed</span><span v-else class="date-badge empty">{{ day.status.replaceAll('_', ' ') }}</span></div></div>
            </article>
          </section>
          <footer class="page-footer"><span>RetailInsight · Historical retail data · GBP</span><span>Source: active committed warehouse snapshot</span></footer>
          </template>
        </template>
      </div>
    </main>
  </div>
</template>

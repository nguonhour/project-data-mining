<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch, nextTick } from 'vue'
import * as d3 from 'd3'
import { fetchTrend, formatDate, formatGbp } from '../api'
import type { TrendPoint, TrendResponse } from '../api'

const props = defineProps<{ startDate: string; endDateExclusive: string; stockCode?: string }>()
const data = ref<{ gross: TrendResponse; net: TrendResponse } | null>(null)
const loading = ref(true)
const error = ref('')
const granularity = ref<'day' | 'month'>('day')
const selectedPeriod = ref('')
const host = ref<HTMLElement | null>(null)
const selectedPoint = computed(() => {
  if (!data.value) return undefined
  const gross = data.value.gross.points.find(point => point.period_start === selectedPeriod.value)
  const net = data.value.net.points.find(point => point.period_start === selectedPeriod.value)
  if (gross && net) return { gross, net }
  const lastKnown = [...data.value.gross.points].reverse().find(point => point.amount_gbp !== null)
  if (!lastKnown) return undefined
  return {
    gross: lastKnown,
    net: data.value.net.points.find(point => point.period_start === lastKnown.period_start)!,
  }
})
const incompletePoints = computed(() => data.value?.gross.points.filter(point => point.amount_gbp === null || point.status === 'partially_processed') ?? [])
let observer: ResizeObserver | undefined
let requestVersion = 0

async function load() {
  const version = ++requestVersion
  loading.value = true
  error.value = ''
  const filters = { startDate: props.startDate, endDateExclusive: props.endDateExclusive, stockCode: props.stockCode || undefined }
  try {
    const [gross, net] = await Promise.all([
      fetchTrend(filters, granularity.value, 'gross_sales_gbp'),
      fetchTrend(filters, granularity.value, 'net_sales_gbp'),
    ])
    if (version === requestVersion) {
      data.value = { gross, net }
      selectedPeriod.value = [...gross.points].reverse().find(point => point.amount_gbp !== null)?.period_start ?? gross.points.at(-1)?.period_start ?? ''
    }
  } catch (e) {
    if (version === requestVersion) error.value = e instanceof Error ? e.message : 'Sales trends could not be loaded.'
  } finally {
    if (version === requestVersion) { loading.value = false; await nextTick(); draw() }
  }
}

function draw() {
  if (!host.value || !data.value) return
  const points = data.value.gross.points
  const grossByPeriod = new Map(data.value.gross.points.map(point => [point.period_start, point]))
  const netByPeriod = new Map(data.value.net.points.map(point => [point.period_start, point]))
  const width = Math.max(320, host.value.clientWidth)
  const height = 330
  const margin = { top: 24, right: 18, bottom: 58, left: 74 }
  const svg = d3.select(host.value).select('svg')
  svg.selectAll('*').remove()
  svg.attr('viewBox', `0 0 ${width} ${height}`).attr('role', 'img')
    .attr('aria-label', `${granularity.value} gross and net sales in GBP`)
  const plot = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`)
  const innerWidth = width - margin.left - margin.right
  const innerHeight = height - margin.top - margin.bottom
  const x = d3.scaleBand<string>().domain(points.map(point => point.period_start)).range([0, innerWidth]).padding(.25)
  const seriesX = d3.scaleBand<'gross' | 'net'>().domain(['gross', 'net']).range([0, x.bandwidth()]).padding(.12)
  const values = [...data.value.gross.points, ...data.value.net.points]
    .flatMap(point => point.amount_gbp === null ? [] : [Number(point.amount_gbp)])
  const y = d3.scaleLinear().domain([Math.min(0, d3.min(values) ?? 0), d3.max(values) || 1]).nice().range([innerHeight, 0])
  plot.append('g').call(d3.axisLeft(y).ticks(5).tickFormat(value => `£${d3.format('~s')(Number(value))}`))
    .call(axis => axis.select('.domain').remove())
    .call(axis => axis.selectAll('.tick line').clone().attr('x2', innerWidth).attr('stroke', '#e7edef'))

  const tickEvery = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(innerWidth / 82))))
  const tickValues = granularity.value === 'month'
    ? points.map(point => point.period_start)
    : points.filter((_, index) => index % tickEvery === 0 || index === points.length - 1).map(point => point.period_start)
  plot.append('g').attr('transform', `translate(0,${innerHeight})`)
    .call(d3.axisBottom(x).tickValues(tickValues).tickSizeOuter(0).tickFormat(value => granularity.value === 'month'
      ? new Intl.DateTimeFormat('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`))
      : new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`))))
    .call(axis => axis.select('.domain').attr('stroke', '#d8e0e3'))

  const drawSeries = (key: 'gross' | 'net', lookup: Map<string, TrendPoint>, color: string, label: string) => {
    const known = points.map(point => lookup.get(point.period_start))
      .filter((point): point is TrendPoint => Boolean(point && point.amount_gbp !== null))
    plot.selectAll(`rect.${key}-amount`).data(known).join('rect').attr('class', `${key}-amount`)
      .attr('x', point => (x(point.period_start) ?? 0) + (seriesX(key) ?? 0))
      .attr('y', point => y(Number(point.amount_gbp)))
      .attr('width', seriesX.bandwidth()).attr('height', point => innerHeight - y(Number(point.amount_gbp)))
      .attr('rx', 3).attr('fill', color)
      .append('title').text(point => `${formatDate(point.period_start)} · ${label}: ${formatGbp(point.amount_gbp!, 4)}`)
  }
  drawSeries('gross', grossByPeriod, '#2385ce', 'Gross sales')
  drawSeries('net', netByPeriod, '#0f9b8e', 'Net sales')

  plot.append('rect').attr('class', 'trend-hitarea').attr('width', innerWidth).attr('height', innerHeight)
    .attr('fill', 'transparent').style('cursor', 'crosshair')
    .on('pointermove', (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') return
      const [pointerX] = d3.pointer(event)
      const index = Math.max(0, Math.min(points.length - 1, Math.floor(pointerX / x.step())))
      selectedPeriod.value = points[index]!.period_start
    })
    .on('pointerup', (event: PointerEvent) => {
      const [pointerX] = d3.pointer(event)
      const index = Math.max(0, Math.min(points.length - 1, Math.floor(pointerX / x.step())))
      selectedPeriod.value = points[index]!.period_start
    })
}

onMounted(() => {
  void load()
  if (host.value && 'ResizeObserver' in window) {
    observer = new ResizeObserver(draw)
    observer.observe(host.value)
  }
})
watch(() => [props.startDate, props.endDateExclusive, props.stockCode, granularity.value], () => void load())
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <section class="analytics-page">
    <div class="analytics-heading">
      <div><p class="eyebrow">F19 · SALES PERFORMANCE</p><h2>Sales trends</h2><p>Compare daily or monthly gross sales with net sales in GBP.</p></div>
      <div class="analytics-controls">
        <label>Period<select v-model="granularity"><option value="day">Daily</option><option value="month">Monthly</option></select></label>
      </div>
    </div>
    <div v-if="loading" class="chart-state" role="status"><span class="spinner" />Loading sales trends…</div>
    <div v-else-if="error" class="chart-state error-panel" role="alert">{{ error }} <button class="retry-button" @click="load">Retry</button></div>
    <div v-else-if="!data?.gross.points.length" class="chart-empty"><strong>No dates in this range</strong><p>Choose another date range.</p></div>
    <template v-else>
      <div ref="host" class="analytics-chart"><svg /></div>
      <div class="trend-legend" aria-label="Chart legend">
        <span><i class="legend-dot gross-dot" />Gross sales</span>
        <span><i class="legend-dot net-dot" />Net sales</span>
      </div>
      <div v-if="selectedPoint" class="trend-readout">
        <label>Selected {{ granularity === 'month' ? 'month' : 'date' }}
          <select v-model="selectedPeriod">
            <option v-for="point in data.gross.points" :key="point.period_start" :value="point.period_start">
              {{ formatDate(point.period_start) }}<template v-if="point.amount_gbp === null"> · {{ point.status === 'outside_source' ? 'Outside source' : 'Not processed' }}</template>
            </option>
          </select>
        </label>
        <strong><i class="legend-dot gross-dot" />Gross <span>{{ selectedPoint.gross.amount_gbp === null ? 'No committed value' : formatGbp(selectedPoint.gross.amount_gbp, 4) }}</span></strong>
        <strong><i class="legend-dot net-dot" />Net <span>{{ selectedPoint.net.amount_gbp === null ? 'No committed value' : formatGbp(selectedPoint.net.amount_gbp, 4) }}</span></strong>
        <span class="trend-period-note">{{ granularity === 'day' ? `${data.gross.points.length} calendar dates` : `${data.gross.points.length} monthly periods` }} · exact GBP amounts</span>
      </div>
      <div v-if="incompletePoints.length" class="trend-coverage">
        <span v-for="point in incompletePoints" :key="point.period_start">
          {{ formatDate(point.period_start) }}: {{ point.status === 'outside_source' ? 'Outside source' : point.status === 'partially_processed' ? `Partial coverage (${point.processed_dates} processed, ${point.unprocessed_dates} unprocessed)` : 'Not processed' }}
        </span>
      </div>
    </template>
    <small class="contract-note">Date range: [start, end) · Net sales are gross sales less cancellations · DQ11 merchandise eligibility applied.</small>
  </section>
</template>

<style scoped>
.trend-legend{display:flex;justify-content:center;gap:18px;margin:0 0 10px;color:#61747d;font-size:10px}.trend-legend span{display:flex;align-items:center;gap:6px}.trend-readout{display:flex;align-items:center;flex-wrap:wrap;gap:10px 18px;margin:8px 0 12px;padding:11px 13px;border:1px solid #e1e8eb;border-radius:8px;background:#f6fafb;color:#385766;font-size:11px}.trend-readout label,.trend-readout strong{display:inline-flex;align-items:center;gap:8px}.trend-readout select{padding:6px 8px;border:1px solid #cbd9de;border-radius:5px;background:white;color:inherit;font:inherit}.trend-readout strong{font-variant-numeric:tabular-nums}.trend-readout strong span{color:#0d8d80}.trend-period-note{color:#82949b;font-size:9px}.trend-coverage{display:flex;gap:7px;flex-wrap:wrap;margin:4px 0 13px}.trend-coverage span{padding:6px 8px;border-radius:6px;background:#fff6e8;color:#9a702c;font-size:9px}
</style>

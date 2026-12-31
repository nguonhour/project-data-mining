<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as d3 from 'd3'
import { formatGbp, type DateProcessing } from '../api'

const props = defineProps<{ days: DateProcessing[] }>()
const host = ref<HTMLElement | null>(null)
const validDays = computed(() => props.days.filter(day => day.status === 'processed' && day.gross_sales_gbp !== null && day.net_sales_gbp !== null))
const selectedDate = ref('')
const selectedDay = computed(() => validDays.value.find(day => day.event_date === selectedDate.value) ?? validDays.value.at(-1))
let observer: ResizeObserver | undefined
const dateLabel = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })

function formatDay(value: string) {
  return dateLabel.format(new Date(`${value}T00:00:00Z`))
}

function draw() {
  if (!host.value) return
  const width = host.value.clientWidth
  if (width <= 80) return
  const height = 300
  const margin = { top: 18, right: 14, bottom: 48, left: 66 }
  const svg = d3.select(host.value).select<SVGSVGElement>('svg')
  svg.selectAll('*').remove()
  svg.attr('viewBox', `0 0 ${width} ${height}`).attr('role', 'img')
    .attr('aria-label', 'Daily gross sales and net sales in pounds sterling')
  const plot = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`)
  const innerWidth = width - margin.left - margin.right
  const innerHeight = height - margin.top - margin.bottom
  const x = d3.scaleBand<string>()
    .domain(validDays.value.map(day => day.event_date))
    .range([0, innerWidth]).padding(0.34)
  const dates = x.domain()
  const maxTicks = Math.max(2, Math.floor(innerWidth / 58) + 1)
  const tickCount = Math.min(maxTicks, dates.length)
  const ticks = tickCount < 2 ? dates : Array.from({ length: tickCount }, (_, i) =>
    dates[Math.round(i * (dates.length - 1) / (tickCount - 1))]!,
  )
  const max = d3.max(validDays.value, day => Math.max(Number(day.gross_sales_gbp), Number(day.net_sales_gbp))) ?? 0
  const min = d3.min(validDays.value, day => Math.min(Number(day.gross_sales_gbp), Number(day.net_sales_gbp))) ?? 0
  const y = d3.scaleLinear().domain([Math.min(0, min) * 1.13, Math.max(0, max) * 1.13 || 1]).nice().range([innerHeight, 0])
  const baseline = y(0)
  const axis = d3.axisLeft(y).ticks(4).tickFormat(value => `£${d3.format('~s')(Number(value))}`)
  plot.append('g').call(axis).call(group => group.select('.domain').remove())
    .call(group => group.selectAll('.tick line').clone().attr('x2', innerWidth).attr('stroke', '#e8eef0'))
  plot.append('g').attr('transform', `translate(0,${innerHeight})`)
    .call(d3.axisBottom(x).tickValues(ticks).tickFormat(formatDay).tickSizeOuter(0))
    .call(group => group.select('.domain').attr('stroke', '#d8e0e3'))
  const series = [
    { key: 'gross' as const, label: 'Gross sales', color: '#2385ce', field: 'gross_sales_gbp' as const },
    { key: 'net' as const, label: 'Net sales', color: '#0f9b8e', field: 'net_sales_gbp' as const },
  ]
  const bar = d3.scaleBand<'gross' | 'net'>()
    .domain(['gross', 'net']).range([0, x.bandwidth()]).padding(0.12)
  for (const item of series) {
    const bars = plot.selectAll<SVGRectElement, DateProcessing>(`.${item.key}-bar`)
      .data(validDays.value).join('rect').attr('class', `${item.key}-bar`)
      .attr('x', day => (x(day.event_date) ?? 0) + (bar(item.key) ?? 0))
      .attr('y', day => Math.min(baseline, y(Number(day[item.field]))))
      .attr('width', bar.bandwidth())
      .attr('height', day => Math.abs(baseline - y(Number(day[item.field]))))
      .attr('rx', Math.min(3, bar.bandwidth() / 2)).attr('fill', item.color)
    bars.append('title').text(day => `${day.event_date} · ${item.label}: £${day[item.field]}`)
  }

  if (dates.length) {
    const firstCenter = x(dates[0]!)! + x.bandwidth() / 2
    const selectAtPointer = (event: PointerEvent) => {
      const [pointerX] = d3.pointer(event)
      const index = Math.max(0, Math.min(dates.length - 1, Math.round((pointerX - firstCenter) / x.step())))
      selectedDate.value = dates[index]!
    }
    plot.append('rect').attr('width', innerWidth).attr('height', innerHeight)
      .attr('fill', 'transparent').style('cursor', 'crosshair')
      .on('pointermove', (event: PointerEvent) => {
        if (event.pointerType === 'mouse') selectAtPointer(event)
      })
      .on('pointerup', selectAtPointer)
  }
}

onMounted(() => {
  draw()
  if (host.value && 'ResizeObserver' in window) {
    observer = new ResizeObserver(draw)
    observer.observe(host.value)
  }
})
watch(() => props.days, async () => { await nextTick(); draw() }, { deep: true })
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="host" class="chart-host">
    <svg class="sales-chart" />
    <div v-if="selectedDay" class="chart-readout">
      <label>Sales date
        <select :value="selectedDay.event_date" @change="selectedDate = ($event.target as HTMLSelectElement).value">
          <option v-for="day in validDays" :key="day.event_date" :value="day.event_date">{{ day.event_date }}</option>
        </select>
      </label>
      <span><i class="legend-dot gross-dot" />Gross sales <strong>{{ formatGbp(selectedDay.gross_sales_gbp!, 4) }}</strong></span>
      <span><i class="legend-dot net-dot" />Net sales <strong>{{ formatGbp(selectedDay.net_sales_gbp!, 4) }}</strong></span>
    </div>
  </div>
</template>

<style scoped>
.chart-readout { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 10px 12px; border: 1px solid #e1e8eb; border-radius: 8px; background: #f6fafb; color: #385766; font-size: 12px; }
.chart-readout label, .chart-readout span { display: inline-flex; align-items: center; gap: 6px; }
.chart-readout select { font: inherit; color: inherit; border: 1px solid #cbd9de; border-radius: 4px; background: white; padding: 4px; }
.chart-readout strong { font-variant-numeric: tabular-nums; }
</style>

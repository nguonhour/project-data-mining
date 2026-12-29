<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as d3 from 'd3'
import type { DateProcessing } from '../api'

const props = defineProps<{ days: DateProcessing[] }>()
const host = ref<HTMLElement | null>(null)
const validDays = computed(() => props.days.filter(day => day.status === 'processed' && day.gross_sales_gbp !== null && day.net_sales_gbp !== null))
let observer: ResizeObserver | undefined

function draw() {
  if (!host.value) return
  const width = Math.max(320, host.value.clientWidth)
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
  const max = d3.max(validDays.value, day => Math.max(Number(day.gross_sales_gbp), Number(day.net_sales_gbp))) ?? 0
  const y = d3.scaleLinear().domain([0, max * 1.13 || 1]).nice().range([innerHeight, 0])
  const axis = d3.axisLeft(y).ticks(4).tickFormat(value => `£${d3.format('~s')(Number(value))}`)
  plot.append('g').call(axis).call(group => group.select('.domain').remove())
    .call(group => group.selectAll('.tick line').clone().attr('x2', innerWidth).attr('stroke', '#e8eef0'))
  plot.append('g').attr('transform', `translate(0,${innerHeight})`)
    .call(d3.axisBottom(x).tickFormat(value => {
      const [year, month, day] = value.split('-').map(Number)
      return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })
        .format(new Date(Date.UTC(year, month - 1, day)))
    }))
    .call(group => group.select('.domain').attr('stroke', '#d8e0e3'))
  const series = [
    { key: 'gross' as const, label: 'Gross sales', color: '#2385ce', field: 'gross_sales_gbp' as const },
    { key: 'net' as const, label: 'Net sales', color: '#0f9b8e', field: 'net_sales_gbp' as const },
  ]
  const groupWidth = x.bandwidth()
  const barWidth = groupWidth / 2 - 3
  for (const item of series) {
    const bars = plot.selectAll<SVGRectElement, DateProcessing>(`.${item.key}-bar`)
      .data(validDays.value).join('rect').attr('class', `${item.key}-bar`)
      .attr('x', day => (x(day.event_date) ?? 0) + (item.key === 'net' ? groupWidth / 2 + 1 : 2))
      .attr('y', day => y(Number(day[item.field])))
      .attr('width', Math.max(2, barWidth))
      .attr('height', day => innerHeight - y(Number(day[item.field])))
      .attr('rx', 4).attr('fill', item.color)
    bars.append('title').text(day => `${item.label}: £${day[item.field]}`)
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
    <div class="chart-legend" aria-label="Chart legend">
      <span><i class="legend-dot gross-dot" />Gross sales</span>
      <span><i class="legend-dot net-dot" />Net sales</span>
    </div>
  </div>
</template>

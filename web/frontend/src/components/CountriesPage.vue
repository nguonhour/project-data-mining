<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as d3 from 'd3'
import { fetchCountries, formatGbp } from '../api'
import type { CountriesResponse } from '../api'

const props = defineProps<{ startDate: string; endDateExclusive: string; stockCode?: string }>()
const result = ref<CountriesResponse | null>(null)
const busy = ref(true)
const error = ref('')
const host = ref<HTMLElement | null>(null)
const search = ref('')
const showAll = ref(false)
let observer: ResizeObserver | undefined
let requestVersion = 0

const chartCountries = computed(() => {
  const countries = result.value?.countries ?? []
  return showAll.value ? countries : countries.slice(0, 10)
})
const filteredCountries = computed(() => {
  const query = search.value.trim().toLocaleLowerCase()
  const countries = result.value?.countries ?? []
  return query ? countries.filter(item => item.country_name.toLocaleLowerCase().includes(query)) : countries
})

async function load() {
  const version = ++requestVersion
  busy.value = true
  error.value = ''
  try {
    const response = await fetchCountries({
      startDate: props.startDate,
      endDateExclusive: props.endDateExclusive,
      stockCode: props.stockCode || undefined,
    })
    if (version === requestVersion) result.value = response
  } catch (failure) {
    if (version === requestVersion) error.value = failure instanceof Error ? failure.message : 'Country analytics could not be loaded.'
  } finally {
    if (version === requestVersion) {
      busy.value = false
      await nextTick()
      draw()
      if (!observer && host.value && 'ResizeObserver' in window) {
        observer = new ResizeObserver(draw)
        observer.observe(host.value)
      }
    }
  }
}

function draw() {
  if (!host.value || !chartCountries.value.length) return
  const rows = chartCountries.value
  const width = Math.max(320, host.value.clientWidth)
  const height = Math.max(250, rows.length * 40 + 36)
  const margin = { top: 10, right: 96, bottom: 18, left: Math.min(190, width * 0.38) }
  const innerWidth = Math.max(100, width - margin.left - margin.right)
  const values = rows.map(item => Number(item.net_sales_gbp))
  const x = d3.scaleLinear()
    .domain([Math.min(0, d3.min(values) ?? 0), Math.max(0, d3.max(values) ?? 1)])
    .nice()
    .range([0, innerWidth])
  const y = d3.scaleBand<number>()
    .domain(rows.map((_, index) => index))
    .range([0, height - margin.top - margin.bottom])
    .padding(0.28)
  const zero = x(0)
  const svg = d3.select(host.value).select('svg')
  svg.selectAll('*').remove()
  svg.attr('viewBox', `0 0 ${width} ${height}`)
    .attr('role', 'img')
    .attr('aria-label', `Net sales by customer country in GBP, ${rows.length} countries shown`)

  const chart = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`)
  chart.append('line')
    .attr('x1', zero).attr('x2', zero)
    .attr('y1', 0).attr('y2', height - margin.top - margin.bottom)
    .attr('stroke', '#aab9bf').attr('stroke-dasharray', '3 4')
    .attr('aria-hidden', 'true')

  chart.selectAll('rect')
    .data(rows)
    .join('rect')
    .attr('x', item => Math.min(zero, x(Number(item.net_sales_gbp))))
    .attr('y', (_, index) => y(index) ?? 0)
    .attr('width', item => Math.max(1, Math.abs(x(Number(item.net_sales_gbp)) - zero)))
    .attr('height', y.bandwidth())
    .attr('rx', 4)
    .attr('fill', item => Number(item.net_sales_gbp) < 0 ? '#c65d52' : '#2385ce')
    .append('title')
    .text(item => `${item.country_name}: ${formatGbp(item.net_sales_gbp)}`)

  chart.selectAll('text.value')
    .data(rows)
    .join('text')
    .attr('class', 'value')
    .attr('x', item => x(Number(item.net_sales_gbp)) + (Number(item.net_sales_gbp) < 0 ? -7 : 7))
    .attr('y', (_, index) => (y(index) ?? 0) + y.bandwidth() / 2 + 4)
    .attr('text-anchor', item => Number(item.net_sales_gbp) < 0 ? 'end' : 'start')
    .attr('fill', '#385766')
    .text(item => formatGbp(item.net_sales_gbp))

  chart.selectAll('text.label')
    .data(rows)
    .join('text')
    .attr('class', 'label')
    .attr('x', -10)
    .attr('y', (_, index) => (y(index) ?? 0) + y.bandwidth() / 2 + 4)
    .attr('text-anchor', 'end')
    .attr('fill', '#385766')
    .text(item => item.country_name)
}

watch(() => [props.startDate, props.endDateExclusive, props.stockCode], () => void load())
watch(showAll, async () => { await nextTick(); draw() })
onMounted(() => void load())
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <section class="analytics-page country-analytics">
    <div class="analytics-heading">
      <div>
        <p class="eyebrow">F21 · CUSTOMER GEOGRAPHY</p>
        <h2>Sales by country</h2>
        <p>Net merchandise sales grouped by the customer country recorded in the warehouse.</p>
      </div>
    </div>

    <div v-if="busy" class="chart-state" role="status"><span class="spinner" />Loading country analytics…</div>
    <div v-else-if="error" class="chart-state error-panel" role="alert">
      {{ error }} <button class="retry-button" @click="load">Retry</button>
    </div>
    <div v-else-if="!result?.countries.length" class="chart-empty">
      <strong>No eligible country sales in this range</strong>
      <p>There are no committed sales or cancellation lines in the selected period.</p>
    </div>
    <template v-else>
      <section class="country-chart-panel" aria-labelledby="country-chart-title">
        <div class="country-chart-heading">
          <div>
            <h3 id="country-chart-title">Net sales by customer country</h3>
            <p>{{ showAll ? `All ${result.countries.length} countries` : `Top ${Math.min(10, result.countries.length)} by net sales` }} · GBP</p>
          </div>
          <button
            v-if="result.countries.length > 10"
            class="country-toggle"
            type="button"
            :aria-pressed="showAll"
            @click="showAll = !showAll"
          >{{ showAll ? 'Show top 10' : 'Show all countries' }}</button>
        </div>
        <div ref="host" class="country-chart"><svg /></div>
        <div class="country-legend" aria-label="Chart legend">
          <span><i class="country-positive-dot" />Positive net sales</span>
          <span><i class="country-negative-dot" />Negative net sales</span>
        </div>
      </section>

      <section class="country-table-panel" aria-labelledby="country-table-title">
        <div class="country-table-heading">
          <div>
            <h3 id="country-table-title">Country detail</h3>
            <p>{{ filteredCountries.length }} of {{ result.countries.length }} countries</p>
          </div>
          <label class="country-search">
            <span>Search countries</span>
            <input v-model="search" type="search" placeholder="e.g. France" aria-label="Search countries" />
          </label>
        </div>
        <div class="country-table-scroll" tabindex="0" aria-label="Scrollable country results">
          <table class="analytics-table">
            <thead><tr><th>Customer country</th><th>Eligible lines</th><th>Net sales (GBP)</th></tr></thead>
            <tbody>
              <tr v-for="item in filteredCountries" :key="item.country_name">
                <td>{{ item.country_name }}</td>
                <td>{{ item.eligible_lines.toLocaleString() }}</td>
                <td :class="{ 'negative-sales': Number(item.net_sales_gbp) < 0 }">{{ formatGbp(item.net_sales_gbp) }}</td>
              </tr>
              <tr v-if="!filteredCountries.length"><td colspan="3" class="country-no-results">No countries match “{{ search }}”.</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <small class="contract-note">Country means the recorded customer-country dimension; it does not indicate a store or customer location. Net sales include eligible sales and cancellation lines; DQ11 review flags are excluded.</small>
  </section>
</template>

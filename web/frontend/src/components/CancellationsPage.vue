<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { scaleLinear } from 'd3'
import { fetchCancellations, formatGbp } from '../api'
import type { CancellationsResponse } from '../api'

const props = defineProps<{ startDate: string; endDateExclusive: string; stockCode?: string }>()
const data = ref<CancellationsResponse | null>(null)
const loading = ref(true)
const error = ref('')
const retry = ref(0)

watch(() => [props.startDate, props.endDateExclusive, props.stockCode, retry.value], async (_, __, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  loading.value = true
  error.value = ''
  data.value = null
  try {
    const result = await fetchCancellations({
      startDate: props.startDate, endDateExclusive: props.endDateExclusive, stockCode: props.stockCode || undefined,
    })
    if (current) data.value = result
  } catch (failure) {
    if (current) error.value = failure instanceof Error ? failure.message : 'Cancellation analytics are unavailable.'
  } finally {
    if (current) loading.value = false
  }
}, { immediate: true })

const coverage = computed(() => data.value?.coverage)
const committed = computed(() => {
  const dates = coverage.value
  return dates ? dates.processed + dates.processed_empty + dates.processed_no_accepted : 0
})
const coverageLabels = {
  processed: 'Processed with accepted rows',
  processed_empty: 'Processed empty',
  processed_no_accepted: 'Processed with no accepted rows',
  not_processed: 'Not processed',
  outside_source: 'Outside source period',
}
const percent = computed(() => data.value?.metrics.cancellation_invoice_share_percent ?? null)
const shareWidth = scaleLinear().domain([0, 100]).range([0, 400]).clamp(true)
</script>

<template>
  <section v-if="loading" class="state-panel" role="status">Loading cancellation analytics…</section>
  <section v-else-if="error" class="state-panel error-panel" role="alert">
    <div><strong>Cancellation analytics could not be loaded</strong><p>{{ error }}</p>
      <button class="retry-button" @click="retry += 1">Try again</button>
    </div>
  </section>
  <template v-else-if="data && coverage">
    <section class="panel cancellation-coverage" aria-label="Cancellation date coverage">
      <h2>{{ committed && coverage.not_processed ? 'Partially processed range' : 'Date coverage' }}</h2>
      <ul>
        <template v-for="(label, status) in coverageLabels" :key="status">
          <li v-if="coverage[status]">{{ label }} · {{ coverage[status] }}</li>
        </template>
      </ul>
      <p v-if="committed && coverage.not_processed">Metrics cover committed dates only.</p>
    </section>

    <section v-if="!committed" class="state-panel" role="status">
      No committed dates in this range.
    </section>
    <template v-else>
      <section class="metric-grid" aria-label="Cancellation metrics">
        <article class="metric-card">
          <div class="metric-top">Cancellation invoice count</div>
          <strong class="metric-value">{{ data.metrics.cancellation_invoices.toLocaleString() }}</strong>
          <span class="metric-note">Distinct validated cancellation invoice IDs</span>
        </article>
        <article class="metric-card">
          <div class="metric-top">Cancellation magnitude</div>
          <strong class="metric-value">{{ formatGbp(data.metrics.cancellation_amount_gbp, 4) }}</strong>
          <span class="metric-note">Absolute value · GBP</span>
        </article>
        <article class="metric-card">
          <div class="metric-top">Signed cancellation total</div>
          <strong class="metric-value">{{ formatGbp(data.metrics.cancellation_signed_gbp, 4) }}</strong>
          <span class="metric-note">Sum of validated cancellation lines · GBP</span>
        </article>
      </section>

      <section class="panel cancellation-share" aria-labelledby="cancellation-share-title">
        <h2 id="cancellation-share-title">Cancellation invoice share</h2>
        <template v-if="percent !== null">
          <p class="metric-value share-value">{{ percent }}%</p>
          <p>{{ data.metrics.cancellation_invoices.toLocaleString() }} of {{ data.metrics.eligible_invoices.toLocaleString() }} eligible invoice IDs</p>
          <svg class="share-chart" viewBox="0 0 400 18" role="img"
            :aria-label="`${percent}% of eligible invoice IDs were cancellation invoices`">
            <rect width="400" height="18" rx="5" fill="#e3eaed" />
            <rect :width="shareWidth(Number(percent))" height="18" rx="5" fill="#0c9a8b" />
          </svg>
        </template>
        <p v-else>Share unavailable · 0 eligible invoice IDs in the committed dates.</p>
        <p>Distinct validated cancellation invoice IDs divided by distinct invoice IDs across validated sales and cancellations. Both counts use DQ11-clear rows in the selected dates.</p>
      </section>
    </template>
  </template>
</template>

<style scoped>
.cancellation-coverage { margin-bottom: 16px; }
.cancellation-coverage h2, .cancellation-share h2 { margin: 0; color: var(--navy); font-size: 16px; }
.cancellation-coverage ul { display: flex; flex-wrap: wrap; gap: 8px 16px; padding: 0; list-style: none; }
.cancellation-coverage li, .cancellation-coverage p, .cancellation-share p { font-size: 12px; line-height: 1.5; }
.cancellation-share .share-value { font-size: 24px; margin-bottom: 0; }
.share-chart { display: block; width: 100%; max-width: 540px; height: auto; margin: 14px 0; }
</style>

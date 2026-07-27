<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div v-if="placedOrder" class="submit-banner">
        <div class="submit-banner-text">
          {{ t('restocking.orderPlaced', {
            orderNumber: placedOrder.order_number,
            count: placedOrder.items.length,
            date: formatDate(placedOrder.expected_delivery)
          }) }}
        </div>
        <router-link to="/orders" class="submit-banner-link">
          {{ t('restocking.viewInOrders') }}
        </router-link>
      </div>

      <div class="card budget-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.availableBudget') }}</h3>
          <span class="budget-amount">{{ formatMoney(budget) }}</span>
        </div>
        <div class="budget-body">
          <input
            v-model.number="budget"
            type="range"
            class="budget-slider"
            :min="0"
            :max="maxBudget"
            :step="budgetStep"
            :aria-label="t('restocking.availableBudget')"
          >
          <div class="budget-scale">
            <span>{{ formatMoney(0) }}</span>
            <span>{{ formatMoney(maxBudget) }}</span>
          </div>
          <p class="budget-help">{{ t('restocking.budgetHelp') }}</p>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.allocated') }}</div>
          <div class="stat-value">{{ formatMoney(allocated) }}</div>
        </div>
        <div :class="['stat-card', overBudget ? 'danger' : 'success']">
          <div class="stat-label">{{ overBudget ? t('restocking.overBudget') : t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(Math.abs(remaining)) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ selectedLines.length }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.longestLeadTime') }}</div>
          <div class="stat-value">{{ longestLeadTime }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
            <p class="card-subtitle">{{ t('restocking.recommendationsHelp') }}</p>
          </div>
          <button
            v-if="hasOverrides"
            type="button"
            class="link-button"
            @click="resetOverrides"
          >
            {{ t('restocking.resetToRecommendation') }}
          </button>
        </div>

        <div class="table-container">
          <table class="restock-table">
            <thead>
              <tr>
                <th class="col-include"><span class="sr-only">{{ t('restocking.table.funding') }}</span></th>
                <th class="col-sku">{{ t('restocking.table.sku') }}</th>
                <th class="col-name">{{ t('restocking.table.itemName') }}</th>
                <th class="col-trend">{{ t('restocking.table.trend') }}</th>
                <th class="col-num">{{ t('restocking.table.shortfall') }}</th>
                <th class="col-num">{{ t('restocking.table.unitCost') }}</th>
                <th class="col-qty">{{ t('restocking.table.quantity') }}</th>
                <th class="col-num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="col-lead">{{ t('restocking.table.leadTime') }}</th>
                <th class="col-supplier">{{ t('restocking.table.supplier') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="line in lines"
                :key="line.item_sku"
                :class="{ 'row-excluded': !line.included }"
              >
                <td class="col-include">
                  <input
                    type="checkbox"
                    :checked="line.included"
                    :disabled="line.shortfall === 0"
                    :aria-label="line.item_name"
                    @change="toggleLine(line)"
                  >
                </td>
                <td class="col-sku"><strong>{{ line.item_sku }}</strong></td>
                <td class="col-name">{{ translateProductName(line.item_name) }}</td>
                <td class="col-trend">
                  <span :class="['badge', line.trend]">{{ t(`trends.${line.trend}`) }}</span>
                </td>
                <td class="col-num">{{ line.shortfall.toLocaleString() }}</td>
                <td class="col-num">{{ formatMoneyPrecise(line.unit_cost) }}</td>
                <td class="col-qty">
                  <input
                    v-model.number="quantityInputs[line.item_sku]"
                    type="number"
                    class="qty-input"
                    :min="0"
                    :max="line.shortfall"
                    :disabled="line.shortfall === 0"
                    :aria-label="`${t('restocking.table.quantity')} ${line.item_sku}`"
                    @input="setQuantity(line, $event.target.value)"
                  >
                </td>
                <td class="col-num"><strong>{{ formatMoney(line.lineTotal) }}</strong></td>
                <td class="col-lead">{{ t('orders.leadTimeDays', { days: line.lead_time_days }) }}</td>
                <td class="col-supplier">{{ line.supplier }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="order-footer">
          <div class="order-footer-summary">
            <span class="order-footer-label">{{ t('restocking.allocated') }}</span>
            <span :class="['order-footer-total', { 'is-over': overBudget }]">
              {{ formatMoney(allocated) }} / {{ formatMoney(budget) }}
            </span>
            <span v-if="validationMessage" class="order-footer-warning">{{ validationMessage }}</span>
          </div>
          <button
            type="button"
            class="place-order-button"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submitError" class="submit-error">{{ submitError }}</div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const submitting = ref(false)
    const submitError = ref(null)
    const placedOrder = ref(null)

    const forecasts = ref([])
    const budget = ref(0)
    // sku -> user-entered quantity. Absent means "use the recommendation".
    const overrides = ref({})
    // Mirrors what is shown in each number input, kept in sync with the computed lines.
    const quantityInputs = ref({})

    const shortfallOf = (forecast) => {
      return Math.max(0, forecast.forecasted_demand - forecast.current_demand)
    }

    // Cost of covering every forecast shortfall in full - the point past which
    // more budget buys nothing, so it caps the slider.
    const maxBudget = computed(() => {
      const fullCoverage = forecasts.value.reduce(
        (sum, f) => sum + shortfallOf(f) * f.unit_cost,
        0
      )
      if (fullCoverage <= 0) return BUDGET_STEP
      return Math.ceil(fullCoverage / BUDGET_STEP) * BUDGET_STEP
    })

    // Greedy allocation: largest forecast shortfall first, fill each line
    // completely, then partially fill whatever the remaining budget affords.
    const recommended = computed(() => {
      const ranked = [...forecasts.value].sort((a, b) => {
        const gap = shortfallOf(b) - shortfallOf(a)
        return gap !== 0 ? gap : a.item_sku.localeCompare(b.item_sku)
      })

      let remainingBudget = budget.value
      return ranked.map((forecast) => {
        const shortfall = shortfallOf(forecast)
        let quantity = 0

        if (shortfall > 0 && forecast.unit_cost > 0 && remainingBudget > 0) {
          const affordable = Math.floor(remainingBudget / forecast.unit_cost)
          quantity = Math.min(shortfall, affordable)
          remainingBudget -= quantity * forecast.unit_cost
        }

        return { ...forecast, shortfall, recommendedQuantity: quantity }
      })
    })

    const lines = computed(() => {
      return recommended.value.map((item) => {
        const override = overrides.value[item.item_sku]
        const quantity = override === undefined ? item.recommendedQuantity : override
        return {
          ...item,
          quantity,
          included: quantity > 0,
          lineTotal: round2(quantity * item.unit_cost)
        }
      })
    })

    const selectedLines = computed(() => lines.value.filter((line) => line.quantity > 0))

    const allocated = computed(() => {
      return round2(selectedLines.value.reduce((sum, line) => sum + line.lineTotal, 0))
    })

    const remaining = computed(() => round2(budget.value - allocated.value))
    const overBudget = computed(() => allocated.value > budget.value)

    const longestLeadTime = computed(() => {
      if (!selectedLines.value.length) return '—'
      const days = Math.max(...selectedLines.value.map((line) => line.lead_time_days))
      return t('orders.leadTimeDays', { days })
    })

    const hasOverrides = computed(() => Object.keys(overrides.value).length > 0)

    const validationMessage = computed(() => {
      if (overBudget.value) return t('restocking.exceedsBudget')
      if (!selectedLines.value.length) return t('restocking.nothingSelected')
      return null
    })

    const canPlaceOrder = computed(() => {
      return !submitting.value && selectedLines.value.length > 0 && !overBudget.value
    })

    // Moving the slider re-derives the whole recommendation, so manual edits go with it.
    watch(budget, () => {
      overrides.value = {}
    })

    // Keep the number inputs showing whatever the current lines say.
    watch(lines, (newLines) => {
      const next = {}
      newLines.forEach((line) => {
        next[line.item_sku] = line.quantity
      })
      quantityInputs.value = next
    }, { immediate: true })

    const setQuantity = (line, rawValue) => {
      const parsed = Number.parseInt(rawValue, 10)
      const safe = Number.isNaN(parsed) ? 0 : parsed
      overrides.value = {
        ...overrides.value,
        [line.item_sku]: Math.min(Math.max(safe, 0), line.shortfall)
      }
    }

    // Re-including a row funds what the leftover budget can actually cover, so
    // ticking a box can't silently push the whole order over budget. At least one
    // unit goes in, so the click always has a visible effect.
    const toggleLine = (line) => {
      if (line.included) {
        overrides.value = { ...overrides.value, [line.item_sku]: 0 }
        return
      }

      let nextQuantity = line.recommendedQuantity
      if (nextQuantity <= 0) {
        const affordable = line.unit_cost > 0
          ? Math.floor(Math.max(remaining.value, 0) / line.unit_cost)
          : line.shortfall
        nextQuantity = Math.max(1, Math.min(affordable, line.shortfall))
      }

      overrides.value = {
        ...overrides.value,
        [line.item_sku]: Math.min(nextQuantity, line.shortfall)
      }
    }

    const resetOverrides = () => {
      overrides.value = {}
    }

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return

      try {
        submitting.value = true
        submitError.value = null

        const payload = {
          budget: budget.value,
          items: selectedLines.value.map((line) => ({
            sku: line.item_sku,
            name: line.item_name,
            quantity: line.quantity,
            unit_price: line.unit_cost,
            lead_time_days: line.lead_time_days,
            supplier: line.supplier
          }))
        }

        placedOrder.value = await api.createRestockOrder(payload)
        overrides.value = {}
      } catch (err) {
        const detail = err.response?.data?.detail
        submitError.value = `${t('restocking.submitFailed')}: ${detail || err.message}`
      } finally {
        submitting.value = false
      }
    }

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
        // Open on a budget that funds part of the list, so the slider has somewhere to go.
        budget.value = Math.round(maxBudget.value / 2 / BUDGET_STEP) * BUDGET_STEP
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const formatMoney = (amount) => formatCurrency(amount, currentCurrency.value)

    const formatMoneyPrecise = (amount) => {
      return formatCurrencyWithDecimals(amount, currentCurrency.value, 2)
    }

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (Number.isNaN(date.getTime())) return '—'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    onMounted(loadForecasts)

    return {
      t,
      loading,
      error,
      submitting,
      submitError,
      placedOrder,
      budget,
      budgetStep: BUDGET_STEP,
      maxBudget,
      lines,
      quantityInputs,
      selectedLines,
      allocated,
      remaining,
      overBudget,
      longestLeadTime,
      hasOverrides,
      validationMessage,
      canPlaceOrder,
      setQuantity,
      toggleLine,
      resetOverrides,
      placeOrder,
      formatMoney,
      formatMoneyPrecise,
      formatDate,
      translateProductName
    }
  }
}

function round2(value) {
  return Math.round((value + Number.EPSILON) * 100) / 100
}
</script>

<style scoped>
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* Submitted-order confirmation */
.submit-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-left: 3px solid #16a34a;
  border-radius: 8px;
  padding: 0.875rem 1.125rem;
  margin-bottom: 1.5rem;
}

.submit-banner-text {
  font-size: 0.875rem;
  color: #14532d;
  font-weight: 500;
}

.submit-banner-link {
  font-size: 0.875rem;
  font-weight: 600;
  color: #16a34a;
  text-decoration: none;
  white-space: nowrap;
}

.submit-banner-link:hover {
  text-decoration: underline;
}

/* Budget slider */
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-amount {
  font-size: 1.5rem;
  font-weight: 650;
  color: #0f172a;
  font-variant-numeric: tabular-nums;
}

.budget-body {
  padding-top: 0.25rem;
}

.budget-slider {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 6px;
  border-radius: 3px;
  background: #e2e8f0;
  outline: none;
  cursor: pointer;
}

.budget-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #0f172a;
  border: 2px solid #ffffff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.3);
  cursor: pointer;
}

.budget-slider::-moz-range-thumb {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #0f172a;
  border: 2px solid #ffffff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.3);
  cursor: pointer;
}

.budget-slider:focus-visible {
  box-shadow: 0 0 0 3px rgba(15, 23, 42, 0.15);
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #64748b;
  font-variant-numeric: tabular-nums;
}

.budget-help {
  margin: 0.75rem 0 0;
  font-size: 0.813rem;
  color: #64748b;
}

/* Recommendations table */
.card-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.813rem;
  color: #64748b;
  font-weight: 400;
}

.link-button {
  background: none;
  border: none;
  padding: 0;
  font-size: 0.813rem;
  font-weight: 500;
  color: #3b82f6;
  cursor: pointer;
}

.link-button:hover {
  text-decoration: underline;
}

.restock-table {
  table-layout: fixed;
  width: 100%;
}

.col-include { width: 44px; }
.col-sku { width: 100px; }
.col-name { width: auto; }
.col-trend { width: 110px; }
.col-num { width: 110px; text-align: right; }
.col-qty { width: 110px; }
.col-lead { width: 100px; }
.col-supplier { width: 180px; }

.restock-table td.col-num,
.restock-table th.col-num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.row-excluded {
  color: #94a3b8;
}

.row-excluded strong {
  color: #94a3b8;
  font-weight: 500;
}

.qty-input {
  width: 84px;
  padding: 0.375rem 0.5rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.875rem;
  font-family: inherit;
  color: #0f172a;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.qty-input:focus {
  outline: none;
  border-color: #0f172a;
  box-shadow: 0 0 0 3px rgba(15, 23, 42, 0.08);
}

.qty-input:disabled {
  background: #f8fafc;
  color: #94a3b8;
  cursor: not-allowed;
}

input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: #0f172a;
  cursor: pointer;
}

input[type="checkbox"]:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

/* Order footer */
.order-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  padding-top: 1.25rem;
  margin-top: 1.25rem;
  border-top: 1px solid #e2e8f0;
}

.order-footer-summary {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.order-footer-label {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #64748b;
  font-weight: 600;
}

.order-footer-total {
  font-size: 1.125rem;
  font-weight: 650;
  color: #0f172a;
  font-variant-numeric: tabular-nums;
}

.order-footer-total.is-over {
  color: #dc2626;
}

.order-footer-warning {
  font-size: 0.813rem;
  color: #b45309;
}

.place-order-button {
  padding: 0.625rem 1.5rem;
  background: #0f172a;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  font-size: 0.875rem;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  transition: background 0.15s;
}

.place-order-button:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-button:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.submit-error {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  font-size: 0.875rem;
  color: #b91c1c;
}
</style>

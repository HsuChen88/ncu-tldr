<script setup lang="ts">
import type { MaintenanceMode, MaintenanceSettings } from '@/api/admin'
import { onMounted, ref } from 'vue'
import { getMaintenanceSettings, updateMaintenanceSettings } from '@/api/admin'

const mode = ref<MaintenanceMode>('off')
const startsAt = ref('')
const endsAt = ref('')
const settings = ref<MaintenanceSettings | null>(null)
const isSaving = ref(false)
const error = ref('')
const success = ref('')

function toLocalInput(value: string | null): string {
  if (!value)
    return ''
  const date = new Date(value)
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}

function syncForm(value: MaintenanceSettings): void {
  settings.value = value
  mode.value = value.mode
  startsAt.value = toLocalInput(value.startsAt)
  endsAt.value = toLocalInput(value.endsAt)
}

async function load(): Promise<void> {
  try {
    syncForm(await getMaintenanceSettings())
  }
  catch {
    error.value = '無法讀取維護設定。'
  }
}

async function save(): Promise<void> {
  error.value = ''
  success.value = ''
  if (mode.value === 'scheduled') {
    const start = new Date(startsAt.value)
    const end = new Date(endsAt.value)
    if (!startsAt.value || !endsAt.value || !Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime()) || start >= end) {
      error.value = '請填寫有效的排程起迄時間，結束時間須晚於開始時間。'
      return
    }
  }

  isSaving.value = true
  try {
    syncForm(await updateMaintenanceSettings({
      mode: mode.value,
      startsAt: mode.value === 'scheduled' ? new Date(startsAt.value).toISOString() : null,
      endsAt: mode.value === 'scheduled' ? new Date(endsAt.value).toISOString() : null,
    }))
    success.value = '維護設定已儲存。'
  }
  catch {
    error.value = '無法儲存維護設定。'
  }
  finally {
    isSaving.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="maintenance-panel" aria-label="系統維護設定">
    <div class="maintenance-panel__heading">
      <h2>系統維護</h2>
      <span v-if="settings" class="maintenance-panel__state">{{ settings.active ? '維護中' : '正常運作' }}</span>
    </div>
    <p class="maintenance-panel__hint">
      維護期間一般使用者無法使用 API；管理員仍可登入與操作後台。
    </p>
    <form class="maintenance-panel__form" @submit.prevent="save">
      <label><input v-model="mode" type="radio" value="off"> 關閉</label>
      <label><input v-model="mode" type="radio" value="manual"> 手動啟用</label>
      <label><input v-model="mode" type="radio" value="scheduled"> 排程</label>
      <div v-if="mode === 'scheduled'" class="maintenance-panel__schedule">
        <label>開始時間 <input v-model="startsAt" type="datetime-local" required></label>
        <label>結束時間 <input v-model="endsAt" type="datetime-local" required></label>
        <span class="maintenance-panel__hint">依目前裝置時區輸入。</span>
      </div>
      <button type="submit" :disabled="isSaving">
        {{ isSaving ? '儲存中...' : '儲存設定' }}
      </button>
    </form>
    <p v-if="error" role="alert" class="maintenance-panel__error">
      {{ error }}
    </p>
    <p v-if="success" role="status" class="maintenance-panel__success">
      {{ success }}
    </p>
  </section>
</template>

<style scoped>
.maintenance-panel {
  margin-bottom: var(--spacing-lg);
  padding: var(--spacing-lg);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
}

.maintenance-panel__heading,
.maintenance-panel__form,
.maintenance-panel__schedule {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--spacing-md);
}

.maintenance-panel__heading h2 {
  font-size: var(--font-size-lg);
}

.maintenance-panel__state,
.maintenance-panel__hint {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.maintenance-panel__hint {
  margin: var(--spacing-xs) 0 var(--spacing-md);
}

.maintenance-panel__form label {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-xs);
}

.maintenance-panel__schedule {
  flex-basis: 100%;
}

.maintenance-panel__schedule input {
  padding: var(--spacing-xs) var(--spacing-sm);
  border: 1px solid var(--color-text-muted);
  border-radius: var(--radius-sm);
}

.maintenance-panel__form button {
  padding: var(--spacing-sm) var(--spacing-lg);
  border-radius: var(--radius-full);
  background: var(--color-accent-primary);
  color: white;
}

.maintenance-panel__form button:disabled {
  opacity: 0.5;
}

.maintenance-panel__error {
  color: var(--color-error);
}

.maintenance-panel__success {
  color: var(--color-text-secondary);
}
</style>

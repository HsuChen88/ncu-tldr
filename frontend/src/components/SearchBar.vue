<script setup lang="ts">
import { ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  initialQuery?: string
  placeholder?: string
}>(), { placeholder: '搜尋課程、教師、關鍵字...' })

const emit = defineEmits<{
  search: [query: string]
}>()
const searchQuery = ref(props.initialQuery ?? '')
const isFocused = ref(false)

// The owner of the query (route or store) may reset it, e.g. when switching board.
watch(() => props.initialQuery, value => searchQuery.value = value ?? '')

function handleSearch() {
  emit('search', searchQuery.value.trim())
}

function handleClear() {
  searchQuery.value = ''
  emit('search', '')
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter') {
    handleSearch()
  }
}
</script>

<template>
  <div class="search-bar" :class="{ 'search-bar--focused': isFocused }">
    <div class="search-bar__icon">
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <circle cx="11" cy="11" r="8" />
        <path d="m21 21-4.3-4.3" />
      </svg>
    </div>
    <input
      v-model="searchQuery"
      type="text"
      class="search-bar__input"
      :placeholder="props.placeholder"
      @focus="isFocused = true"
      @blur="isFocused = false"
      @keydown="handleKeydown"
    >
    <button
      v-if="searchQuery"
      type="button"
      class="search-bar__clear"
      aria-label="清除搜尋內容"
      @click="handleClear"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <path d="M18 6 6 18" />
        <path d="m6 6 12 12" />
      </svg>
    </button>
    <button
      type="button"
      class="search-bar__submit"
      aria-label="執行搜尋"
      @click="handleSearch"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <circle cx="11" cy="11" r="8" />
        <path d="m21 21-4.3-4.3" />
      </svg>
    </button>
  </div>
</template>

<style scoped>
.search-bar {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-md) var(--spacing-lg);
  background: var(--color-surface);
  border-radius: var(--radius-full);
  box-shadow: var(--shadow-sm), inset 0 1px 2px rgba(0, 0, 0, 0.03);
  border: 1px solid transparent;
  transition: all var(--transition-normal);
  max-width: 600px;
  width: 100%;
}

.search-bar--focused {
  border-color: var(--color-accent-primary);
  box-shadow: var(--shadow-md), 0 0 0 3px var(--search-bar-focus-ring, rgba(127, 169, 184, 0.15));
}

.search-bar__icon {
  flex-shrink: 0;
  color: var(--color-text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast);
}

.search-bar--focused .search-bar__icon {
  color: var(--color-accent-primary);
}

.search-bar__input {
  flex: 1;
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  min-width: 0;
}

.search-bar__input::placeholder {
  color: var(--color-text-muted);
}

.search-bar__clear {
  flex-shrink: 0;
  padding: var(--spacing-xs);
  color: var(--color-text-muted);
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--transition-fast);
}

.search-bar__clear:hover {
  color: var(--color-text-primary);
  background: var(--color-background-alt);
}

.search-bar__submit {
  flex-shrink: 0;
  padding: var(--spacing-xs) var(--spacing-sm);
  color: var(--color-surface);
  background: var(--color-accent-primary);
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--transition-fast);
}

.search-bar__submit:hover {
  background: var(--color-accent-secondary);
}
</style>

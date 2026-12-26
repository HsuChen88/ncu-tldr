import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import AdminConsoleView from '../AdminConsoleView.vue'

vi.mock('@/components/admin/ModerationOverviewPanel.vue', () => ({
  default: {
    name: 'ModerationOverviewPanel',
    emits: ['open'],
    template: '<div data-panel="overview"><button data-link @click="$emit(\'open\', \'reviews\', \'collapsed\')">go</button></div>',
  },
}))
vi.mock('@/components/admin/ReviewModerationPanel.vue', () => ({
  default: { name: 'ReviewModerationPanel', props: ['status'], emits: ['update:status'], template: '<div data-panel="reviews">{{ status }}</div>' },
}))
vi.mock('@/components/admin/CreditSuggestionsPanel.vue', () => ({
  default: { name: 'CreditSuggestionsPanel', props: ['status'], template: '<div data-panel="credits">{{ status }}</div>' },
}))
vi.mock('@/components/admin/ErrorReportsPanel.vue', () => ({
  default: { name: 'ErrorReportsPanel', template: '<div data-panel="errors" />' },
}))
vi.mock('@/components/admin/MaintenancePanel.vue', () => ({
  default: { name: 'MaintenancePanel', template: '<div data-panel="maintenance" />' },
}))

async function mountAt(url: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/admin-console', name: 'admin-console', component: AdminConsoleView }],
  })
  await router.push(url)
  await router.isReady()
  const wrapper = mount(AdminConsoleView, { global: { plugins: [router] } })
  return { wrapper, router }
}

describe('adminConsoleView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('defaults to the overview tab', async () => {
    const { wrapper } = await mountAt('/admin-console')
    expect(wrapper.find('[data-panel="overview"]').exists()).toBe(true)
    const selected = wrapper.findAll('[role="tab"]').filter(t => t.attributes('aria-selected') === 'true')
    expect(selected.map(t => t.text())).toEqual(['總覽'])
  })

  it('falls back to overview for an unknown tab', async () => {
    const { wrapper } = await mountAt('/admin-console?tab=nope')
    expect(wrapper.find('[data-panel="overview"]').exists()).toBe(true)
  })

  it.each([
    ['reviews', 'reviews'],
    ['credits', 'credits'],
    ['errors', 'errors'],
    ['maintenance', 'maintenance'],
  ])('renders the %s tab from the query', async (tab, panel) => {
    const { wrapper } = await mountAt(`/admin-console?tab=${tab}`)
    expect(wrapper.find(`[data-panel="${panel}"]`).exists()).toBe(true)
    expect(wrapper.find('[data-panel="overview"]').exists()).toBe(false)
  })

  it('switches tabs and writes the query', async () => {
    const { wrapper, router } = await mountAt('/admin-console')
    await wrapper.findAll('[role="tab"]').find(t => t.text() === '錯誤回報')!.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query.tab).toBe('errors')
    expect(wrapper.find('[data-panel="errors"]').exists()).toBe(true)

    await wrapper.findAll('[role="tab"]').find(t => t.text() === '總覽')!.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.tab).toBeUndefined()
    expect(wrapper.find('[data-panel="overview"]').exists()).toBe(true)
  })

  it('opens the reviews tab with a filter from an overview card', async () => {
    const { wrapper, router } = await mountAt('/admin-console')
    await wrapper.get('[data-link]').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ tab: 'reviews', status: 'collapsed' })
    expect(wrapper.get('[data-panel="reviews"]').text()).toBe('collapsed')
  })

  it('uses per-tab default and ignores invalid status values', async () => {
    const reviews = await mountAt('/admin-console?tab=reviews&status=bogus')
    expect(reviews.wrapper.get('[data-panel="reviews"]').text()).toBe('needs_review')
    const credits = await mountAt('/admin-console?tab=credits')
    expect(credits.wrapper.get('[data-panel="credits"]').text()).toBe('suggested')
  })

  it('moves between tabs with arrow keys', async () => {
    const { wrapper, router } = await mountAt('/admin-console')
    await wrapper.findAll('[role="tab"]')[0]!.trigger('keydown', { key: 'ArrowRight' })
    await flushPromises()
    expect(router.currentRoute.value.query.tab).toBe('reviews')
  })
})

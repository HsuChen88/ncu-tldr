import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import NavBar from '../NavBar.vue'

const { replace } = vi.hoisted(() => ({ replace: vi.fn() }))

vi.mock('@/api/client', () => ({
  getDataSourceLabel: vi.fn(() => 'Mock'),
}))

vi.mock('@/api/auth', () => ({
  logoutApi: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('vue-router', () => ({
  RouterLink: {
    name: 'RouterLink',
    template: '<a><slot /></a>',
  },
  useRoute: () => ({ name: 'home' }),
  useRouter: () => ({ replace }),
}))

describe('navBar', () => {
  function mountNavBar() {
    return mount(NavBar, {
      global: {
        plugins: [createPinia()],
      },
    })
  }

  it('renders brand title', () => {
    const wrapper = mountNavBar()
    expect(wrapper.text()).toContain('NCU TLDR')
  })

  it('renders navigation links', () => {
    const wrapper = mountNavBar()
    expect(wrapper.text()).toContain('首頁')
    expect(wrapper.text()).toContain('我的評價')
    expect(wrapper.text()).toContain('積分商城')
    expect(wrapper.text()).toContain('關於我們')
  })

  it('renders login and register buttons', () => {
    const wrapper = mountNavBar()
    expect(wrapper.text()).toContain('登入')
    expect(wrapper.text()).toContain('註冊')
  })

  it('prompts guests for forum and personal reviews without navigating', async () => {
    const pinia = createPinia()
    const wrapper = mount(NavBar, { global: { plugins: [pinia] } })
    const buttons = wrapper.findAll('.navbar__links button')
    expect(buttons.map(button => button.text())).toContain('發文區')
    expect(buttons.map(button => button.text())).toContain('我的評價')
    await buttons.find(button => button.text() === '發文區')?.trigger('click')
    expect(useLoginPromptStore(pinia).visible).toBe(true)
  })

  it('returns to the public home page after confirming logout', async () => {
    replace.mockClear()
    const pinia = createPinia()
    const authStore = useAuthStore(pinia)
    authStore.user = {
      id: 'test-user',
      email: 'test@example.invalid',
      displayName: 'Test',
      isActive: true,
      isAdmin: false,
      emailVerified: true,
    }
    const wrapper = mount(NavBar, { global: { plugins: [pinia] }, attachTo: document.body })

    await wrapper.get('.navbar__actions button').trigger('click')
    const confirmButton = document.body.querySelector('.cd-btn--confirm') as HTMLButtonElement
    confirmButton.click()
    await flushPromises()

    expect(authStore.isLoggedIn).toBe(false)
    expect(replace).toHaveBeenCalledExactlyOnceWith({ name: 'home' })
    wrapper.unmount()
  })

  it('applies scrolled class when scrolled', async () => {
    const wrapper = mountNavBar()

    Object.defineProperty(window, 'scrollY', { value: 50, writable: true })
    window.dispatchEvent(new Event('scroll'))

    await new Promise(resolve => setTimeout(resolve, 100))
    expect(wrapper.find('.navbar').classes()).toContain('navbar--scrolled')
  })

  it('does not apply scrolled class when not scrolled', () => {
    const wrapper = mountNavBar()
    expect(wrapper.find('.navbar').classes()).not.toContain('navbar--scrolled')
  })

  it('renders RouterLink to home', () => {
    const wrapper = mountNavBar()
    const brandLink = wrapper.find('.navbar__brand')
    expect(brandLink.exists()).toBe(true)
  })
})

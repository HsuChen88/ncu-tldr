import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { ApiError, NETWORK_ERROR_STATUS } from '@/api/client'
import LoginView from '../LoginView.vue'

const { loginMock } = vi.hoisted(() => ({
  loginMock: vi.fn(),
}))

vi.mock('@/api/auth', async importOriginal => ({
  ...await importOriginal<typeof import('@/api/auth')>(),
  login: loginMock,
}))

describe('loginView', () => {
  beforeEach(() => {
    loginMock.mockReset()
  })

  async function mountView() {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'home', component: { template: '<div />' } },
        { path: '/login', name: 'login', component: LoginView },
        { path: '/register', name: 'register', component: { template: '<div />' } },
      ],
    })
    await router.push('/login')
    await router.isReady()

    return mount(LoginView, {
      attachTo: document.body,
      global: { plugins: [router, createPinia()] },
    })
  }

  async function submitCredentials(wrapper: ReturnType<typeof mount>) {
    await wrapper.get('#login-email').setValue('demo@cc.ncu.edu.tw')
    await wrapper.get('#login-password').setValue('password123')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
  }

  it('shows an actionable inline message when credentials are rejected', async () => {
    loginMock.mockRejectedValueOnce(new ApiError('Invalid email or password', 401))
    const wrapper = await mountView()

    await submitCredentials(wrapper)

    const alert = wrapper.get('[role="alert"]')
    expect(alert.text()).toContain('帳號或密碼不正確')
    expect(alert.text()).toContain('請重新確認學校信箱與密碼')
    expect(alert.get('a').attributes('href')).toBe('/register')
    expect(document.activeElement).toBe(alert.element)

    wrapper.unmount()
  })

  it('clears a stale login error after the user edits their credentials', async () => {
    loginMock.mockRejectedValueOnce(new ApiError('Invalid email or password', 401))
    const wrapper = await mountView()
    await submitCredentials(wrapper)

    await wrapper.get('#login-password').setValue('different-password')

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it.each([
    [NETWORK_ERROR_STATUS, '無法連線', '請檢查網路連線'],
    [422, '輸入資料有誤', '請確認信箱格式與密碼內容'],
    [429, '嘗試次數過多', '請稍等幾分鐘後再試'],
    [500, '目前無法登入', '服務暫時發生問題'],
  ])('explains login failure status %i without exposing technical details', async (status, title, guidance) => {
    loginMock.mockRejectedValueOnce(new ApiError('Sensitive backend detail', status))
    const wrapper = await mountView()

    await submitCredentials(wrapper)

    const alert = wrapper.get('[role="alert"]')
    expect(alert.text()).toContain(title)
    expect(alert.text()).toContain(guidance)
    expect(alert.text()).not.toContain('Sensitive backend detail')
    wrapper.unmount()
  })

  it('guides an unverified user and lets them return to the login form', async () => {
    loginMock.mockRejectedValueOnce(new ApiError('Email not verified', 403))
    const wrapper = await mountView()
    await submitCredentials(wrapper)

    expect(wrapper.text()).toContain('信箱還沒驗證哦')
    await wrapper.get('.unverified-panel__back').trigger('click')
    expect(wrapper.find('#login-email').exists()).toBe(true)

    wrapper.unmount()
  })
})

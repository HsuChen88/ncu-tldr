import type { Post } from '@/api/posts'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPost, getBoards, getPosts } from '@/api/posts'
import { useAuthStore } from '@/stores/useAuthStore'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import PostBubble from '../PostBubble.vue'
import PostFeed from '../PostFeed.vue'
import PostForm from '../PostForm.vue'

const { push } = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/posts', () => ({ getPosts: vi.fn(), getBoards: vi.fn(), createPost: vi.fn() }))
vi.mock('gsap', () => ({
  default: {
    context: () => ({ add: (callback: () => void) => callback(), revert: vi.fn() }),
    to: (_target: unknown, options: { onComplete?: () => void }) => options.onComplete?.(),
    fromTo: (_target: unknown, _from: unknown, options: { onComplete?: () => void }) => options.onComplete?.(),
  },
}))
const posts: Post[] = [1, 2].map(id => ({ id, title: `文章 ${id}`, board: '瞎聊', author: '範例文章', content: '<script>unsafe</script>', is_demo: true, created_at: '2026-09-12T00:00:00Z' }))
const global = { plugins: [createPinia()], stubs: { RouterLink: RouterLinkStub } }

beforeEach(() => {
  // PostBubble 每次動畫前都問一次 prefers-reduced-motion，jsdom 沒有這個 API。
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  global.plugins[0] = createPinia()
  useAuthStore(global.plugins[0]).user = {
    id: 'test-user',
    email: 'test@example.invalid',
    displayName: 'Test',
    isActive: true,
    isAdmin: false,
    emailVerified: true,
  }
  vi.mocked(getPosts).mockResolvedValue(posts)
  vi.mocked(getBoards).mockResolvedValue(['課業討論', '瞎聊'])
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('forum', () => {
  it('prompts guests before opening a post from the home bubble', async () => {
    useAuthStore(global.plugins[0]).user = null
    const wrapper = mount(PostBubble, { global })
    await flushPromises()
    await wrapper.get('.bubble-link').trigger('click')
    expect(useLoginPromptStore(global.plugins[0]).visible).toBe(true)
    expect(wrapper.findComponent(RouterLinkStub).exists()).toBe(false)
    wrapper.unmount()
  })
  it('rotates after six seconds, pauses on hover/focus and clears its timer', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PostBubble, { global })
    await flushPromises()
    expect(wrapper.text()).toContain('文章 1')
    await vi.advanceTimersByTimeAsync(6000)
    expect(wrapper.text()).toContain('文章 2')
    expect(wrapper.findComponent(RouterLinkStub).props('to')).toEqual({ name: 'post-detail', params: { id: 2 } })
    await wrapper.trigger('mouseenter')
    await vi.advanceTimersByTimeAsync(12000)
    expect(wrapper.text()).toContain('文章 2')
    await wrapper.trigger('mouseleave')
    await wrapper.trigger('focusin')
    await vi.advanceTimersByTimeAsync(6000)
    expect(wrapper.text()).toContain('文章 2')
    await wrapper.trigger('focusout')
    await vi.advanceTimersByTimeAsync(6000)
    expect(wrapper.text()).toContain('文章 1')
    wrapper.unmount()
    expect(vi.getTimerCount()).toBe(0)
  })

  it('closes without a playback control and returns on a new home mount', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PostBubble, { global })
    await flushPromises()
    expect(wrapper.text()).not.toContain('播放')
    expect(wrapper.text()).not.toContain('暫停')
    await wrapper.get('[aria-label="關閉發文區文章泡泡"]').trigger('click')
    expect(wrapper.find('[aria-label="發文區文章輪播"]').exists()).toBe(false)
    expect(vi.getTimerCount()).toBe(0)
    wrapper.unmount()
    const reopened = mount(PostBubble, { global })
    await flushPromises()
    expect(reopened.find('[aria-label="發文區文章輪播"]').exists()).toBe(true)
    reopened.unmount()
  })

  it('keeps a bubble visible when empty or failed and retries', async () => {
    vi.mocked(getPosts).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce([])
    const wrapper = mount(PostBubble, { global })
    await flushPromises()
    expect(wrapper.text()).toContain('文章暫時無法載入')
    await wrapper.get('.bubble-state button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('來分享第一篇文章')
    wrapper.unmount()
  })

  it('filters the feed by board and renders user content as text', async () => {
    const wrapper = mount(PostFeed, { props: { board: '' }, global })
    await flushPromises()
    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.text()).toContain('<script>unsafe</script>')
    await wrapper.setProps({ board: '瞎聊' })
    await flushPromises()
    expect(getPosts).toHaveBeenLastCalledWith('瞎聊', 0, 21, '')
    wrapper.unmount()
  })

  it('searches the feed by keyword and reports an empty result', async () => {
    const wrapper = mount(PostFeed, { props: { board: '瞎聊', keyword: '' }, global })
    await flushPromises()
    vi.mocked(getPosts).mockResolvedValueOnce([])
    await wrapper.setProps({ keyword: '宵夜' })
    await flushPromises()
    expect(getPosts).toHaveBeenLastCalledWith('瞎聊', 0, 21, '宵夜')
    expect(wrapper.text()).toContain('「宵夜」的搜尋結果')
    expect(wrapper.text()).toContain('找不到符合的文章')
    wrapper.unmount()
  })

  it('preserves a failed draft and navigates after a successful retry', async () => {
    vi.mocked(createPost).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(posts[0]!)
    const wrapper = mount(PostForm, { global })
    await flushPromises()
    await wrapper.get('input').setValue(' 我的分享 ')
    await wrapper.get('textarea').setValue('文章內容')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('input').element.value).toBe(' 我的分享 ')
    expect(wrapper.get('[role="alert"]').text()).toContain('內容已保留')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(createPost).toHaveBeenLastCalledWith({ board: '課業討論', title: '我的分享', content: '文章內容' })
    expect(push).toHaveBeenCalledWith({ name: 'post-detail', params: { id: 1 } })
    wrapper.unmount()
  })
})

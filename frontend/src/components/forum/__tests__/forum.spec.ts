import type { Post } from '@/api/posts'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPost, getBoards, getPosts } from '@/api/posts'
import { useAuthStore } from '@/stores/useAuthStore'
import PostFeed from '../PostFeed.vue'
import PostForm from '../PostForm.vue'

const { push } = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/posts', () => ({ getPosts: vi.fn(), getBoards: vi.fn(), createPost: vi.fn() }))
const posts: Post[] = [1, 2].map(id => ({ id, title: `文章 ${id}`, board: '瞎聊', author: '範例文章', content: '<script>unsafe</script>', is_demo: true, created_at: '2026-09-12T00:00:00Z' }))
const global = { plugins: [createPinia()], stubs: { RouterLink: RouterLinkStub } }

beforeEach(() => {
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
  vi.clearAllMocks()
})

describe('forum', () => {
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

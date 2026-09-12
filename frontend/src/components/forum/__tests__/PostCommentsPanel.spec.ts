import type { CourseComment } from '@/types'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPostComment, getPostComments, reactToPostComment } from '@/api/postComments'
import { useAuthStore } from '@/stores/useAuthStore'
import PostCommentsPanel from '../PostCommentsPanel.vue'

vi.mock('@/api/postComments', () => ({
  getPostComments: vi.fn(),
  createPostComment: vi.fn(),
  deletePostComment: vi.fn(),
  reactToPostComment: vi.fn(),
}))

const root: CourseComment = {
  id: 10,
  user: '同學',
  title: '',
  content: '<script>純文字留言</script>',
  date: '2026-09-12T00:00:00Z',
  likes: 0,
  dislikes: 0,
  canDelete: true,
}

function setup(loggedIn: boolean) {
  const pinia = createPinia()
  const auth = useAuthStore(pinia)
  if (loggedIn) {
    auth.user = {
      id: 'test-user',
      email: 'synthetic@example.invalid',
      displayName: '同學',
      isActive: true,
      isAdmin: false,
      emailVerified: true,
    }
  }
  return mount(PostCommentsPanel, {
    props: { postId: 3 },
    global: { plugins: [pinia], stubs: { RouterLink: RouterLinkStub }, mocks: { $route: { fullPath: '/posts/3' } } },
  })
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(getPostComments).mockResolvedValue([root])
  vi.mocked(reactToPostComment).mockResolvedValue({ likes: 1, dislikes: 0, userReaction: 'like' })
})

describe('post comments', () => {
  it('lets guests read comments but shows login before interacting', async () => {
    const wrapper = setup(false)
    await flushPromises()
    expect(wrapper.text()).toContain('<script>純文字留言</script>')
    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.find('.comments__input-row').exists()).toBe(false)
    expect(wrapper.find('[aria-label="按讚"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('登入')
    wrapper.unmount()
  })

  it('submits a comment and reply to the current article, then refreshes the list', async () => {
    const wrapper = setup(true)
    await flushPromises()
    await wrapper.get('.comments__input-row input').setValue('我的想法')
    await wrapper.get('.comments__input-row button').trigger('click')
    await flushPromises()
    expect(createPostComment).toHaveBeenCalledWith(3, { content: '我的想法' })
    expect(getPostComments).toHaveBeenCalledTimes(2)

    await wrapper.get('[aria-label="回覆"]').trigger('click')
    await wrapper.get('.comments__reply-form input').setValue('補充')
    await wrapper.get('.comments__reply-form .comments__submit-btn').trigger('click')
    await flushPromises()
    expect(createPostComment).toHaveBeenLastCalledWith(3, { parentId: 10, content: '補充' })

    await wrapper.get('[aria-label="按讚"]').trigger('click')
    await flushPromises()
    expect(reactToPostComment).toHaveBeenCalledWith(3, 10, 'like')
    wrapper.unmount()
  })
})

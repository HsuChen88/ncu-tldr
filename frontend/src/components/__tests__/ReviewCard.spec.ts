import type { CourseComment } from '@/types'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import ReviewCard from '../ReviewCard.vue'

const mockReactToReview = vi.hoisted(() => vi.fn())

vi.mock('@/api/likes', () => ({
  reactToReview: mockReactToReview,
}))

const mockReview: CourseComment = {
  id: 1,
  user: '匿名用戶',
  title: '很棒的課程',
  content: '收穫滿滿，老師講解清晰',
  date: '2024-03-15',
  likes: 5,
  dislikes: 1,
  ratings: { gain: 4, highScore: 3, easiness: 3, teacherStyle: 4 },
  weeklyHours: 4,
  textbook: '自編講義',
}

function mountCard(review = mockReview, courseId?: number, showDelete = false) {
  return mount(ReviewCard, { props: { review, courseId, showDelete } })
}

describe('reviewCard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    mockReactToReview.mockClear()
    mockReactToReview.mockResolvedValue({ likes: 6, dislikes: 1, userReaction: 'like' })
  })

  it('prompts guests without sending votes or changing counts', async () => {
    const wrapper = mount(ReviewCard, {
      props: { review: mockReview, courseId: 1, canReact: false },
    })
    await wrapper.get('[aria-label="按讚"]').trigger('click')
    expect(useLoginPromptStore().visible).toBe(true)
    expect(mockReactToReview).not.toHaveBeenCalled()
    expect(wrapper.get('[aria-label="按讚"]').text()).toContain('5')
    await wrapper.get('[aria-label="倒讚"]').trigger('click')
    expect(mockReactToReview).not.toHaveBeenCalled()
  })

  it('renders review title', () => {
    const wrapper = mountCard()
    expect(wrapper.text()).toContain('很棒的課程')
  })

  it('renders formatted date', () => {
    const wrapper = mountCard()
    expect(wrapper.text()).toContain('2024/03/15')
  })

  it('renders review content', () => {
    const wrapper = mountCard()
    expect(wrapper.text()).toContain('收穫滿滿')
  })

  it('renders rating badges when ratings have non-zero values', () => {
    const wrapper = mountCard()
    const badges = wrapper.findAll('.rc__rating-badge')
    expect(badges.length).toBeGreaterThan(0)
    expect(wrapper.text()).toContain('收穫')
  })

  it('does not render rating badges when all ratings are 0', () => {
    const zeroRatings: CourseComment = {
      ...mockReview,
      ratings: { gain: 0, highScore: 0, easiness: 0, teacherStyle: 0 },
    }
    const wrapper = mountCard(zeroRatings)
    expect(wrapper.find('.rc__ratings').exists()).toBe(false)
  })

  it('shows only the rated fields when a review is partially rated', () => {
    const partial: CourseComment = {
      ...mockReview,
      ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null },
    }
    const wrapper = mountCard(partial)
    const badges = wrapper.findAll('.rc__rating-badge')
    expect(badges).toHaveLength(1)
    expect(badges[0].text()).toContain('收穫')
    expect(wrapper.text()).not.toContain('分數')
  })

  it('does not render rating badges when nothing was rated', () => {
    const unrated: CourseComment = {
      ...mockReview,
      ratings: { gain: null, highScore: null, easiness: null, teacherStyle: null },
    }
    const wrapper = mountCard(unrated)
    expect(wrapper.find('.rc__ratings').exists()).toBe(false)
  })

  it('renders extra info badges (weeklyHours, textbook)', () => {
    const wrapper = mountCard()
    expect(wrapper.text()).toContain('每週 4 小時')
    expect(wrapper.text()).toContain('自編講義')
  })

  it('does not render vote buttons when courseId is not provided', () => {
    const wrapper = mountCard(mockReview, undefined)
    expect(wrapper.find('.rc__vote-btn').exists()).toBe(false)
  })

  it('renders vote buttons when courseId is provided', () => {
    const wrapper = mountCard(mockReview, 1)
    expect(wrapper.findAll('.rc__vote-btn').length).toBe(2)
  })

  it('does not render delete button when showDelete is false', () => {
    const wrapper = mountCard(mockReview, 1, false)
    expect(wrapper.find('.rc__delete-btn').exists()).toBe(false)
  })

  it('renders delete button when showDelete is true', () => {
    const wrapper = mountCard(mockReview, 1, true)
    expect(wrapper.find('.rc__delete-btn').exists()).toBe(true)
  })

  it('emits delete event when delete button is clicked', async () => {
    const wrapper = mountCard(mockReview, 1, true)
    await wrapper.find('.rc__delete-btn').trigger('click')
    expect(wrapper.emitted('delete')?.[0]).toEqual([{ reviewId: 1 }])
  })

  it('does not render extra info when not provided', () => {
    const minimalReview: CourseComment = {
      id: 2,
      user: 'A',
      title: 'B',
      content: 'C',
      date: '2024-01-01',
      likes: 0,
      dislikes: 0,
    }
    const wrapper = mountCard(minimalReview)
    expect(wrapper.find('.rc__extras').exists()).toBe(false)
  })

  it('clicking like button calls reactToReview with like', async () => {
    const wrapper = mountCard(mockReview, 1)
    const [likeBtn] = wrapper.findAll('.rc__vote-btn')
    await likeBtn?.trigger('click')
    await wrapper.vm.$nextTick()
    expect(mockReactToReview).toHaveBeenCalledWith(1, 1, 'like')
  })

  it('clicking dislike button calls reactToReview with dislike', async () => {
    mockReactToReview.mockResolvedValueOnce({ likes: 5, dislikes: 2, userReaction: 'dislike' })
    const wrapper = mountCard(mockReview, 1)
    const [, dislikeBtn] = wrapper.findAll('.rc__vote-btn')
    await dislikeBtn?.trigger('click')
    await wrapper.vm.$nextTick()
    expect(mockReactToReview).toHaveBeenCalledWith(1, 1, 'dislike')
  })

  it('optimistically updates likes before server response', async () => {
    let resolve!: (v: unknown) => void
    mockReactToReview.mockReturnValueOnce(
      new Promise((r) => {
        resolve = r
      }),
    )
    const wrapper = mountCard({ ...mockReview, likes: 5, userReaction: undefined }, 1)
    const [likeBtn] = wrapper.findAll('.rc__vote-btn')
    await likeBtn?.trigger('click')
    expect(wrapper.text()).toContain('6')
    resolve({ likes: 6, dislikes: 1, userReaction: 'like' })
    await wrapper.vm.$nextTick()
  })

  it('rolls back optimistic update on error', async () => {
    mockReactToReview.mockRejectedValueOnce(new Error('network error'))
    const wrapper = mountCard({ ...mockReview, likes: 5, userReaction: undefined }, 1)
    const [likeBtn] = wrapper.findAll('.rc__vote-btn')
    await likeBtn?.trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('5')
  })

  it('toggling same reaction removes it (toggle off)', async () => {
    mockReactToReview.mockResolvedValueOnce({ likes: 5, dislikes: 1, userReaction: null })
    const reviewWithLike: CourseComment = { ...mockReview, likes: 6, userReaction: 'like' }
    const wrapper = mountCard(reviewWithLike, 1)
    const [likeBtn] = wrapper.findAll('.rc__vote-btn')
    await likeBtn?.trigger('click')
    await wrapper.vm.$nextTick()
    expect(mockReactToReview).toHaveBeenCalledWith(1, 1, 'like')
  })

  it('switching from like to dislike adjusts counts', async () => {
    mockReactToReview.mockResolvedValueOnce({ likes: 5, dislikes: 2, userReaction: 'dislike' })
    const reviewWithLike: CourseComment = { ...mockReview, likes: 6, dislikes: 1, userReaction: 'like' }
    const wrapper = mountCard(reviewWithLike, 1)
    const [, dislikeBtn] = wrapper.findAll('.rc__vote-btn')
    await dislikeBtn?.trigger('click')
    await wrapper.vm.$nextTick()
    expect(mockReactToReview).toHaveBeenCalledWith(1, 1, 'dislike')
  })

  it('applies active class to like button when userReaction is like', () => {
    const reviewWithLike: CourseComment = { ...mockReview, userReaction: 'like' }
    const wrapper = mountCard(reviewWithLike, 1)
    const [likeBtn] = wrapper.findAll('.rc__vote-btn')
    expect(likeBtn?.classes()).toContain('rc__vote-btn--active')
  })

  it('applies active class to dislike button when userReaction is dislike', () => {
    const reviewWithDislike: CourseComment = { ...mockReview, userReaction: 'dislike' }
    const wrapper = mountCard(reviewWithDislike, 1)
    const [, dislikeBtn] = wrapper.findAll('.rc__vote-btn')
    expect(dislikeBtn?.classes()).toContain('rc__vote-btn--active')
  })

  it('hides a collapsed review behind a notice until the reader expands it', async () => {
    const wrapper = mountCard({ ...mockReview, isCollapsed: true }, 1)
    expect(wrapper.find('.rc__collapsed-notice').exists()).toBe(true)
    expect(wrapper.text()).not.toContain('收穫滿滿')
    expect(wrapper.find('.rc__ratings').exists()).toBe(false)

    await wrapper.get('.rc__expand-btn').trigger('click')
    expect(wrapper.text()).toContain('收穫滿滿')
    expect(wrapper.get('.rc__expand-btn').attributes('aria-expanded')).toBe('true')

    await wrapper.get('.rc__expand-btn').trigger('click')
    expect(wrapper.text()).not.toContain('收穫滿滿')
  })

  it('shows a normal review without the collapse notice', () => {
    const wrapper = mountCard(mockReview, 1)
    expect(wrapper.find('.rc__collapsed-notice').exists()).toBe(false)
    expect(wrapper.text()).toContain('收穫滿滿')
  })
})

import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import CourseReviewForm from '../CourseReviewForm.vue'

vi.mock('@vueuse/integrations/useFocusTrap', () => ({
  useFocusTrap: () => ({ activate: vi.fn(), deactivate: vi.fn() }),
}))

const mountedForms: Array<ReturnType<typeof mount>> = []

function mountForm() {
  const wrapper = mount(CourseReviewForm, {
    props: { courseName: '測試課程' },
    global: { stubs: { Teleport: true } },
  })
  mountedForms.push(wrapper)
  return wrapper
}

afterEach(() => {
  mountedForms.forEach(wrapper => wrapper.unmount())
  mountedForms.length = 0
})

describe('courseReviewForm', () => {
  it('keeps submit disabled when only the semester is selected', async () => {
    const wrapper = mountForm()
    await wrapper.get('select[aria-label="修課年份"]').setValue('114-1')

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
    expect(wrapper.get('button[type="submit"]').text()).toBe('請至少填寫一項評價內容')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.emitted('submit')).toBeUndefined()
  })

  it('allows a star rating and emits the review', async () => {
    const wrapper = mountForm()
    await wrapper.get('select[aria-label="修課年份"]').setValue('114-1')
    await wrapper.findAll('.star-input__btn')[0]?.trigger('click')
    await nextTick()

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeUndefined()
    await wrapper.get('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]?.[0]).not.toHaveProperty('title')
    expect(wrapper.emitted('submit')?.[0]?.[0]).toMatchObject({
      semester: '114-1',
      ratings: { gain: 1 },
      weeklyHours: null,
    })
  })

  it('counts the slider only after interaction', async () => {
    const wrapper = mountForm()
    await wrapper.get('select[aria-label="修課年份"]').setValue('114-1')
    await wrapper.get('input[type="range"]').trigger('input')
    await nextTick()

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeUndefined()
    await wrapper.get('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]?.[0]).toMatchObject({ weeklyHours: 5 })
  })

  it('does not accept whitespace-only comment or textbook', async () => {
    const wrapper = mountForm()
    await wrapper.get('select[aria-label="修課年份"]').setValue('114-1')
    await wrapper.get('input[placeholder="e.g. 書名 / 自編講義 / 無"]').setValue('  ')
    await wrapper.get('textarea').setValue('\n  ')

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })
})

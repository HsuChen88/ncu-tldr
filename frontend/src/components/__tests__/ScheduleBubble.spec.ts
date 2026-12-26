import type { Course } from '@/types'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import ScheduleBubble from '../ScheduleBubble.vue'

const { push } = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
// 只有在 useSavedCourses() 被呼叫（mount）時才讀 savedRef，此時它已初始化。
const savedRef = ref<Course[]>([])
vi.mock('@/composables/useSavedCourses', () => ({
  useSavedCourses: () => ({ savedCourses: savedRef }),
}))

const POSITION_KEY = 'ncu-tldr:schedule-bubble-position'

const courses: Course[] = [
  { id: 1, name: '演算法', teacher: '王老師', tags: [], time: '一3 / 一4' },
  { id: 2, name: '資料結構', teacher: '李老師', tags: [], time: '一4' },
  { id: 3, name: '專題', teacher: '張老師', tags: [] },
]

function cell(day: string, period: string) {
  const button = [...document.body.querySelectorAll<HTMLButtonElement>('.sd__course')]
    .find(b => b.getAttribute('aria-label')?.startsWith(`週${day} 第${period}節`))
  return button?.closest('.sd__cell') ?? null
}

/** jsdom 的 PointerEvent 不完整，用 MouseEvent 帶座標即可走完拖移流程。 */
async function pointer(el: Element, type: string, clientX: number, clientY: number) {
  el.dispatchEvent(new MouseEvent(type, { clientX, clientY, button: 0, bubbles: true }))
  await flushPromises()
}

beforeEach(() => {
  localStorage.clear()
  savedRef.value = courses
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('scheduleBubble', () => {
  it('shows the saved count and opens the timetable on click', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    const bubble = wrapper.get('.schedule-bubble')
    expect(bubble.text()).toContain('查看課表')
    expect(bubble.text()).toContain('3')
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()

    await bubble.trigger('click')
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    expect(bubble.attributes('aria-expanded')).toBe('true')
    wrapper.unmount()
  })

  it('labels saved slots, marks conflicts, and leaves other cells white', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await wrapper.get('.schedule-bubble').trigger('click')

    expect(cell('一', '3')?.classList.contains('sd__cell--filled')).toBe(true)
    expect(cell('一', '3')?.textContent).toContain('演算法')
    const conflict = cell('一', '4')
    expect(conflict?.classList.contains('sd__cell--conflict')).toBe(true)
    expect(conflict?.textContent).toContain('演算法')
    expect(conflict?.textContent).toContain('資料結構')

    const cells = document.body.querySelectorAll('.sd__cell')
    const plain = [...cells].filter(c => !c.classList.contains('sd__cell--filled') && !c.classList.contains('sd__cell--conflict'))
    expect(cells.length).toBe(14 * 6)
    expect(plain.length).toBe(cells.length - 2)
    expect(document.body.querySelector('.sd__unscheduled')?.textContent).toContain('專題')
    wrapper.unmount()
  })

  it('reflects saved-course changes while open', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await wrapper.get('.schedule-bubble').trigger('click')
    savedRef.value = [courses[1]!]
    await flushPromises()
    expect(cell('一', '3')).toBeNull()
    expect(cell('一', '4')?.classList.contains('sd__cell--filled')).toBe(true)
    wrapper.unmount()
  })

  it('opens a course and closes the dialog', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await wrapper.get('.schedule-bubble').trigger('click')
    document.body.querySelector<HTMLButtonElement>('.sd__unscheduled .sd__course')!.click()
    await flushPromises()
    expect(push).toHaveBeenCalledWith({ name: 'course-detail', params: { id: 3 } })
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    wrapper.unmount()
  })

  it('closes on Escape and shows an empty hint without saved courses', async () => {
    savedRef.value = []
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await wrapper.get('.schedule-bubble').trigger('click')
    expect(document.body.querySelector('.sd__empty')).not.toBeNull()
    document.body.querySelector('.sd__overlay')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    wrapper.unmount()
  })

  it('drags without opening and remembers the position', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    const bubble = wrapper.get('.schedule-bubble')
    await pointer(bubble.element, 'pointerdown', 30, 700)
    await pointer(bubble.element, 'pointermove', 230, 900)
    await pointer(bubble.element, 'pointerup', 230, 900)
    await bubble.trigger('click')

    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    // jsdom 的 rect 為 0，抓取點偏移即 (30, 700)，泡泡左上角跟著指標移到 (200, 200)。
    expect(bubble.attributes('style')).toContain('left: 200px')
    expect(bubble.attributes('style')).toContain('top: 200px')
    expect(JSON.parse(localStorage.getItem(POSITION_KEY)!)).toEqual({ x: 200, y: 200 })

    await bubble.trigger('click')
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    wrapper.unmount()
  })

  it('treats a tiny pointer jitter as a click', async () => {
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    const bubble = wrapper.get('.schedule-bubble')
    await pointer(bubble.element, 'pointerdown', 30, 700)
    await pointer(bubble.element, 'pointermove', 32, 701)
    await pointer(bubble.element, 'pointerup', 32, 701)
    await bubble.trigger('click')
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    expect(localStorage.getItem(POSITION_KEY)).toBeNull()
    wrapper.unmount()
  })

  it('restores a stored position clamped to the viewport and ignores bad data', async () => {
    localStorage.setItem(POSITION_KEY, JSON.stringify({ x: 99999, y: -50 }))
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await flushPromises()
    const style = wrapper.get('.schedule-bubble').attributes('style')
    expect(style).toContain(`left: ${window.innerWidth - 8}px`)
    expect(style).toContain('top: 8px')
    wrapper.unmount()

    localStorage.setItem(POSITION_KEY, '{bad')
    const fresh = mount(ScheduleBubble, { attachTo: document.body })
    await flushPromises()
    expect(fresh.get('.schedule-bubble').attributes('style')).toBeUndefined()
    fresh.unmount()
  })
})

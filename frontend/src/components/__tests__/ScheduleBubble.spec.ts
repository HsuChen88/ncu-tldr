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
    // 小精靈是裝飾，不能讓問號混進按鈕的無障礙名稱。
    const sprite = bubble.get('.sprite')
    expect(sprite.attributes('aria-hidden')).toBe('true')
    expect(sprite.findAll('.sprite__mark')).toHaveLength(3)
    expect(bubble.attributes('aria-label')).toBe('查看課表（已儲存 3 門課程）')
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

  it('stays pinned to the default bottom-left slot', async () => {
    // 舊版可拖移時留下的位置不再生效。
    localStorage.setItem('ncu-tldr:schedule-bubble-position', JSON.stringify({ x: 400, y: 200 }))
    const wrapper = mount(ScheduleBubble, { attachTo: document.body })
    await flushPromises()
    expect(wrapper.get('.schedule-bubble').attributes('style')).toBeUndefined()
    wrapper.unmount()
  })
})

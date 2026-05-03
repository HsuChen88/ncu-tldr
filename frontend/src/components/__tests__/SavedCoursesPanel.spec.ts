import type { Course } from '@/types'
import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SavedCoursesPanel from '../SavedCoursesPanel.vue'

const mockMoveUp = vi.hoisted(() => vi.fn())
const mockMoveDown = vi.hoisted(() => vi.fn())
const mockToggleSave = vi.hoisted(() => vi.fn())
const useSavedCoursesMock = vi.hoisted(() => vi.fn())

vi.mock('@/composables/useSavedCourses', () => ({
  useSavedCourses: useSavedCoursesMock,
}))

const mockCourses: Course[] = [
  { id: 1, name: '演算法', teacher: '王老師', avgRating: 4, reviewCount: 10 },
  { id: 2, name: '資料結構', teacher: '李老師', avgRating: 3, reviewCount: 5 },
]

function makeReturn(courses: Course[] = []) {
  return {
    savedCourses: courses,
    moveUp: mockMoveUp,
    moveDown: mockMoveDown,
    toggleSave: mockToggleSave,
  }
}

describe('savedCoursesPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useSavedCoursesMock.mockReturnValue(makeReturn([]))
  })

  it('renders trigger button', () => {
    const wrapper = mount(SavedCoursesPanel)
    expect(wrapper.find('.scp__trigger').exists()).toBe(true)
  })

  it('does not show popover initially', () => {
    const wrapper = mount(SavedCoursesPanel)
    expect(wrapper.find('.scp__popover').exists()).toBe(false)
  })

  it('opens popover on trigger click', async () => {
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    expect(wrapper.find('.scp__popover').exists()).toBe(true)
  })

  it('closes popover on close button click', async () => {
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    await wrapper.find('.scp__close-btn').trigger('click')
    expect(wrapper.find('.scp__popover').exists()).toBe(false)
  })

  it('shows empty state when no saved courses', async () => {
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    expect(wrapper.text()).toContain('尚未儲存任何課程')
  })

  it('shows badge with count when courses are saved', () => {
    useSavedCoursesMock.mockReturnValue(makeReturn(mockCourses))
    const wrapper = mount(SavedCoursesPanel)
    expect(wrapper.find('.scp__badge').exists()).toBe(true)
    expect(wrapper.find('.scp__badge').text()).toBe('2')
  })

  it('shows course list when courses exist', async () => {
    useSavedCoursesMock.mockReturnValue(makeReturn(mockCourses))
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    expect(wrapper.text()).toContain('演算法')
    expect(wrapper.text()).toContain('資料結構')
  })

  it('calls moveUp when up button is clicked for second course', async () => {
    useSavedCoursesMock.mockReturnValue(makeReturn(mockCourses))
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    const moveBtns = wrapper.findAll('.scp__move-btn')
    await moveBtns[2]?.trigger('click')
    expect(mockMoveUp).toHaveBeenCalledWith(2)
  })

  it('calls moveDown when down button is clicked for first course', async () => {
    useSavedCoursesMock.mockReturnValue(makeReturn(mockCourses))
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    const moveBtns = wrapper.findAll('.scp__move-btn')
    await moveBtns[1]?.trigger('click')
    expect(mockMoveDown).toHaveBeenCalledWith(1)
  })

  it('calls toggleSave when remove button clicked', async () => {
    useSavedCoursesMock.mockReturnValue(makeReturn(mockCourses))
    const wrapper = mount(SavedCoursesPanel)
    await wrapper.find('.scp__trigger').trigger('click')
    await wrapper.find('.scp__remove-btn').trigger('click')
    expect(mockToggleSave).toHaveBeenCalledWith(1)
  })

  it('closes popover on Escape keydown', async () => {
    const wrapper = mount(SavedCoursesPanel, { attachTo: document.body })
    await wrapper.find('.scp__trigger').trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.scp__popover').exists()).toBe(false)
    wrapper.unmount()
  })
})

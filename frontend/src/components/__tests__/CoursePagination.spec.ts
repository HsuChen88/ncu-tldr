import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import CoursePagination from '../CoursePagination.vue'

function mountPagination(currentPage: number, totalPages: number) {
  return mount(CoursePagination, { props: { currentPage, totalPages } })
}

describe('coursePagination', () => {
  it('renders nothing when totalPages is 1', () => {
    const wrapper = mountPagination(1, 1)
    expect(wrapper.find('.pagination__pages').exists()).toBe(false)
  })

  it('renders page buttons for small page count', () => {
    const wrapper = mountPagination(1, 5)
    const buttons = wrapper.findAll('.pagination__btn:not(.pagination__btn--nav)')
    expect(buttons.length).toBe(5)
  })

  it('marks current page as active', () => {
    const wrapper = mountPagination(3, 5)
    const activeBtn = wrapper.find('.pagination__btn--active')
    expect(activeBtn.text()).toBe('3')
  })

  it('disables prev button on first page', () => {
    const wrapper = mountPagination(1, 5)
    const navBtns = wrapper.findAll('.pagination__btn--nav')
    expect(navBtns[0]?.attributes('disabled')).toBeDefined()
  })

  it('disables next button on last page', () => {
    const wrapper = mountPagination(5, 5)
    const navBtns = wrapper.findAll('.pagination__btn--nav')
    expect(navBtns[1]?.attributes('disabled')).toBeDefined()
  })

  it('emits update:currentPage when page button is clicked', async () => {
    const wrapper = mountPagination(1, 5)
    const pageButtons = wrapper.findAll('.pagination__btn:not(.pagination__btn--nav)')
    await pageButtons[2]?.trigger('click')
    expect(wrapper.emitted('update:currentPage')?.[0]).toEqual([3])
  })

  it('emits next page when next button is clicked', async () => {
    const wrapper = mountPagination(2, 5)
    const navBtns = wrapper.findAll('.pagination__btn--nav')
    await navBtns[1]?.trigger('click')
    expect(wrapper.emitted('update:currentPage')?.[0]).toEqual([3])
  })

  it('emits prev page when prev button is clicked', async () => {
    const wrapper = mountPagination(3, 5)
    const navBtns = wrapper.findAll('.pagination__btn--nav')
    await navBtns[0]?.trigger('click')
    expect(wrapper.emitted('update:currentPage')?.[0]).toEqual([2])
  })

  it('does not emit when clicking current page', async () => {
    const wrapper = mountPagination(3, 5)
    const activeBtn = wrapper.find('.pagination__btn--active')
    await activeBtn.trigger('click')
    expect(wrapper.emitted('update:currentPage')).toBeFalsy()
  })

  it('shows ellipsis for large page count when near start', () => {
    const wrapper = mountPagination(1, 20)
    expect(wrapper.text()).toContain('…')
  })

  it('shows ellipsis for large page count when near end', () => {
    const wrapper = mountPagination(20, 20)
    expect(wrapper.text()).toContain('…')
  })

  it('shows first and last page for large page count', () => {
    const wrapper = mountPagination(10, 20)
    expect(wrapper.text()).toContain('1')
    expect(wrapper.text()).toContain('20')
  })
})

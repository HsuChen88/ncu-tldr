import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StarRatingInput from '../StarRatingInput.vue'

function mountInput(modelValue = 0, label = '收穫') {
  return mount(StarRatingInput, { props: { modelValue, label } })
}

describe('starRatingInput', () => {
  it('renders label', () => {
    const wrapper = mountInput(0, '收穫')
    expect(wrapper.text()).toContain('收穫')
  })

  it('renders 5 star buttons by default', () => {
    const wrapper = mountInput()
    expect(wrapper.findAll('.star-input__btn').length).toBe(5)
  })

  it('renders custom maxRating star buttons', () => {
    const wrapper = mount(StarRatingInput, { props: { modelValue: 0, label: 'X', maxRating: 3 } })
    expect(wrapper.findAll('.star-input__btn').length).toBe(3)
  })

  it('marks stars up to modelValue as full', () => {
    const wrapper = mountInput(3)
    const fullStars = wrapper.findAll('.star-input__btn--full')
    expect(fullStars.length).toBe(3)
  })

  it('emits update:modelValue when star is clicked', async () => {
    const wrapper = mountInput(0)
    const stars = wrapper.findAll('.star-input__btn')
    await stars[2]?.trigger('click')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual([3])
  })

  it('emits 0 when clicking the currently selected star (toggle off)', async () => {
    const wrapper = mountInput(3)
    const stars = wrapper.findAll('.star-input__btn')
    await stars[2]?.trigger('click')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual([0])
  })

  it('shows hover state on mouseenter', async () => {
    const wrapper = mountInput(0)
    const stars = wrapper.findAll('.star-input__btn')
    await stars[1]?.trigger('mouseenter')
    const fullStars = wrapper.findAll('.star-input__btn--full')
    expect(fullStars.length).toBe(2)
  })

  it('resets hover state on mouseleave from container', async () => {
    const wrapper = mountInput(0)
    const stars = wrapper.findAll('.star-input__btn')
    await stars[1]?.trigger('mouseenter')
    await wrapper.find('.star-input__stars').trigger('mouseleave')
    const fullStars = wrapper.findAll('.star-input__btn--full')
    expect(fullStars.length).toBe(0)
  })
})

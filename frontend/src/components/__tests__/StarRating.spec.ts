import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StarRating from '../StarRating.vue'

describe('starRating', () => {
  it.each([
    [3.7, ['100%', '100%', '100%', '70%', '0%']],
    [0.2, ['20%', '0%', '0%', '0%', '0%']],
    [4.25, ['100%', '100%', '100%', '100%', '25%']],
    [5, ['100%', '100%', '100%', '100%', '100%']],
    [8, ['100%', '100%', '100%', '100%', '100%']],
    [-1, ['0%', '0%', '0%', '0%', '0%']],
    [Number.NaN, ['0%', '0%', '0%', '0%', '0%']],
  ])('renders proportional fills for %s stars', (rating, offsets) => {
    const wrapper = mount(StarRating, { props: { rating } })
    expect(wrapper.findAll('linearGradient').map(gradient => gradient.find('stop').attributes('offset'))).toEqual(offsets)
  })

  it('updates fractional fills when the rating changes', async () => {
    const wrapper = mount(StarRating, { props: { rating: 3.7 } })
    await wrapper.setProps({ rating: 2.1 })
    expect(wrapper.findAll('linearGradient')[2]?.find('stop').attributes('offset')).toBe('10%')
    expect(wrapper.attributes('aria-label')).toBe('2.1 顆星，滿分 5 顆星')
  })

  it('keeps gradient references unique across rating instances', () => {
    const wrapper = mount({
      components: { StarRating },
      template: '<div><StarRating :rating="3.7" /><StarRating :rating="3.2" /></div>',
    })
    const ids = wrapper.findAll('linearGradient').map(gradient => gradient.attributes('id'))
    expect(new Set(ids).size).toBe(10)
    expect(wrapper.findAll('path').map(path => path.attributes('fill'))).toEqual(ids.map(id => `url(#${id})`))
  })

  it('supports a custom maximum', () => {
    const wrapper = mount(StarRating, { props: { rating: 2.7, maxRating: 3 } })
    expect(wrapper.findAll('svg')).toHaveLength(3)
    expect(wrapper.findAll('linearGradient')[2]?.find('stop').attributes('offset')).toBe('70%')
  })

  it('renders label when provided', () => {
    const wrapper = mount(StarRating, {
      props: { rating: 3, label: '教師風格' },
    })
    expect(wrapper.text()).toContain('教師風格')
  })

  it('renders without label when not provided', () => {
    const wrapper = mount(StarRating, {
      props: { rating: 4 },
    })
    expect(wrapper.find('.star-rating__label').exists()).toBe(false)
  })

  it('applies size class', () => {
    const wrapper = mount(StarRating, {
      props: { rating: 2, size: 'lg' },
    })
    expect(wrapper.find('.star-rating').classes()).toContain('star-rating--lg')
  })
})

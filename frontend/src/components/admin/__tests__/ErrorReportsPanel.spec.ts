import type { ErrorReport } from '@/api/admin'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ErrorReportsPanel from '../ErrorReportsPanel.vue'

const { listMock, statsMock, updateMock } = vi.hoisted(() => ({
  listMock: vi.fn(),
  statsMock: vi.fn(),
  updateMock: vi.fn(),
}))

vi.mock('@/api/admin', () => ({
  listErrorReports: listMock,
  getErrorReportStats: statsMock,
  updateErrorReport: updateMock,
}))

function report(id: string, message: string, overrides: Partial<ErrorReport> = {}): ErrorReport {
  return {
    id,
    errorId: `err-${id}`,
    source: 'user',
    status: 'new',
    userId: null,
    message,
    stack: null,
    userDescription: null,
    route: '/courses',
    apiPath: null,
    httpStatus: null,
    userAgent: null,
    appVersion: null,
    adminNote: null,
    createdAt: '2026-12-01T00:00:00Z',
    resolvedAt: null,
    ...overrides,
  }
}

describe('errorReportsPanel', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({ items: [report('1', '壞掉了'), report('2', '另一個')], total: 2 })
    statsMock.mockReset().mockResolvedValue({ new: 2 })
    updateMock.mockReset()
  })

  it('lists reports, selects the first and shows the unhandled count', async () => {
    const wrapper = mount(ErrorReportsPanel)
    await flushPromises()

    expect(wrapper.text()).toContain('共 2 筆，其中 2 筆未處理')
    expect(wrapper.findAll('.report-list__item')).toHaveLength(2)
    expect(wrapper.get('.report-detail__title').text()).toBe('壞掉了')
  })

  it('shows the empty state', async () => {
    listMock.mockResolvedValue({ items: [], total: 0 })
    const wrapper = mount(ErrorReportsPanel)
    await flushPromises()
    expect(wrapper.text()).toContain('目前沒有符合條件的回報')
  })

  it('shows the failure state when loading fails', async () => {
    listMock.mockRejectedValue(new Error('boom'))
    const wrapper = mount(ErrorReportsPanel)
    await flushPromises()
    expect(wrapper.text()).toContain('無法載入回報列表')
  })

  it('updates the status with the admin note', async () => {
    updateMock.mockResolvedValue(report('1', '壞掉了', { status: 'resolved', adminNote: '已修' }))
    const wrapper = mount(ErrorReportsPanel)
    await flushPromises()

    await wrapper.get('textarea').setValue('已修')
    const resolve = wrapper.findAll('.report-detail__actions button').find(b => b.text() === '標為已解決')!
    await resolve.trigger('click')
    await flushPromises()

    expect(updateMock).toHaveBeenCalledWith('1', { status: 'resolved', adminNote: '已修' })
  })

  it('reloads with the status filter applied', async () => {
    const wrapper = mount(ErrorReportsPanel)
    await flushPromises()
    await wrapper.get('select[aria-label="狀態篩選"]').setValue('resolved')
    await flushPromises()

    expect(listMock).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'resolved', offset: 0 }))
  })
})

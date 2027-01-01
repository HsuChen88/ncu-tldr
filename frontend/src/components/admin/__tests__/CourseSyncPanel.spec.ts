import type { CourseSyncRunPage } from '@/api/admin'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CourseSyncPanel from '../CourseSyncPanel.vue'

const { listRunsMock } = vi.hoisted(() => ({ listRunsMock: vi.fn() }))

vi.mock('@/api/admin', () => ({ listCourseSyncRuns: listRunsMock }))

function page(overrides: Partial<CourseSyncRunPage> = {}): CourseSyncRunPage {
  return {
    total: 2,
    items: [
      {
        id: 2,
        status: 'failed',
        stage: 'fetch',
        trigger: 'scheduled',
        semester: null,
        sourceVersion: null,
        sourceUpdatedAt: null,
        snapshotId: null,
        affected: {},
        errorMessage: 'ETIMEDOUT cis.ncu.edu.tw',
        startedAt: '2027-02-10T19:23:00Z',
        finishedAt: '2027-02-10T19:23:05Z',
        notifiedAt: '2027-02-10T19:23:06Z',
      },
      {
        id: 1,
        status: 'succeeded',
        stage: 'import',
        trigger: 'scheduled',
        semester: '115-2',
        sourceVersion: '3.0.0',
        sourceUpdatedAt: '2027-02-09T19:20:00Z',
        snapshotId: 4,
        affected: { courses: 2266 },
        errorMessage: null,
        startedAt: '2027-02-09T19:23:00Z',
        finishedAt: '2027-02-09T19:23:09Z',
        notifiedAt: null,
      },
    ],
    health: {
      lastSuccessAt: '2027-02-09T19:23:09Z',
      inSeason: true,
      overdue: false,
      overdueAfterHours: 36,
      seasonMonths: [1, 2, 5, 9, 12],
    },
    ...overrides,
  }
}

describe('courseSyncPanel', () => {
  beforeEach(() => {
    listRunsMock.mockReset().mockResolvedValue(page())
  })

  it('lists runs with their outcome, error and alert state', async () => {
    const wrapper = mount(CourseSyncPanel)
    await flushPromises()

    expect(listRunsMock).toHaveBeenCalledWith({ limit: 20, offset: 0 })
    const runs = wrapper.findAll('.course-sync__run')
    expect(runs).toHaveLength(2)
    expect(runs[0]!.text()).toContain('失敗')
    expect(runs[0]!.text()).toContain('抓取')
    expect(runs[0]!.text()).toContain('ETIMEDOUT cis.ncu.edu.tw')
    expect(runs[0]!.text()).toContain('已寄出通知')
    expect(runs[1]!.text()).toContain('courses 2266')
    expect(wrapper.text()).toContain('目前為排程月份（1 月、2 月、5 月、9 月、12 月）')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('warns when the data is overdue', async () => {
    listRunsMock.mockResolvedValue(page({ health: { ...page().health, overdue: true } }))
    const wrapper = mount(CourseSyncPanel)
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('已超過 36 小時沒有成功同步')
  })

  it('says so when there are no runs yet', async () => {
    listRunsMock.mockResolvedValue(page({ items: [], total: 0, health: { ...page().health, lastSuccessAt: null } }))
    const wrapper = mount(CourseSyncPanel)
    await flushPromises()

    expect(wrapper.text()).toContain('尚無同步紀錄')
    expect(wrapper.text()).toContain('最後成功同步：尚無紀錄')
  })

  it('reports a load failure', async () => {
    listRunsMock.mockRejectedValue(new Error('network'))
    const wrapper = mount(CourseSyncPanel)
    await flushPromises()

    expect(wrapper.text()).toContain('無法載入同步紀錄')
  })
})

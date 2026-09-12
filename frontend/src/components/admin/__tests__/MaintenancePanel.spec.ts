import type { MaintenanceSettings } from '@/api/admin'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import MaintenancePanel from '../MaintenancePanel.vue'

const { getSettingsMock, updateSettingsMock } = vi.hoisted(() => ({
  getSettingsMock: vi.fn(),
  updateSettingsMock: vi.fn(),
}))

vi.mock('@/api/admin', () => ({
  getMaintenanceSettings: getSettingsMock,
  updateMaintenanceSettings: updateSettingsMock,
}))

const off: MaintenanceSettings = {
  mode: 'off',
  active: false,
  startsAt: null,
  endsAt: null,
  updatedAt: null,
  updatedBy: null,
}

describe('maintenancePanel', () => {
  beforeEach(() => {
    getSettingsMock.mockReset().mockResolvedValue(off)
    updateSettingsMock.mockReset().mockResolvedValue({ ...off, mode: 'manual', active: true })
  })

  it('loads the policy and enables manual maintenance', async () => {
    const wrapper = mount(MaintenancePanel)
    await flushPromises()
    expect(wrapper.text()).toContain('正常運作')

    await wrapper.get('input[value="manual"]').setValue()
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(updateSettingsMock).toHaveBeenCalledWith({ mode: 'manual', startsAt: null, endsAt: null })
    expect(wrapper.text()).toContain('維護中')
  })

  it('rejects an inverted schedule before sending it', async () => {
    const wrapper = mount(MaintenancePanel)
    await flushPromises()
    await wrapper.get('input[value="scheduled"]').setValue()
    const times = wrapper.findAll('input[type="datetime-local"]')
    await times[0]!.setValue('2026-09-12T12:00')
    await times[1]!.setValue('2026-09-12T11:00')
    await wrapper.get('form').trigger('submit')

    expect(updateSettingsMock).not.toHaveBeenCalled()
    expect(wrapper.get('[role="alert"]').text()).toContain('結束時間須晚於開始時間')
  })

  it('sends a scheduled window as timezone-aware instants', async () => {
    const wrapper = mount(MaintenancePanel)
    await flushPromises()
    await wrapper.get('input[value="scheduled"]').setValue()
    const times = wrapper.findAll('input[type="datetime-local"]')
    await times[0]!.setValue('2026-09-12T12:00')
    await times[1]!.setValue('2026-09-12T13:00')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(updateSettingsMock).toHaveBeenCalledWith({
      mode: 'scheduled',
      startsAt: new Date('2026-09-12T12:00').toISOString(),
      endsAt: new Date('2026-09-12T13:00').toISOString(),
    })
  })
})

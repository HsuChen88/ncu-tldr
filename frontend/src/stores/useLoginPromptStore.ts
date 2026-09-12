import { defineStore } from 'pinia'
import { shallowRef } from 'vue'

export const useLoginPromptStore = defineStore('loginPrompt', () => {
  const visible = shallowRef(false)

  function open() {
    visible.value = true
  }

  function close() {
    visible.value = false
  }

  return { visible, open, close }
})

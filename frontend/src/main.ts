import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { registerGlobalErrorHandlers } from './utils/globalErrorHandler'
import './style.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia).use(router)

// After `use(pinia)` — the handlers resolve the error store on registration.
registerGlobalErrorHandlers(app, router)

app.mount('#app')

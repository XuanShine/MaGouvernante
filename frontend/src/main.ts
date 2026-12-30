import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { routeur } from './routeur'
import { useProgramme } from './stores/programme'
import { useSession } from './stores/session'
import './style.css'

const app = createApp(App).use(createPinia())
await useSession().demarrer()
useProgramme().surveiller()
app.use(routeur).mount('#app')

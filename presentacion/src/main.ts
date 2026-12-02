import ui from "@nuxt/ui/vue-plugin"
import { createApp } from "vue"
import App from "./App.vue"
import { router } from "./rutas"
import "./estilos/main.css"

// Siempre en tema claro, como el Desk del SGC (decisión de Alberto, 2-dic-2026): no sigue el modo
// oscuro del sistema. El modo de color de Nuxt UI está apagado en vite.config.ts (`colorMode: false`).
createApp(App).use(router).use(ui).mount("#app")

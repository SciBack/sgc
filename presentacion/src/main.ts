import ui from "@nuxt/ui/vue-plugin"
import { createApp } from "vue"
import App from "./App.vue"
import { router } from "./rutas"
import "./estilos/main.css"

// Modo noche según el sistema (los tokens SciBack lo leen de la clase `.dark`).
const oscuro = window.matchMedia("(prefers-color-scheme: dark)")
const aplicarTema = () => document.documentElement.classList.toggle("dark", oscuro.matches)
aplicarTema()
oscuro.addEventListener("change", aplicarTema)

createApp(App).use(router).use(ui).mount("#app")

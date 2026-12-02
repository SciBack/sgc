import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import ui from "@nuxt/ui/vite"
import vue from "@vitejs/plugin-vue"
import { defineConfig, type Plugin } from "vite"
import { configuracionUi } from "./src/ui"

// Se sirve desde la app de Frappe: /assets/sgc/presentacion/ (sgc/public/presentacion), y la página la da
// sgc/www/sgc/ leyendo el manifest. Política: docs/desarrollo/nativo-frappe.md, «La capa de presentación».
const SALIDA = fileURLToPath(new URL("../sgc/public/presentacion", import.meta.url))

// `vite --mode demo`: responde la API con datos inventados (dev/) para ver la capa sin un Frappe detrás.
// Solo en desarrollo; la compilación no lo lleva.
function datosDemo(): Plugin {
	return {
		name: "sgc-datos-demo",
		apply: "serve",
		configureServer(server) {
			server.middlewares.use((req, res, next) => {
				const m = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.acreditacion\.(tablero|detalle)/)
				if (!m) return next()
				const datos = readFileSync(new URL(`./dev/${m[1]}.json`, import.meta.url), "utf-8")
				res.setHeader("Content-Type", "application/json")
				res.end(JSON.stringify({ message: JSON.parse(datos) }))
			})
		},
	}
}

export default defineConfig(({ mode }) => ({
	base: mode === "demo" ? "/" : "/assets/sgc/presentacion/",
	plugins: [vue(), ui({ ui: configuracionUi, colorMode: false }), ...(mode === "demo" ? [datosDemo()] : [])],
	build: { outDir: SALIDA, emptyOutDir: true, manifest: true },
	server: { port: 5178 },
}))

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
				// 1.20.0: inicio por perfil y bandeja, con datos anonimizados (dev/auditoria-inicio.json, -bandeja.json).
				const ib = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.auditoria\.(inicio|bandeja)/)
				if (ib) {
					res.setHeader("Content-Type", "application/json")
					res.end(readFileSync(new URL(`./dev/auditoria-${ib[1]}.json`, import.meta.url), "utf-8").replace(/^/, '{"message":').concat("}"))
					return
				}
				const a = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.auditoria\.(tablero|detalle)/)
				if (a) {
					const leidos = JSON.parse(readFileSync(new URL(`./dev/auditoria-${a[1]}.json`, import.meta.url), "utf-8"))
					const q = new URL(req.url ?? "", "http://demo").searchParams
					let datos = leidos
					if (a[1] === "detalle") datos = leidos[q.get("auditoria") ?? ""] ?? null
					else {
						// Los filtros se imitan aquí para verlos funcionar (el servidor recalculará todo).
						const f = (x: { sede: string | null; facultad: string | null; estado: string }) =>
							(!q.get("sede") || x.sede === q.get("sede")) &&
							(!q.get("facultad") || x.facultad === q.get("facultad")) &&
							(!q.get("estado") || x.estado === q.get("estado"))
						datos = { ...leidos, auditorias: leidos.auditorias.filter(f) }
					}
					res.setHeader("Content-Type", "application/json")
					res.end(JSON.stringify({ message: datos }))
					return
				}
				const m = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.acreditacion\.(tablero|detalle)/)
				if (!m) return next()
				const datos = JSON.parse(readFileSync(new URL(`./dev/${m[1]}.json`, import.meta.url), "utf-8"))
				// El filtro de periodo se imita aquí para verlo funcionar; los demás no cambian los datos de la demo.
				const periodo = new URL(req.url ?? "", "http://demo").searchParams.get("periodo")
				if (m[1] === "tablero" && periodo) {
					datos.programas = datos.programas.filter((p: { periodo: string | null }) => p.periodo === periodo)
				}
				res.setHeader("Content-Type", "application/json")
				res.end(JSON.stringify({ message: datos }))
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

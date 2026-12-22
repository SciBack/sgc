import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import ui from "@nuxt/ui/vite"
import vue from "@vitejs/plugin-vue"
import { defineConfig, type Plugin } from "vite"
import { configuracionUi } from "./src/ui"

// Se sirve desde la app de Frappe: /assets/sgc/presentacion/ (sgc/public/presentacion), y la página la da
// sgc/www/sgc/ leyendo el manifest. Política: docs/desarrollo/nativo-frappe.md, «La capa de presentación».
const SALIDA = fileURLToPath(new URL("../sgc/public/presentacion", import.meta.url))

// 1.21.0: la ejecución de una auditoría en memoria (dev/auditoria-ejecucion.json): imita lo que hace el servidor al
// guardar (cálculo V1/V2 contra la meta, puntaje, lo que falta para finalizar) solo para ver la pantalla funcionar.
// biome-ignore lint/suspicious/noExplicitAny: datos de demostración
type Demo = any
// Carpeta de los datos de la demo. `SGC_DEMO_DIR` permite mirar otros (p. ej. los de una instancia) sin meterlos en el repo.
const DEMO = process.env.SGC_DEMO_DIR ? `file://${process.env.SGC_DEMO_DIR.replace(/\/?$/, "/")}` : new URL("./dev/", import.meta.url).href
let ejecucionDemo: Demo = null
function cuerpo(req: import("node:http").IncomingMessage): Promise<Record<string, unknown>> {
	return new Promise((ok) => {
		let t = ""
		req.on("data", (c) => (t += c))
		req.on("end", () => ok(t ? JSON.parse(t) : {}))
	})
}
function recalcular(e: Demo) {
	const PUNTOS: Record<string, number> = { Conforme: 1, Observacion: 1, "Conforme parcialmente": 0.5, "No conforme": 0 }
	const regs = e.puntos.filter((p: Demo) => p.tipo !== "Indicador" && p.resultado in PUNTOS)
	const puntos = regs.reduce((s: number, p: Demo) => s + PUNTOS[p.resultado], 0)
	const inds = e.puntos.filter((p: Demo) => p.tipo === "Indicador" && ["Conforme", "No conforme"].includes(p.resultado))
	e.resumen = {
		puntos,
		posibles: regs.length,
		cumplimiento: regs.length ? Math.round((1000 * puntos) / regs.length) / 10 : null,
		indicadores_con_dato: inds.length,
		indicadores_en_meta: inds.filter((p: Demo) => p.resultado === "Conforme").length,
		evaluados: e.puntos.filter((p: Demo) => p.resultado).length,
		total: e.puntos.length,
	}
	e.pendientes = e.puntos.flatMap((p: Demo) => {
		const base = { lista: p.lista, fila: p.fila, codigo: p.codigo }
		if (!p.resultado) return [{ ...base, motivo: "Sin evaluar" }]
		if (["Conforme parcialmente", "No conforme", "No aplica"].includes(p.resultado) && p.notas.trim().length < 20)
			return [{ ...base, motivo: "Falta la observación (mínimo 20 caracteres)" }]
		if (p.evidencia_obligatoria && p.resultado !== "No aplica" && p.resultado !== "No conforme" && !p.evidencia)
			return [{ ...base, motivo: "Falta la evidencia obligatoria" }]
		return []
	})
	return e
}
async function ejecucionEnDemo(metodo: string, req: import("node:http").IncomingMessage): Promise<Demo> {
	ejecucionDemo ??= JSON.parse(readFileSync(new URL("./dev/auditoria-ejecucion.json", import.meta.url), "utf-8"))
	const e = ejecucionDemo
	const b = req.method === "POST" ? await cuerpo(req) : {}
	const abrir = (abierta: boolean) => {
		for (const p of e.puntos) p.editable = abierta
		e.puede = { iniciar: false, editar: abierta, finalizar: abierta }
	}
	if (metodo === "iniciar") {
		e.auditoria.estado = "En ejecucion"
		abrir(true)
	} else if (metodo === "guardar_punto") {
		const p = e.puntos.find((x: Demo) => x.fila === b.fila)
		for (const k of ["resultado", "notas", "evidencia_vista", "valor_v1", "valor_v2", "valor_obtenido"])
			if (k in b) p[k] = b[k] ?? (k.startsWith("valor") ? null : "")
		if (p.tipo === "Indicador" && p.resultado !== "No aplica" && p.valor_v2) {
			p.valor_obtenido = Math.round((10000 * p.valor_v1) / p.valor_v2) / 100
			const ok = p.sentido === "Igual" ? Math.abs(p.valor_obtenido - p.meta) <= 0.01 : p.valor_obtenido >= p.meta
			p.resultado = ok ? "Conforme" : "No conforme"
		}
	} else if (metodo === "registrar_evidencia") {
		const p = e.puntos.find((x: Demo) => x.fila === b.fila)
		p.evidencia = { nombre: "EVD-DEMO", titulo: b.titulo || "Evidencia de ejemplo", url: b.enlace || null }
	} else if (metodo === "generar_hallazgos") {
		let creados = 0
		for (const p of e.puntos)
			if (["No conforme", "Conforme parcialmente"].includes(p.resultado) && !p.hallazgo) {
				p.hallazgo = `HA-DEMO-${e.hallazgos.length + 1}`
				e.hallazgos.push({ hallazgo: p.hallazgo, tipo: p.resultado === "No conforme" ? "No conformidad menor" : "Observacion", descripcion: `${p.nombre}\n\nNota del auditor: ${p.notas}`, estado: "Abierto", codigo: p.codigo })
				creados++
			}
		return { creados, ejecucion: recalcular(e) }
	} else if (metodo === "crear_hallazgo") {
		e.hallazgos.push({ hallazgo: `HA-DEMO-${e.hallazgos.length + 1}`, tipo: b.tipo, descripcion: b.descripcion, estado: "Abierto", codigo: null })
	} else if (metodo === "finalizar") {
		e.auditoria.estado = "Ejecutada"
		abrir(false)
	}
	return recalcular(e)
}

// 1.22.0: verificación y cierre en memoria (dev/auditoria-verificacion.json): cada acción mueve la fila de grupo como
// lo haría el flujo, solo para ver la pantalla.
let verificacionDemo: Demo = null
async function verificacionEnDemo(metodo: string, req: import("node:http").IncomingMessage): Promise<Demo> {
	verificacionDemo ??= JSON.parse(readFileSync(new URL("./dev/auditoria-verificacion.json", import.meta.url), "utf-8"))
	const v = verificacionDemo
	if (metodo === "verificacion") return v
	const b = await cuerpo(req)
	const f = v.auditorias.find((x: Demo) => x.auditoria === b.auditoria || x.informe?.nombre === b.informe)
	const poner = (estado: string, grupo: string, paso: string | null, acciones: string[]) =>
		Object.assign(f, { estado, grupo, paso, acciones, devuelta: grupo === "devueltas" })
	if (metodo === "verificar") poner("Verificada", "verificadas", "esperando_informe", [])
	else if (metodo === "devolver") Object.assign(poner("En ejecucion", "devueltas", null, []), { motivo_devolucion: b.motivo })
	else if (metodo === "aprobar_informe") {
		f.informe.estado = "Aprobado"
		poner("Informe emitido", "verificadas", "cerrar", ["cerrar", "reabrir"])
	} else if (metodo === "devolver_informe") {
		f.informe.estado = "Borrador"
		poner("Informe emitido", "verificadas", "informe_devuelto", ["reabrir"])
	} else if (metodo === "cerrar") poner("Cerrada", "cerradas", null, [])
	else if (metodo === "reabrir") poner("Ejecutada", "pendientes", null, ["verificar", "devolver"])
	return { ok: true }
}

// 1.25.0: informes en memoria (auditoria-informes.json): cada acción mueve la fila como lo haría el flujo.
let informesDemo: Demo = null
async function informesEnDemo(metodo: string, req: import("node:http").IncomingMessage): Promise<Demo> {
	informesDemo ??= JSON.parse(readFileSync(new URL("auditoria-informes.json", DEMO), "utf-8"))
	const q = new URL(req.url ?? "", "http://demo").searchParams
	if (metodo === "informes") return informesDemo.informes
	if (metodo === "redaccion") return informesDemo.redaccion[q.get("auditoria") ?? ""]
	if (metodo === "consolidado") return informesDemo.consolidado[q.get("solo_oficiales") ? "oficiales" : ""]
	const b = await cuerpo(req)
	const f = informesDemo.informes.informes.find((x: Demo) => x.auditoria === b.auditoria || x.informe?.nombre === b.informe)
	if (metodo === "guardar" || metodo === "enviar") {
		const enviado = metodo === "enviar"
		f.informe = { nombre: f.informe?.nombre ?? "IAU-DEMO", estado: enviado ? "En revision" : "Borrador", emitido_por: "Usted", fecha: "2026-12-22" }
		Object.assign(f, enviado ? { grupo: "aprobar", acciones: ["devolver_informe"], sin_aprobar: "Lo aprueba otra persona de la DPGC: usted lo redactó o participó en la auditoría." } : {})
		const r = informesDemo.redaccion[f.auditoria]
		Object.assign(r.informe, { resumen: b.resumen, conclusiones: b.conclusiones, recomendaciones: b.recomendaciones, estado: f.informe.estado })
		r.puede_redactar = !enviado
		return r
	}
	Object.assign(f.informe, { estado: "Distribuido", destinatarios: b.destinatarios })
	f.acciones = ["cerrar"]
	return { ok: true }
}

// `vite --mode demo`: responde la API con datos inventados (dev/) para ver la capa sin un Frappe detrás.
// Solo en desarrollo; la compilación no lo lleva.
function datosDemo(): Plugin {
	return {
		name: "sgc-datos-demo",
		apply: "serve",
		configureServer(server) {
			server.middlewares.use(async (req, res, next) => {
				const ve = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.verificacion\.(\w+)/)
				if (ve) {
					res.setHeader("Content-Type", "application/json")
					res.end(JSON.stringify({ message: await verificacionEnDemo(ve[1], req) }))
					return
				}
				const inf = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.informes\.(informes|redaccion|consolidado|guardar|enviar|distribuir)(?:\?|$)/)
				if (inf) {
					res.setHeader("Content-Type", "application/json")
					res.end(JSON.stringify({ message: await informesEnDemo(inf[1], req) }))
					return
				}
				// 1.23.0: resultados por proceso y carga de los auditores, anonimizados (dev/auditoria-resultados.json, -carga.json).
				const re = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.resultados\.(por_proceso|carga)/)
				if (re) {
					const q = new URL(req.url ?? "", "http://demo").searchParams
					const archivo = re[1] === "carga" ? "carga" : "resultados"
					const leidos = JSON.parse(readFileSync(new URL(`./dev/auditoria-${archivo}.json`, import.meta.url), "utf-8"))
					const clave = re[1] === "carga" ? (q.get("periodo") ?? "2026-II") : (q.get("proceso") ?? "")
					res.setHeader("Content-Type", "application/json")
					res.end(JSON.stringify({ message: leidos[clave] ?? leidos[re[1] === "carga" ? "2026-II" : ""] }))
					return
				}
				const ej = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.ejecucion\.(\w+)/)
				if (ej) {
					res.setHeader("Content-Type", "application/json")
					res.end(JSON.stringify({ message: await ejecucionEnDemo(ej[1], req) }))
					return
				}
				// 1.20.0: inicio por perfil y bandeja, con datos anonimizados (dev/auditoria-inicio.json, -bandeja.json).
				const ib = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.auditoria\.(inicio|bandeja)/)
				if (ib) {
					res.setHeader("Content-Type", "application/json")
					res.end(readFileSync(new URL(`auditoria-${ib[1]}.json`, DEMO), "utf-8").replace(/^/, '{"message":').concat("}"))
					return
				}
				const a = req.url?.match(/^\/api\/method\/sgc\.api\.v1\.auditoria\.(tablero|detalle)/)
				if (a) {
					const leidos = JSON.parse(readFileSync(new URL(`auditoria-${a[1]}.json`, DEMO), "utf-8"))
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

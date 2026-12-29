// Qué se evalúa en una auditoría (1.28.0): lo que se elige en pantalla, dicho como lo espera el servidor.
import type { GrupoDeAlcance, PedidoDeAlcance, PuntoDeAlcance, SentidoMeta } from "../api"

export const SIGNO: Record<SentidoMeta, string> = { "Mayor o igual": "≥", "Menor o igual": "≤", Igual: "=" }

const metaCambiada = (p: PuntoDeAlcance) =>
	p.tipo === "Indicador" && (Number(p.valor_meta) !== Number(p.origen.valor_meta) || p.sentido !== p.origen.sentido)
const cambiado = (p: PuntoDeAlcance) =>
	!p.evalua || p.evidencia_obligatoria !== p.origen.evidencia_obligatoria || metaCambiada(p)

/** Solo los puntos que se apartan de su ficha o plantilla: lo que no se menciona queda como allí. */
export function pedidoDeAlcance(grupos: GrupoDeAlcance[], completo = false): PedidoDeAlcance {
	const salida: PedidoDeAlcance = {}
	for (const g of grupos) {
		const puntos = g.puntos.filter(cambiado).map((p) => ({
			clave: p.clave,
			evalua: p.evalua,
			evidencia_obligatoria: p.evidencia_obligatoria,
			...(metaCambiada(p) ? { valor_meta: Number(p.valor_meta), sentido: p.sentido } : {}),
		}))
		// Al corregir una auditoría ya programada, un grupo sin cambios también dice algo: vuelve a la ficha entera.
		if (puntos.length || completo) salida[g.id] = puntos
	}
	return salida
}

/** «Todo» o «12 de 27 puntos · 2 metas cambiadas». */
export function resumenDeAlcance(g: GrupoDeAlcance): string {
	const entran = g.puntos.filter((p) => p.evalua)
	const metas = entran.filter(metaCambiada).length
	const exige = entran.filter((p) => p.evidencia_obligatoria !== p.origen.evidencia_obligatoria).length
	const partes = [entran.length === g.puntos.length ? `Los ${g.puntos.length} puntos` : `${entran.length} de ${g.puntos.length} puntos`]
	if (metas) partes.push(metas === 1 ? "1 meta cambiada" : `${metas} metas cambiadas`)
	if (exige) partes.push(exige === 1 ? "1 exigencia de evidencia cambiada" : `${exige} exigencias de evidencia cambiadas`)
	return partes.join(" · ")
}

/** Por qué no se puede guardar así, o null. */
export function faltaEnAlcance(grupos: GrupoDeAlcance[]): string | null {
	for (const g of grupos) {
		if (g.puntos.length && !g.puntos.some((p) => p.evalua)) return `Deje al menos un punto por evaluar en ${g.titulo}.`
		const sinMeta = g.puntos.find((p) => p.evalua && p.tipo === "Indicador" && (p.valor_meta === null || String(p.valor_meta).trim() === ""))
		if (sinMeta) return `Escriba la meta de ${sinMeta.nombre}.`
	}
	return null
}

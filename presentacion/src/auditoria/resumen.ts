// Cálculos de la portada de Auditoría (1.24.0): todo sale de las filas que manda `auditoria.tablero`, para que al
// pulsar un gráfico se recalculen los demás sin volver al servidor. Solo cuenta y suma: los puntos de cada auditoría,
// el resultado de cada registro y los cortes los decide el servidor. El cumplimiento suma puntos, no promedia
// porcentajes.
import type { AuditoriaFila, EstadoAuditoria, RegistroResumen, Resultado } from "../api"

export type Dimension = "facultad" | "sede" | "programa" | "modalidad"
export interface FiltrosResumen {
	periodo?: string
	proceso?: string
	facultad?: string
	sede?: string
	programa?: string
	modalidad?: string
	estado?: EstadoAuditoria
	/** Código de un registro o indicador: solo las auditorías que fallan en él. */
	registro?: string
}

export const SIN_FACULTAD = "Sin facultad"
export const SIN_SEDE = "Sin sede"
const FALLA: (Resultado | undefined)[] = ["No conforme", "Conforme parcialmente", "Observacion"]

export function valorDe(f: AuditoriaFila, d: Dimension): string {
	if (d === "facultad") return f.facultad_nombre ?? SIN_FACULTAD
	if (d === "sede") return (f.sede_nombre ?? SIN_SEDE).replace(/^Sede\s+/i, "")
	if (d === "modalidad") return f.modalidad ?? "Sin modalidad"
	return f.programa
}

/** Falla en un punto: un registro no conforme, parcial u observado; un indicador fuera de su meta. */
export function falla(f: AuditoriaFila, r: Pick<RegistroResumen, "codigo" | "tipo">): boolean {
	const x = f.por_registro[r.codigo]
	return r.tipo === "Indicador" ? x === "No conforme" : FALLA.includes(x)
}

/** Las filas que pasan los filtros. `sin` deja fuera uno: el gráfico de una dimensión enseña todas sus barras y
 * resalta la elegida, no se queda con una sola. Las anuladas no cuentan nunca. */
export function filtrar(
	filas: AuditoriaFila[],
	f: FiltrosResumen,
	registros: RegistroResumen[],
	sin?: keyof FiltrosResumen,
): AuditoriaFila[] {
	const pasa = <K extends keyof FiltrosResumen>(k: K, ok: (v: NonNullable<FiltrosResumen[K]>) => boolean) =>
		k === sin || f[k] === undefined || ok(f[k] as NonNullable<FiltrosResumen[K]>)
	const registro = f.registro ? registros.find((r) => r.codigo === f.registro) : undefined
	return filas.filter(
		(a) =>
			a.estado !== "Anulada" &&
			pasa("periodo", (v) => a.periodo === v) &&
			pasa("proceso", (v) => a.proceso === v) &&
			pasa("facultad", (v) => valorDe(a, "facultad") === v) &&
			pasa("sede", (v) => valorDe(a, "sede") === v) &&
			pasa("programa", (v) => a.programa === v) &&
			pasa("modalidad", (v) => valorDe(a, "modalidad") === v) &&
			pasa("estado", (v) => a.estado === v) &&
			pasa("registro", () => !registro || falla(a, registro)),
	)
}

export interface Total {
	auditorias: number
	evaluadas: number
	oficiales: number
	puntos: number
	posibles: number
	cumplimiento: number | null
	indicadores_con_dato: number
	indicadores_en_meta: number
}
const suma = (xs: AuditoriaFila[], k: "puntos" | "posibles" | "indicadores_con_dato" | "indicadores_en_meta") =>
	xs.reduce((s, x) => s + x[k], 0)

export function total(filas: AuditoriaFila[]): Total {
	const puntos = suma(filas, "puntos")
	const posibles = suma(filas, "posibles")
	return {
		auditorias: filas.length,
		evaluadas: filas.filter((f) => f.posibles > 0).length,
		oficiales: filas.filter((f) => f.oficial).length,
		puntos,
		posibles,
		cumplimiento: posibles ? (100 * puntos) / posibles : null,
		indicadores_con_dato: suma(filas, "indicadores_con_dato"),
		indicadores_en_meta: suma(filas, "indicadores_en_meta"),
	}
}

export interface GrupoResumen extends Total {
	nombre: string
}
/** Cumplimiento por facultad, campus o programa; el más bajo primero: es lo que hay que mirar. */
export function agrupar(filas: AuditoriaFila[], d: Dimension): GrupoResumen[] {
	const grupos = new Map<string, AuditoriaFila[]>()
	for (const f of filas) grupos.set(valorDe(f, d), [...(grupos.get(valorDe(f, d)) ?? []), f])
	return [...grupos]
		.map(([nombre, fs]) => ({ nombre, ...total(fs) }))
		.filter((g) => g.cumplimiento !== null)
		.sort((a, b) => (a.cumplimiento ?? 0) - (b.cumplimiento ?? 0) || a.nombre.localeCompare(b.nombre, "es"))
}

export interface Distribucion {
	conformes: number
	observaciones: number
	parciales: number
	no_conformes: number
}
export function distribucion(filas: AuditoriaFila[], registros: RegistroResumen[]): Distribucion {
	const d: Distribucion = { conformes: 0, observaciones: 0, parciales: 0, no_conformes: 0 }
	const codigos = registros.filter((r) => r.tipo !== "Indicador").map((r) => r.codigo)
	for (const f of filas)
		for (const c of codigos) {
			const x = f.por_registro[c]
			if (x === "Conforme") d.conformes++
			else if (x === "Observacion") d.observaciones++
			else if (x === "Conforme parcialmente") d.parciales++
			else if (x === "No conforme") d.no_conformes++
		}
	return d
}

/** «1.4 Examen», «2.2 Capacitación de evaluadores»: el rótulo del registro sin su pregunta entera. */
export function rotulo(r: Pick<RegistroResumen, "codigo" | "nombre">): string {
	const texto = r.nombre.replace(/:\s*¿alcanza la meta.*$/i, "").trim()
	const m = texto.match(/^([A-Z]?\d+(?:\.\d+)?)[.\s–-]*\s*(.*)$/s)
	const [numero, resto] = m ? [m[1], m[2]] : ["", texto]
	const limpio = resto
		.replace(/^\p{Lu}[\p{Lu}\s]+·\s*/u, "") // «PLANIFICAR · »: la fase no distingue un registro de otro
		.replace(/^\([A-Z]\)\s*/, "")
	const titulo = limpio.split("¿")[0].replace(/\s[–-]\s*Hito\s*\d+\s*$/i, "").replace(/[\s.:–-]+$/, "").trim()
	const cuerpo = titulo.length >= 4 ? titulo : limpio.replace(/^[¿\s]+/, "").replace(/\?$/, "")
	const corto = cuerpo.length > 58 ? `${cuerpo.slice(0, 58).replace(/\s+\S*$/, "")}…` : cuerpo
	return `${numero} ${corto.charAt(0).toUpperCase()}${corto.slice(1)}`.trim()
}

export interface PuntoFalla {
	codigo: string
	nombre: string
	pregunta: string
	no_conformes: number
	parciales: number
	observaciones: number
	evaluados: number
}
/** Los registros con más auditorías en falta, el peor primero (no conforme pesa más que parcial y que observado). */
export function dondeSeFalla(filas: AuditoriaFila[], registros: RegistroResumen[], maximo = 8): PuntoFalla[] {
	const peso = (p: PuntoFalla) => p.no_conformes * 1e6 + p.parciales * 1e3 + p.observaciones
	return registros
		.filter((r) => r.tipo !== "Indicador")
		.map((r) => {
			const xs = filas.map((f) => f.por_registro[r.codigo]).filter((x) => x && x !== "Pendiente" && x !== "No aplica")
			const n = (v: Resultado) => xs.filter((x) => x === v).length
			return {
				codigo: r.codigo,
				nombre: rotulo(r),
				pregunta: r.nombre,
				no_conformes: n("No conforme"),
				parciales: n("Conforme parcialmente"),
				observaciones: n("Observacion"),
				evaluados: xs.length,
			}
		})
		.filter((p) => peso(p) > 0)
		.sort((a, b) => peso(b) - peso(a))
		.slice(0, maximo)
}

export interface IndicadorResumen {
	codigo: string
	nombre: string
	en_meta: number
	con_dato: number
	porcentaje: number
}
/** Cuántas auditorías alcanzan la meta de cada indicador, la proporción más baja primero. */
export function indicadoresEnMeta(filas: AuditoriaFila[], registros: RegistroResumen[], maximo = 9): IndicadorResumen[] {
	return registros
		.filter((r) => r.tipo === "Indicador")
		.map((r) => {
			const xs = filas.map((f) => f.por_registro[r.codigo])
			const en_meta = xs.filter((x) => x === "Conforme").length
			const con_dato = en_meta + xs.filter((x) => x === "No conforme").length
			return { codigo: r.codigo, nombre: rotulo(r), en_meta, con_dato, porcentaje: con_dato ? (100 * en_meta) / con_dato : 0 }
		})
		.filter((i) => i.con_dato > 0)
		.sort((a, b) => a.porcentaje - b.porcentaje)
		.slice(0, maximo)
}

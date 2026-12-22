// Gráficos del tablero de auditoría interna (diseño del 15-dic-2026). Funciones puras, como opciones.ts:
// reciben los datos de la API y los colores de los tokens. Los cortes (alto, medio) los manda el servidor.
import type { AuditoriaFila, Nivel, RegistroResumen, Resultado, UmbralesAuditoria } from "../api"
import type { Colores } from "./echarts"
import { pct } from "./formato"
import { base, type Opciones } from "./opciones"

export function nivelDe(cumplimiento: number | null, u: UmbralesAuditoria): Nivel | null {
	if (cumplimiento === null) return null
	return cumplimiento >= u.alto ? "Alto" : cumplimiento >= u.medio ? "Medio" : "Bajo"
}

export function colorDeNivel(nivel: Nivel | null, c: Colores): string {
	return nivel === "Alto" ? c.exito : nivel === "Medio" ? c.aviso : nivel === "Bajo" ? c.peligro : c.tintaTenue
}

export const etiquetaAuditoria = (a: Pick<AuditoriaFila, "programa" | "sede_nombre">) =>
	a.sede_nombre ? `${a.programa} · ${a.sede_nombre.replace(/^Sede\s+/i, "")}` : a.programa

/** Cumplimiento de cada auditoría evaluada, de mayor a menor, con las líneas de los cortes medio y alto.
 * El cumplimiento suma puntos (no promedia porcentajes): lo calcula el servidor. */
export type FilaRanking = Pick<AuditoriaFila, "programa" | "sede_nombre" | "cumplimiento" | "puntos" | "posibles" | "oficial">

export function rankingCumplimiento(
	auditorias: FilaRanking[],
	u: UmbralesAuditoria,
	c: Colores,
	compacto = false,
): Opciones {
	const filas = [...auditorias].sort((a, b) => (b.cumplimiento ?? 0) - (a.cumplimiento ?? 0))
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const f = filas[p.dataIndex]
				const estado = f.oficial ? "Oficial (informe aprobado)" : "Preliminar"
				return `<b>${etiquetaAuditoria(f)}</b><br/>${pct(f.cumplimiento ?? 0)} · ${f.puntos} de ${f.posibles} puntos<br/>${estado}`
			},
		},
		grid: { left: 8, right: 64, top: 24, bottom: 8, containLabel: true },
		xAxis: {
			type: "value",
			max: 100,
			interval: 25,
			axisLabel: { formatter: "{value} %", color: c.tintaTenue, fontSize: 11 },
			splitLine: { lineStyle: { color: c.rejilla } },
		},
		yAxis: {
			type: "category",
			inverse: true,
			data: filas.map(etiquetaAuditoria),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: { color: c.tinta, fontSize: compacto ? 11 : 12, width: compacto ? 120 : 190, overflow: "truncate" },
		},
		series: [
			{
				type: "bar",
				barMaxWidth: 20,
				showBackground: true,
				backgroundStyle: { color: c.superficie3, borderRadius: 4 },
				itemStyle: { borderRadius: 4 },
				label: {
					show: true,
					position: "right",
					// el asterisco marca lo preliminar: puede cambiar hasta que se apruebe el informe
					formatter: (p: { dataIndex: number; value: number }) => `${pct(p.value)}${filas[p.dataIndex].oficial ? "" : "*"}`,
					color: c.tinta,
					fontWeight: 700,
					fontSize: 12,
				},
				data: filas.map((f) => ({
					value: f.cumplimiento ?? 0,
					itemStyle: { color: colorDeNivel(nivelDe(f.cumplimiento, u), c) },
				})),
				markLine: {
					silent: true,
					symbol: "none",
					lineStyle: { type: "dashed", width: 1.5 },
					label: { show: false },
					data: [
						{ xAxis: u.medio, lineStyle: { color: c.aviso } },
						{ xAxis: u.alto, lineStyle: { color: c.exito } },
					],
				},
			},
		],
	}
}

const CODIGO: Record<Resultado, number> = {
	Conforme: 0,
	"Conforme parcialmente": 1,
	"No conforme": 2,
	Observacion: 0, // se cumple, con algo que mejorar
	"No aplica": 3,
	Pendiente: 4,
}
const SIMBOLO = ["✓", "½", "✕", "—", ""]

/** Programas × registros: el resultado de cada punto en cada auditoría. Muestra de un vistazo qué registro
 * falla en muchos programas (un problema del proceso) y qué programa falla en muchos registros. */
export function mapaRegistros(
	auditorias: AuditoriaFila[],
	registros: RegistroResumen[],
	c: Colores,
	compacto = false,
): Opciones {
	const filas = [...auditorias].sort((a, b) => (b.cumplimiento ?? -1) - (a.cumplimiento ?? -1))
	const codigos = registros.map((r) => r.codigo)
	const colores = [c.exito, c.aviso, c.peligro, c.borde, c.superficie3]
	const datos = filas.flatMap((a, y) =>
		codigos.map((cod, x) => {
			const k = CODIGO[a.por_registro[cod] ?? "Pendiente"]
			return { value: [x, y, k], label: { color: k === 2 ? "#ffffff" : c.tinta } }
		}),
	)
	const nombres = new Map(registros.map((r) => [r.codigo, r.nombre]))
	// Columnas «1.1, 1.2… 3.3»: procedimiento y registro dentro de él (el código entero no cabe en la cabecera).
	const procs = [...new Set(registros.map((r) => r.procedimiento))]
	const cortos = registros.map((r) => {
		const p = procs.indexOf(r.procedimiento)
		return `${p + 1}.${registros.filter((x, i) => x.procedimiento === r.procedimiento && i <= registros.indexOf(r)).length}`
	})
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { value: [number, number, number] }) => {
				const cod = codigos[p.value[0]]
				const res = ["Conforme", "Conforme parcialmente", "No conforme", "No aplica", "Pendiente"][p.value[2]]
				return `<b>${etiquetaAuditoria(filas[p.value[1]])}</b><br/>${cortos[p.value[0]]} · ${cod} · ${nombres.get(cod)}<br/><b>${res}</b>`
			},
		},
		grid: { left: 8, right: 8, top: 8, bottom: 8, containLabel: true },
		xAxis: {
			type: "category",
			position: "top",
			data: cortos,
			axisTick: { show: false },
			axisLine: { show: false },
			axisLabel: { color: c.tinta, fontWeight: 700, fontSize: 11, interval: 0 },
		},
		yAxis: {
			type: "category",
			inverse: true,
			data: filas.map(etiquetaAuditoria),
			axisTick: { show: false },
			axisLine: { show: false },
			axisLabel: { color: c.tinta, fontSize: compacto ? 11 : 12, width: compacto ? 120 : 190, overflow: "truncate" },
		},
		visualMap: {
			type: "piecewise",
			show: false,
			dimension: 2,
			pieces: colores.map((color, i) => ({ value: i, color })),
		},
		series: [
			{
				type: "heatmap",
				data: datos,
				label: {
					show: true,
					fontWeight: 700,
					fontSize: compacto ? 10 : 12,
					formatter: (p: { value: [number, number, number] }) => SIMBOLO[p.value[2]],
				},
				itemStyle: { borderColor: c.superficie, borderWidth: compacto ? 2 : 3, borderRadius: compacto ? 3 : 5 },
				emphasis: { itemStyle: { borderColor: c.tinta, borderWidth: 2 } },
			},
		],
	}
}

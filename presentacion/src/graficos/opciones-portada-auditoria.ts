// Gráficos de la portada de Auditoría (1.24.0). Funciones puras: reciben los datos ya contados (auditoria/resumen.ts)
// y los colores de los tokens. Con un elemento elegido, los demás se atenúan: el gráfico sigue enseñando el conjunto.
import type { UmbralesAuditoria } from "../api"
import type { GrupoResumen, IndicadorResumen, PuntoFalla } from "../auditoria/resumen"
import type { Colores } from "./echarts"
import { cifra, pct } from "./formato"
import { base, type Opciones } from "./opciones"
import { colorDeNivel, nivelDe } from "./opciones-auditoria"

const ATENUADO = 0.3
const opacidad = (nombre: string, elegido?: string) => (elegido && elegido !== nombre ? ATENUADO : 1)

function ejeNombres(nombres: string[], c: Colores, ancho: number) {
	return {
		type: "category",
		inverse: true,
		data: nombres,
		triggerEvent: true,
		axisTick: { show: false },
		axisLine: { show: false },
		axisLabel: { color: c.tinta, fontSize: 12, lineHeight: 15, width: ancho, overflow: "break" },
	}
}
const ejeOculto = { type: "value", axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } }

/** Cumplimiento por facultad, campus o programa, con los cortes medio y alto del servidor. */
export function barrasCumplimiento(
	grupos: GrupoResumen[],
	u: UmbralesAuditoria,
	c: Colores,
	elegido?: string,
	estrecho = false,
): Opciones {
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const g = grupos[p.dataIndex]
				if (!g) return ""
				return (
					`<b>${g.nombre}</b><br/>${pct(g.cumplimiento ?? 0)} · ${cifra(g.puntos)} de ${g.posibles} puntos` +
					`<br/>${g.auditorias} auditoría(s) · ${g.indicadores_en_meta} de ${g.indicadores_con_dato} indicadores en meta`
				)
			},
		},
		grid: { left: 4, right: 58, top: 18, bottom: 4, containLabel: true },
		xAxis: { ...ejeOculto, max: 100 },
		yAxis: ejeNombres(grupos.map((g) => g.nombre), c, estrecho ? 110 : 190),
		series: [
			{
				type: "bar",
				barMaxWidth: 18,
				cursor: "pointer",
				showBackground: true,
				backgroundStyle: { color: c.superficie3, borderRadius: 4 },
				label: {
					show: true,
					position: "right",
					formatter: (p: { value: number }) => pct(p.value),
					color: c.tinta,
					fontWeight: 700,
					fontSize: 12,
					// la cifra puede caer sobre la línea de un corte: su fondo la mantiene legible
					backgroundColor: c.superficie,
					borderRadius: 3,
					padding: [2, 4],
				},
				data: grupos.map((g) => ({
					value: g.cumplimiento ?? 0,
					itemStyle: {
						color: colorDeNivel(nivelDe(g.cumplimiento, u), c),
						borderRadius: 4,
						opacity: opacidad(g.nombre, elegido),
					},
				})),
				markLine: {
					silent: true,
					symbol: "none",
					lineStyle: { type: "dashed", width: 1, color: c.tintaTenue },
					z: 1,
					label: {
						show: true,
						position: "start",
						distance: 4,
						color: c.tintaSuave,
						fontSize: 11,
						formatter: (p: { value: number }) => `${p.value} %`,
					},
					data: [{ xAxis: u.medio }, { xAxis: u.alto }],
				},
			},
		],
	}
}

/** En cuántas auditorías falla cada registro: no conforme, observado y parcial, en la misma barra. */
export function barrasDeFallas(puntos: PuntoFalla[], c: Colores, elegido?: string, estrecho = false): Opciones {
	// Rojo, azul, ámbar: vecinos que se distinguen también con daltonismo (el ámbar junto al rojo no).
	const series = [
		{ clave: "no_conformes" as const, nombre: "No conforme", color: c.peligro },
		{ clave: "observaciones" as const, nombre: "Observación", color: c.info },
		{ clave: "parciales" as const, nombre: "Parcial", color: c.aviso },
	].filter((s) => puntos.some((p) => p[s.clave] > 0))
	const maximo = Math.max(1, ...puntos.map((p) => p.no_conformes + p.observaciones + p.parciales))
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "axis",
			axisPointer: { type: "shadow", shadowStyle: { color: c.superficie3, opacity: 0.6 } },
			extraCssText: "max-width: 24rem; white-space: normal; box-shadow: 0 8px 24px rgb(24 24 27 / 0.10); border-radius: 8px;",
			formatter: (ps: { dataIndex: number }[]) => {
				const p = puntos[ps[0]?.dataIndex]
				if (!p) return ""
				const linea = series.map((s) => `${s.nombre}: <b>${p[s.clave]}</b>`).join(" · ")
				return `<b>${p.pregunta}</b><br/>${linea}<br/>de ${p.evaluados} auditorías evaluadas`
			},
		},
		legend: {
			show: series.length > 1,
			top: 0,
			left: 0,
			itemWidth: 10,
			itemHeight: 10,
			icon: "roundRect",
			textStyle: { color: c.tintaSuave, fontSize: 12 },
		},
		grid: { left: 4, right: 16, top: series.length > 1 ? 30 : 4, bottom: 4, containLabel: true },
		xAxis: { ...ejeOculto, max: maximo },
		yAxis: ejeNombres(puntos.map((p) => p.nombre), c, estrecho ? 120 : 210),
		series: series.map((s) => ({
			name: s.nombre,
			type: "bar",
			stack: "fallas",
			barMaxWidth: 18,
			cursor: "pointer",
			color: s.color,
			itemStyle: { borderColor: c.superficie, borderWidth: 1, borderRadius: 3 },
			label: {
				show: true,
				color: "#ffffff",
				fontWeight: 700,
				fontSize: 11,
				formatter: (p: { value: number }) => (p.value / maximo >= 0.06 ? String(p.value) : ""),
			},
			data: puntos.map((p) => ({ value: p[s.clave], itemStyle: { opacity: opacidad(p.codigo, elegido) } })),
		})),
	}
}

/** Qué parte de las auditorías alcanza la meta de cada indicador. Una sola medida: un solo color. */
export function barrasDeIndicadores(is: IndicadorResumen[], c: Colores, elegido?: string, estrecho = false): Opciones {
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const i = is[p.dataIndex]
				return i ? `<b>${i.nombre}</b><br/>${i.en_meta} de ${i.con_dato} auditorías alcanzan la meta` : ""
			},
		},
		grid: { left: 4, right: 66, top: 4, bottom: 4, containLabel: true },
		xAxis: { ...ejeOculto, max: 100 },
		yAxis: ejeNombres(is.map((i) => i.nombre), c, estrecho ? 120 : 200),
		series: [
			{
				type: "bar",
				barMaxWidth: 14,
				cursor: "pointer",
				showBackground: true,
				backgroundStyle: { color: c.superficie3, borderRadius: 4 },
				label: {
					show: true,
					position: "right",
					formatter: (p: { dataIndex: number }) => `${is[p.dataIndex].en_meta} de ${is[p.dataIndex].con_dato}`,
					color: c.tinta,
					fontWeight: 600,
					fontSize: 12,
				},
				data: is.map((i) => ({
					value: i.porcentaje,
					itemStyle: { color: c.info, borderRadius: 4, opacity: opacidad(i.codigo, elegido) },
				})),
			},
		],
	}
}

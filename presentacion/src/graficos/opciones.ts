// Opciones de ECharts de cada gráfico del tablero. Funciones puras: reciben los datos de la API y los
// colores de los tokens, y devuelven la configuración. Así se prueban sin navegador (opciones.test.ts).
// Los cortes de la valoración los manda el servidor (`umbrales`); aquí solo se pintan.
import type { EChartsCoreOption } from "echarts/core"
import type { AvanceEstandar, Fase, Juicios, Programa, PuntoEvolucion, Umbrales, Valoracion } from "../api"
import type { Colores } from "./echarts"
import { cifra, pct } from "./formato"

export type Opciones = EChartsCoreOption

export function colorDe(valoracion: Valoracion, c: Colores): string {
	return { Logrado: c.exito, "En proceso": c.aviso, "No logrado": c.peligro, "Sin empezar": c.tintaTenue }[valoracion]
}

/** Color de la fase del programa: el de su Power BI de la DPGC (rojo, ámbar, verde). */
export function colorDeFase(fase: Fase, c: Colores): string {
	return {
		"Lista para presentarse": c.exito,
		"Brecha básica superada": c.aviso,
		"Cerrando brechas": c.peligro,
		"Sin empezar": c.tintaTenue,
	}[fase]
}

/** Las dos líneas del ranking: la brecha básica (50 %, ámbar) y la evaluación externa (75 %, verde). Sin
 * etiqueta sobre el gráfico: a 25 puntos de distancia se montan; las nombra la leyenda del panel. */
export function lineasDeCorte(u: Umbrales, c: Colores, eje: "x" | "y" = "x") {
	const brecha = u.brecha_basica ?? 50
	const externa = u.evaluacion_externa ?? u.logrado
	const linea = (valor: number, color: string) => ({ [eje === "x" ? "xAxis" : "yAxis"]: valor, lineStyle: { color } })
	return {
		silent: true,
		symbol: "none",
		lineStyle: { type: "dashed", width: 1.5 },
		label: { show: false },
		data: [linea(brecha, c.aviso), linea(externa, c.exito)],
	}
}

export const etiquetaPrograma = (p: Pick<Programa, "programa" | "sede_nombre">) =>
	p.sede_nombre ? `${p.programa} · ${p.sede_nombre.replace(/^Sede\s+/i, "")}` : p.programa

/** La etiqueta del eje: si no cabe, se recorta el nombre del programa y nunca la sede (con «Contabilidad,
 * Gestión Tributaria…» de tres sedes, recortar por el final dejaba tres filas iguales). El nombre
 * entero sigue en el tooltip. `maximo` son caracteres, no píxeles: ECharts recorta además por ancho. */
export function etiquetaEje(p: Pick<Programa, "programa" | "sede_nombre">, maximo: number): string {
	const sede = p.sede_nombre ? ` · ${p.sede_nombre.replace(/^Sede\s+/i, "")}` : ""
	const cabe = Math.max(maximo - sede.length, 6)
	const nombre = p.programa.length > cabe ? `${p.programa.slice(0, cabe - 1).trimEnd()}…` : p.programa
	return nombre + sede
}

const ejeProgramas = (filas: Programa[], c: Colores, compacto: boolean) => ({
	color: c.tinta,
	fontSize: compacto ? 11 : 12,
	width: compacto ? 120 : 190,
	overflow: "truncate",
	// los datos del eje siguen siendo la etiqueta completa (única por fila); solo se acorta lo que se ve
	formatter: (_: string, i: number) => etiquetaEje(filas[i], compacto ? 19 : 30),
})


export function base(c: Colores): Opciones {
	return {
		aria: { enabled: true },
		animationDuration: 600,
		animationEasing: "cubicOut",
		animationDurationUpdate: 300,
		textStyle: { fontFamily: c.fuente, color: c.tintaSuave },
		tooltip: {
			backgroundColor: c.superficie,
			borderColor: c.borde,
			borderWidth: 1,
			padding: [8, 12],
			textStyle: { color: c.tinta, fontFamily: c.fuente, fontSize: 12 },
			extraCssText: "box-shadow: 0 8px 24px rgb(24 24 27 / 0.10); border-radius: 8px;",
		},
	}
}

function lineaUmbral(umbral: number, c: Colores, eje: "x" | "y") {
	return {
		silent: true,
		symbol: "none",
		lineStyle: { color: c.tinta, type: "dashed", width: 1.5 },
		label: {
			// en el ranking el eje ya marca el 75 %: la etiqueta se taparía con él
			show: eje === "y",
			formatter: `Evaluación externa ${umbral} %`,
			color: c.tintaSuave,
			fontSize: 11,
			position: eje === "x" ? "end" : "insideEndTop",
		},
		data: [eje === "x" ? { xAxis: umbral } : { yAxis: umbral }],
	}
}

/** Velocímetro del avance: zonas roja / ámbar / verde con los cortes de la instancia. */
export function velocimetro(
	avance: number,
	valoracion: Valoracion,
	umbrales: Umbrales,
	c: Colores,
): Opciones {
	return {
		...base(c),
		tooltip: { show: false },
		series: [
			{
				type: "gauge",
				startAngle: 200,
				endAngle: -20,
				min: 0,
				max: 100,
				splitNumber: 20,
				radius: "96%",
				center: ["50%", "60%"],
				axisLine: {
					roundCap: false,
					lineStyle: {
						width: 22,
						color: [
							[umbrales.en_proceso / 100, c.peligro],
							[umbrales.logrado / 100, c.aviso],
							[1, c.exito],
						],
					},
				},
				pointer: { length: "60%", width: 7, itemStyle: { color: c.tinta } },
				anchor: { show: true, size: 16, itemStyle: { color: c.tinta, borderColor: c.superficie, borderWidth: 3 } },
				axisTick: { show: false },
				splitLine: { show: false },
				axisLabel: {
					distance: -46,
					color: c.tintaTenue,
					fontSize: 11,
					formatter: (v: number) => ([0, umbrales.en_proceso, umbrales.logrado, 100].includes(v) ? `${v}` : ""),
				},
				// el estado escrito va en tinta: el ámbar de relleno no llega a 4,5:1 como texto
				title: { offsetCenter: [0, "58%"], fontSize: 13, fontWeight: 700, color: c.tintaSuave },
				detail: {
					valueAnimation: true,
					offsetCenter: [0, "30%"],
					formatter: (v: number) => pct(v),
					fontSize: 32,
					fontWeight: 700,
					fontFamily: c.fuenteDisplay,
					color: c.tinta,
				},
				data: [{ value: avance, name: valoracion }],
			},
		],
	}
}

const JUICIOS: [keyof Juicios, string, (c: Colores) => string][] = [
	["logrados", "Logrados", (c) => c.exito],
	["en_proceso", "En proceso", (c) => c.aviso],
	["no_logrados", "No logrados", (c) => c.peligro],
	["pendientes", "Sin valorar", (c) => c.superficie3],
]

/** Valoración diagnóstica de criterios: cuántos están logrados, en proceso, no logrados y sin valorar. */
export function valoracionDiagnostica(j: Juicios, c: Colores): Opciones {
	return {
		...base(c),
		tooltip: { ...(base(c).tooltip as object), trigger: "item", formatter: "{b}: <b>{c}</b> criterios" },
		grid: { left: 8, right: 8, top: 28, bottom: 8, containLabel: true },
		xAxis: {
			type: "category",
			data: JUICIOS.map(([, nombre]) => nombre),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: { color: c.tinta, fontWeight: 700, fontSize: 12 },
		},
		yAxis: {
			type: "value",
			minInterval: 1,
			axisLabel: { color: c.tintaTenue, fontSize: 11 },
			splitLine: { lineStyle: { color: c.rejilla } },
		},
		series: [
			{
				type: "bar",
				barMaxWidth: 72,
				itemStyle: { borderRadius: [6, 6, 0, 0] },
				label: { show: true, position: "top", color: c.tinta, fontWeight: 700, fontSize: 13 },
				data: JUICIOS.map(([clave, , color]) => ({
					value: j[clave],
					// «sin valorar» en gris medio: el gris de fondo no se vería sobre la superficie
					itemStyle: { color: clave === "pendientes" ? c.tintaTenue : color(c) },
				})),
			},
		],
	}
}

/** Ranking horizontal de programas, del más avanzado al menos, coloreado por fase y con las líneas de la
 * brecha básica y de la evaluación externa (cómo prioriza la DPGC, 3-dic-2026). */
export function rankingProgramas(
	programas: Programa[],
	umbrales: Umbrales,
	c: Colores,
	seleccionado?: string,
	compacto = false,
): Opciones {
	const filas = [...programas].sort((a, b) => b.avance - a.avance)
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const f = filas[p.dataIndex]
				const bajo = f.mas_bajo ? `<br/>Estándar más bajo: <b>${f.mas_bajo.codigo} · ${pct(f.mas_bajo.avance)}</b>` : ""
				const tipo = f.tipo === "Diagnóstica" ? `<br/>Diagnóstico${f.periodo ? ` ${f.periodo}` : ""}` : ""
				return `<b>${etiquetaPrograma(f)}</b>${tipo}<br/>${f.fase} · <b>${pct(f.avance)}</b>${bajo}`
			},
		},
		grid: { left: 8, right: 56, top: 32, bottom: 8, containLabel: true },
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
			data: filas.map(etiquetaPrograma),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: ejeProgramas(filas, c, compacto),
		},
		series: [
			{
				type: "bar",
				barMaxWidth: 22,
				showBackground: true,
				backgroundStyle: { color: c.superficie3, borderRadius: 4 },
				itemStyle: { borderRadius: 4 },
				label: {
					show: true,
					position: "right",
					formatter: (p: { value: number }) => pct(p.value),
					color: c.tinta,
					fontWeight: 700,
					fontSize: 12,
				},
				data: filas.map((f) => ({
					value: f.avance,
					itemStyle: {
						color: colorDeFase(f.fase, c),
						opacity: seleccionado && seleccionado !== f.autoevaluacion ? 0.3 : 1,
					},
				})),
				markLine: lineasDeCorte(umbrales, c),
			},
		],
	}
}

/** Barras verticales por estándar con semáforo y la línea de la evaluación externa. */
export function barrasPorEstandar(
	estandares: (AvanceEstandar & { denominacion?: string })[],
	umbral: number,
	c: Colores,
	seleccionado?: string,
): Opciones {
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const e = estandares[p.dataIndex]
				const nombre = e.denominacion ? `<br/><span style="color:${c.tintaSuave}">${e.denominacion}</span>` : ""
				return `<b>${e.codigo}</b>${nombre}<br/>${e.valoracion} · <b>${pct(e.avance)}</b>`
			},
		},
		grid: { left: 8, right: 8, top: 28, bottom: 8, containLabel: true },
		xAxis: {
			type: "category",
			data: estandares.map((e) => e.codigo),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: { color: c.tinta, fontWeight: 700, fontSize: 12 },
		},
		yAxis: {
			type: "value",
			max: 100,
			interval: 25,
			axisLabel: { formatter: "{value} %", color: c.tintaTenue, fontSize: 11 },
			splitLine: { lineStyle: { color: c.rejilla } },
		},
		series: [
			{
				type: "bar",
				barMaxWidth: 36,
				showBackground: true,
				backgroundStyle: { color: c.superficie3, borderRadius: [4, 4, 0, 0] },
				itemStyle: { borderRadius: [4, 4, 0, 0] },
				label: {
					show: true,
					position: "top",
					formatter: (p: { value: number }) => cifra(p.value, 0),
					color: c.tinta,
					fontWeight: 700,
					fontSize: 11,
				},
				data: estandares.map((e) => ({
					value: e.avance,
					itemStyle: {
						color: colorDe(e.valoracion, c),
						opacity: seleccionado && seleccionado !== e.estandar ? 0.3 : 1,
					},
				})),
				markLine: lineaUmbral(umbral, c, "y"),
			},
		],
	}
}

/** Evolución de un programa por las vueltas del ciclo: su avance en cada autoevaluación, de la más antigua a la más
 * reciente, con cada punto del color de su fase y las líneas de la brecha básica y la evaluación externa. */
export function evolucionPrograma(puntos: PuntoEvolucion[], umbrales: Umbrales, c: Colores): Opciones {
	const etiqueta = (p: PuntoEvolucion) => p.periodo ?? p.titulo
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { dataIndex: number }) => {
				const e = puntos[p.dataIndex]
				const tipo = e.tipo === "Diagnóstica" ? " · diagnóstica" : ""
				return `<b>${etiqueta(e)}</b>${tipo}<br/>${e.fase} · <b>${pct(e.avance)}</b>`
			},
		},
		grid: { left: 8, right: 24, top: 28, bottom: 8, containLabel: true },
		xAxis: {
			type: "category",
			data: puntos.map(etiqueta),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: { color: c.tinta, fontSize: 12 },
		},
		yAxis: {
			type: "value",
			min: 0,
			max: 100,
			interval: 25,
			axisLabel: { formatter: "{value} %", color: c.tintaTenue, fontSize: 11 },
			splitLine: { lineStyle: { color: c.rejilla } },
		},
		series: [
			{
				type: "line",
				symbol: "circle",
				symbolSize: 12,
				lineStyle: { color: c.tintaSuave, width: 2 },
				label: {
					show: true,
					position: "top",
					formatter: (p: { value: number }) => pct(p.value),
					color: c.tinta,
					fontWeight: 700,
					fontSize: 12,
				},
				data: puntos.map((e) => ({ value: e.avance, itemStyle: { color: colorDeFase(e.fase, c) } })),
				markLine: lineasDeCorte(umbrales, c, "y"),
			},
		],
	}
}

/** Mapa de calor programa × estándar: cada celda, el avance de ese estándar en ese programa. */
export function mapaDeCalor(programas: Programa[], umbrales: Umbrales, c: Colores, compacto = false): Opciones {
	const filas = [...programas].sort((a, b) => b.avance - a.avance)
	const codigos = [...new Set(filas.flatMap((p) => p.por_estandar.map((e) => e.codigo)))]
	const datos = filas.flatMap((p, y) =>
		p.por_estandar.map((e) => ({
			// el valor sin redondear: el color lo decide él (74,96 no es «logrado»)
			value: [codigos.indexOf(e.codigo), y, e.avance],
			// la cifra en tinta sobre verde y ámbar, en blanco sobre rojo (contrastes en main.css)
			label: { color: e.valoracion === "No logrado" ? "#ffffff" : c.tinta },
		})),
	)
	return {
		...base(c),
		tooltip: {
			...(base(c).tooltip as object),
			trigger: "item",
			formatter: (p: { value: [number, number, number] }) =>
				`<b>${etiquetaPrograma(filas[p.value[1]])}</b><br/>${codigos[p.value[0]]}: <b>${pct(p.value[2])}</b>`,
		},
		grid: { left: 8, right: 8, top: 8, bottom: 8, containLabel: true },
		xAxis: {
			type: "category",
			position: "top",
			data: codigos,
			axisTick: { show: false },
			axisLine: { show: false },
			axisLabel: { color: c.tinta, fontWeight: 700, fontSize: 12 },
			splitArea: { show: false },
		},
		yAxis: {
			type: "category",
			inverse: true,
			data: filas.map(etiquetaPrograma),
			axisTick: { show: false },
			axisLine: { show: false },
			axisLabel: ejeProgramas(filas, c, compacto),
		},
		visualMap: {
			type: "piecewise",
			show: false,
			dimension: 2,
			pieces: [
				{ min: umbrales.logrado, max: 100, color: c.exito },
				{ gt: umbrales.en_proceso, lt: umbrales.logrado, color: c.aviso },
				{ min: 0, max: umbrales.en_proceso, color: c.peligro },
			],
		},
		series: [
			{
				type: "heatmap",
				data: datos,
				label: {
					show: true,
					fontWeight: 700,
					fontSize: compacto ? 10 : 12,
					// entero hacia abajo: en una celda no cabe un decimal y nunca debe subir al corte (la cifra exacta, en el globo)
					formatter: (p: { value: [number, number, number] }) => `${Math.floor(p.value[2])}`,
				},
				itemStyle: { borderColor: c.superficie, borderWidth: compacto ? 2 : 3, borderRadius: compacto ? 4 : 6 },
				emphasis: { itemStyle: { borderColor: c.tinta, borderWidth: 2 } },
			},
		],
	}
}

/** Criterios de cada estándar por juicio, en barras apiladas (detalle de una autoevaluación). */
export function criteriosPorEstandar(
	estandares: (Juicios & { codigo: string; denominacion?: string })[],
	c: Colores,
): Opciones {
	return {
		...base(c),
		tooltip: { ...(base(c).tooltip as object), trigger: "axis", axisPointer: { type: "shadow" } },
		legend: { bottom: 0, icon: "circle", itemWidth: 10, itemHeight: 10, textStyle: { color: c.tintaSuave, fontSize: 12 } },
		grid: { left: 8, right: 8, top: 8, bottom: 36, containLabel: true },
		xAxis: {
			type: "category",
			data: estandares.map((e) => e.codigo),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: c.borde } },
			axisLabel: { color: c.tinta, fontWeight: 700, fontSize: 12 },
		},
		yAxis: {
			type: "value",
			minInterval: 1,
			axisLabel: { color: c.tintaTenue, fontSize: 11 },
			splitLine: { lineStyle: { color: c.rejilla } },
		},
		series: JUICIOS.map(([clave, nombre, color]) => ({
			name: nombre,
			type: "bar",
			stack: "criterios",
			barMaxWidth: 36,
			itemStyle: { color: color(c) },
			emphasis: { focus: "series" },
			data: estandares.map((e) => e[clave]),
		})),
	}
}

import { describe, expect, it } from "vitest"
import type { Programa } from "../api"
import type { Colores } from "./echarts"
import * as g from "./opciones"

const c: Colores = {
	exito: "verde",
	aviso: "ambar",
	peligro: "rojo",
	info: "azul",
	tinta: "tinta",
	tintaSuave: "suave",
	tintaTenue: "tenue",
	borde: "borde",
	rejilla: "rejilla",
	superficie: "blanco",
	superficie3: "gris",
	fuente: "sans",
	fuenteDisplay: "display",
}
const umbrales = { logrado: 75, en_proceso: 25 }

function programa(id: string, avance: number, valoracion: Programa["valoracion"], por: [string, number, Programa["valoracion"]][]): Programa {
	return {
		autoevaluacion: id,
		titulo: id,
		programa: `Programa ${id}`,
		programa_sede: `PS-${id}`,
		sede: "S",
		sede_nombre: "Sede Norte",
		facultad: null,
		facultad_nombre: null,
		estado: "En curso",
		iniciada: true,
		avance,
		valoracion,
		lista: avance >= 75,
		fase: avance >= 75 ? "Lista para presentarse" : avance >= 50 ? "Brecha básica superada" : "Cerrando brechas",
		tipo: "Formal",
		periodo: null,
		mas_bajo: null,
		logrados: 1,
		en_proceso: 1,
		no_logrados: 1,
		pendientes: 1,
		por_estandar: por.map(([codigo, a, v]) => ({ estandar: `X-${codigo}`, codigo, avance: a, valoracion: v })),
		por_criterio: {},
	}
}

const serie = (o: g.Opciones, i = 0) => (o as any).series[i]

describe("velocímetro", () => {
	it("pinta las zonas con los cortes que manda el servidor", () => {
		const s = serie(g.velocimetro(48.9, "En proceso", umbrales, c))
		expect(s.type).toBe("gauge")
		expect(s.axisLine.lineStyle.color).toEqual([
			[0.25, "rojo"],
			[0.75, "ambar"],
			[1, "verde"],
		])
		expect(s.data).toEqual([{ value: 48.9, name: "En proceso" }])
		expect(s.axisLabel.formatter(25)).toBe("25")
		expect(s.axisLabel.formatter(30)).toBe("")
	})
})

describe("ranking de programas", () => {
	const programas = [programa("B", 20, "No logrado", []), programa("A", 80, "Logrado", [])]
	const cortes = { ...umbrales, brecha_basica: 50, evaluacion_externa: 75 }

	it("ordena de mayor a menor y colorea por estado", () => {
		const o = g.rankingProgramas(programas, cortes, c)
		expect((o as any).yAxis.data).toEqual(["Programa A · Norte", "Programa B · Norte"])
		expect(serie(o).data.map((d: { itemStyle: { color: string } }) => d.itemStyle.color)).toEqual(["verde", "rojo"])
		expect(serie(o).markLine.data.map((d: { xAxis: number }) => d.xAxis)).toEqual([50, 75])
	})

	it("colorea por fase: el 50 % ya es brecha básica superada", () => {
		const o = g.rankingProgramas([programa("C", 50, "En proceso", []), programa("D", 49.9, "En proceso", [])], cortes, c)
		expect(serie(o).data.map((d: { itemStyle: { color: string } }) => d.itemStyle.color)).toEqual(["ambar", "rojo"])
	})

	it("atenúa los que no están elegidos", () => {
		const opacidades = serie(g.rankingProgramas(programas, cortes, c, "B")).data.map(
			(d: { itemStyle: { opacity: number } }) => d.itemStyle.opacity,
		)
		expect(opacidades).toEqual([0.3, 1])
	})
})

describe("mapa de calor", () => {
	it("una celda por programa y estándar, con la cifra legible sobre su color", () => {
		const o = g.mapaDeCalor(
			[
				programa("A", 80, "Logrado", [
					["E1", 90, "Logrado"],
					["E2", 10, "No logrado"],
				]),
			],
			umbrales,
			c,
		)
		expect((o as any).xAxis.data).toEqual(["E1", "E2"])
		expect(serie(o).data).toEqual([
			{ value: [0, 0, 90], label: { color: "tinta" } },
			{ value: [1, 0, 10], label: { color: "#ffffff" } },
		])
		expect((o as any).visualMap.pieces.map((p: { color: string }) => p.color)).toEqual(["verde", "ambar", "rojo"])
	})
})

describe("evolución por ciclo", () => {
	it("un punto por autoevaluación, en orden, coloreado por fase y con las líneas de corte en horizontal", () => {
		const cortes = { ...umbrales, brecha_basica: 50, evaluacion_externa: 75 }
		const o = g.evolucionPrograma(
			[
				{ autoevaluacion: "A", titulo: "Diagnóstico", periodo: "2026-I", tipo: "Diagnóstica", avance: 30, fase: "Cerrando brechas" },
				{ autoevaluacion: "B", titulo: "Plan", periodo: null, tipo: "Formal", avance: 80, fase: "Lista para presentarse" },
			],
			cortes,
			c,
		)
		expect((o as any).xAxis.data).toEqual(["2026-I", "Plan"])
		expect(serie(o).data).toEqual([
			{ value: 30, itemStyle: { color: "rojo" } },
			{ value: 80, itemStyle: { color: "verde" } },
		])
		expect(serie(o).markLine.data.map((d: { yAxis: number }) => d.yAxis)).toEqual([50, 75])
	})
})

describe("valoración diagnóstica y criterios", () => {
	it("la valoración diagnóstica cuenta los criterios por juicio", () => {
		const o = g.valoracionDiagnostica({ logrados: 3, en_proceso: 2, no_logrados: 1, pendientes: 4 }, c)
		expect((o as any).xAxis.data).toEqual(["Logrados", "En proceso", "No logrados", "Sin valorar"])
		expect(serie(o).data.map((d: { value: number; itemStyle: { color: string } }) => [d.value, d.itemStyle.color])).toEqual([
			[3, "verde"],
			[2, "ambar"],
			[1, "rojo"],
			[4, "tenue"],
		])
	})

	it("las barras de criterios se apilan por juicio", () => {
		const o = g.criteriosPorEstandar([{ codigo: "E1", logrados: 2, en_proceso: 1, no_logrados: 0, pendientes: 1 }], c)
		const series = (o as any).series
		expect(series.map((s: { stack: string }) => s.stack)).toEqual(["criterios", "criterios", "criterios", "criterios"])
		expect(series.map((s: { data: number[] }) => s.data[0])).toEqual([2, 1, 0, 1])
	})
})

describe("cifras sin subir al corte", () => {
	it("no redondea hacia un entero que no se alcanza", async () => {
		const { cifra, pct } = await import("./formato")
		expect(pct(49.96)).toBe("49.96 %")
		expect(pct(74.96)).toBe("74.96 %")
		expect(pct(59.66)).toBe("59.7 %")
		expect(pct(50)).toBe("50 %")
		expect(pct(49.04)).toBe("49 %")
		expect(cifra(49.9999999)).toBe("50")
		expect(cifra(74.96, 0)).toBe("74.96")
		expect(cifra(75, 0)).toBe("75")
	})
	it("no deja en 0 lo que falta cuando falta algo", async () => {
		const { cifra } = await import("./formato")
		expect(cifra(75 - 74.96)).toBe("0.04")
		expect(cifra(0)).toBe("0")
		expect(cifra(75 - 32.6957)).toBe("42.3")
	})
	it("el mapa de calor colorea con el valor sin redondear y no lo etiqueta como el corte", () => {
		const o = g.mapaDeCalor([programa("A", 74.96, "En proceso", [["E1", 74.96, "En proceso"]])], umbrales, c)
		expect(serie(o).data[0].value[2]).toBe(74.96)
		expect(serie(o).label.formatter({ value: [0, 0, 74.96] })).toBe("74")
	})
})

describe("etiquetas de programa en el eje", () => {
	const largo = { programa: "Contabilidad, Gestión Tributaria y Aduanera", sede_nombre: "Sede Juliaca" }
	it("recorta el nombre y deja siempre la sede a la vista", () => {
		const e = g.etiquetaEje(largo, 30)
		expect(e.endsWith(" · Juliaca")).toBe(true)
		expect(e).toContain("…")
		expect(e.length).toBeLessThanOrEqual(30)
	})
	it("no toca lo que cabe", () => {
		expect(g.etiquetaEje({ programa: "Medicina", sede_nombre: "Sede Lima" }, 30)).toBe("Medicina · Lima")
	})
	it("el eje conserva la etiqueta completa como dato y acorta solo al pintar", () => {
		const p = { ...programa("A", 60, "En proceso", []), ...largo }
		const o = g.rankingProgramas([p], umbrales, c) as { yAxis: { data: string[]; axisLabel: { formatter: (v: string, i: number) => string } } }
		expect(o.yAxis.data[0]).toBe("Contabilidad, Gestión Tributaria y Aduanera · Juliaca")
		expect(o.yAxis.axisLabel.formatter(o.yAxis.data[0], 0)).toMatch(/… · Juliaca$/)
	})
})

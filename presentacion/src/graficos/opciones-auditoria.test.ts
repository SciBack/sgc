import { describe, expect, it } from "vitest"
import type { AuditoriaFila, RegistroResumen, Resultado } from "../api"
import type { Colores } from "./echarts"
import * as g from "./opciones-auditoria"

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
const cortes = { alto: 90, medio: 70 }

function fila(id: string, cumplimiento: number | null, por: Record<string, Resultado> = {}, oficial = false): AuditoriaFila {
	return {
		auditoria: id, titulo: id, programa: `Programa ${id}`, sede: "S", sede_nombre: "Sede Norte", facultad: null,
		facultad_nombre: null, proceso: "P", estado: "Ejecutada", fecha_plan: null, vencida: false, lider: null,
		puntos: 0, posibles: 4, cumplimiento, conformes: 0, parciales: 0, no_conformes: 0, no_aplica: 0, pendientes: 0,
		hallazgos: 0, sin_hallazgo: 0, sin_evidencia: 0, oficial, por_registro: por,
	} as AuditoriaFila
}
const registros: RegistroResumen[] = [
	{ codigo: "A-PR-R01", procedimiento: "A-PR", nombre: "Uno", conformes: 0, parciales: 0, no_conformes: 0, no_aplica: 0, pendientes: 0 },
	{ codigo: "A-PR-R02", procedimiento: "A-PR", nombre: "Dos", conformes: 0, parciales: 0, no_conformes: 0, no_aplica: 0, pendientes: 0 },
	{ codigo: "B-PR-R01", procedimiento: "B-PR", nombre: "Tres", conformes: 0, parciales: 0, no_conformes: 0, no_aplica: 0, pendientes: 0 },
]

describe("nivel del cumplimiento", () => {
	it("sigue los cortes del servidor y no sube al corte", () => {
		expect(g.nivelDe(90, cortes)).toBe("Alto")
		expect(g.nivelDe(89.99, cortes)).toBe("Medio")
		expect(g.nivelDe(69.99, cortes)).toBe("Bajo")
		expect(g.nivelDe(null, cortes)).toBeNull()
	})
})

describe("ranking de cumplimiento", () => {
	it("ordena de mayor a menor, colorea por nivel y marca lo preliminar", () => {
		const o = g.rankingCumplimiento([fila("a", 60), fila("b", 95, {}, true), fila("c", 80)], cortes, c) as {
			yAxis: { data: string[] }
			series: { data: { value: number; itemStyle: { color: string } }[]; label: { formatter: (p: unknown) => string } }[]
		}
		expect(o.yAxis.data).toEqual(["Programa b · Norte", "Programa c · Norte", "Programa a · Norte"])
		expect(o.series[0].data.map((d) => d.itemStyle.color)).toEqual(["verde", "ambar", "rojo"])
		const etiqueta = o.series[0].label.formatter
		expect(etiqueta({ dataIndex: 0, value: 95 })).toBe("95 %")
		expect(etiqueta({ dataIndex: 1, value: 80 })).toBe("80 %*")
	})
})

describe("mapa programas × registros", () => {
	it("numera las columnas por procedimiento y pinta cada resultado", () => {
		const o = g.mapaRegistros(
			[fila("a", 50, { "A-PR-R01": "Conforme", "A-PR-R02": "Conforme parcialmente", "B-PR-R01": "No conforme" })],
			registros,
			c,
		) as { xAxis: { data: string[] }; series: { data: { value: number[] }[] }[] }
		expect(o.xAxis.data).toEqual(["1.1", "1.2", "2.1"])
		expect(o.series[0].data.map((d) => d.value[2])).toEqual([0, 1, 2])
	})

	it("una observación cuenta como conforme y lo que falta queda pendiente", () => {
		const o = g.mapaRegistros([fila("a", 100, { "A-PR-R01": "Observacion" })], registros, c) as {
			series: { data: { value: number[] }[] }[]
		}
		expect(o.series[0].data.map((d) => d.value[2])).toEqual([0, 4, 4])
	})
})

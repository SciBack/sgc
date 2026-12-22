import { describe, expect, it } from "vitest"
import type { AuditoriaFila, RegistroResumen, Resultado } from "../api"
import { agrupar, distribucion, dondeSeFalla, filtrar, indicadoresEnMeta, rotulo, total } from "./resumen"

function fila(id: string, por: Record<string, Resultado>, extra: Partial<AuditoriaFila> = {}): AuditoriaFila {
	return {
		auditoria: id, titulo: id, programa: `Programa ${id}`, sede_nombre: "Sede Norte", facultad_nombre: "Facultad A",
		proceso: "P1", periodo: "2026-II", estado: "Ejecutada", puntos: 0, posibles: 0, cumplimiento: null, oficial: false,
		indicadores_con_dato: 0, indicadores_en_meta: 0, por_registro: por, ...extra,
	} as AuditoriaFila
}
const reg = (codigo: string, nombre: string, tipo = "Registro") => ({ codigo, nombre, tipo }) as RegistroResumen
const registros = [reg("R1", "1.1. Plan ¿Existe?"), reg("R2", "1.2. Informe ¿Existe?"), reg("I1", "I01 - Cobertura: ¿alcanza la meta (mayor o igual 90)?", "Indicador")]
const filas = [
	fila("A", { R1: "Conforme", R2: "No conforme", I1: "No conforme" }, { puntos: 1, posibles: 2, indicadores_con_dato: 1 }),
	fila("B", { R1: "Observacion", R2: "Conforme parcialmente", I1: "Conforme" }, {
		puntos: 9, posibles: 10, facultad_nombre: null, sede_nombre: "Sede Sur", estado: "Verificada", oficial: true,
		indicadores_con_dato: 1, indicadores_en_meta: 1,
	}),
	fila("C", {}, { estado: "Anulada", puntos: 0, posibles: 5 }),
]

describe("resumen de la portada", () => {
	it("suma puntos en vez de promediar porcentajes, y no cuenta las anuladas", () => {
		const t = total(filtrar(filas, {}, registros))
		expect([t.auditorias, t.puntos, t.posibles, t.oficiales]).toEqual([2, 10, 12, 1])
		expect(t.cumplimiento).toBeCloseTo(83.33, 1) // el promedio de 50 % y 90 % sería 70 %
	})
	it("filtra, y puede dejar fuera la dimensión del propio gráfico", () => {
		expect(filtrar(filas, { sede: "Sur" }, registros).map((a) => a.auditoria)).toEqual(["B"])
		expect(filtrar(filas, { sede: "Sur" }, registros, "sede")).toHaveLength(2)
		expect(filtrar(filas, { registro: "R1" }, registros).map((a) => a.auditoria)).toEqual(["B"])
		expect(filtrar(filas, { registro: "I1" }, registros).map((a) => a.auditoria)).toEqual(["A"])
	})
	it("agrupa con lo más bajo primero y nombra lo que no tiene facultad", () => {
		expect(agrupar(filtrar(filas, {}, registros), "facultad").map((g) => g.nombre)).toEqual(["Facultad A", "Sin facultad"])
	})
	it("cuenta los resultados sin mezclar los indicadores", () => {
		expect(distribucion(filas, registros)).toEqual({ conformes: 1, observaciones: 1, parciales: 1, no_conformes: 1 })
	})
	it("ordena las fallas por gravedad y separa los indicadores", () => {
		expect(dondeSeFalla(filas, registros).map((p) => [p.codigo, p.no_conformes, p.parciales, p.observaciones])).toEqual([
			["R2", 1, 1, 0],
			["R1", 0, 0, 1],
		])
		expect(indicadoresEnMeta(filas, registros)).toEqual([
			{ codigo: "I1", nombre: "I01 Cobertura", en_meta: 1, con_dato: 2, porcentaje: 50 },
		])
	})
	it("rotula el registro sin la pregunta, la fase ni el hito", () => {
		const r = (nombre: string) => rotulo({ codigo: "x", nombre })
		expect(r("2.1. Preparación de la evaluación – Hito 2 ¿El programa tenía listos los instrumentos?")).toBe("2.1 Preparación de la evaluación")
		expect(r("1.4 (E) Examen. ¿Tiene tabla?")).toBe("1.4 Examen")
		expect(r("2.3 EJECUTAR · Grupos focales programados")).toBe("2.3 Grupos focales programados")
		expect(r("1.5 ¿Plan aprobado por el Consejo?")).toBe("1.5 Plan aprobado por el Consejo")
		expect(r("Calendario anual")).toBe("Calendario anual")
	})
})

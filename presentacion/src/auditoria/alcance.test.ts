import { describe, expect, it } from "vitest"
import type { GrupoDeAlcance, PuntoDeAlcance } from "../api"
import { faltaEnAlcance, pedidoDeAlcance, resumenDeAlcance } from "./alcance"

const punto = (codigo: string, extra: Partial<PuntoDeAlcance> = {}): PuntoDeAlcance => ({
	clave: `Registro|${codigo}`, tipo: "Registro", codigo, nombre: codigo, evalua: true, evidencia_obligatoria: false,
	valor_meta: null, sentido: null, origen: { evidencia_obligatoria: false, valor_meta: null, sentido: null }, ...extra,
})
const indicador = (valor_meta: number | null): PuntoDeAlcance =>
	punto("I01", { clave: "Indicador|I01", tipo: "Indicador", valor_meta, sentido: "Mayor o igual",
		origen: { evidencia_obligatoria: false, valor_meta: 90, sentido: "Mayor o igual" } })
const grupo = (...puntos: PuntoDeAlcance[]): GrupoDeAlcance => ({ id: "P1", titulo: "P1", origen: "ficha", puntos })

describe("alcance de una auditoría", () => {
	it("sin cambios no pide nada", () => {
		expect(pedidoDeAlcance([grupo(punto("R01"), indicador(90))])).toEqual({})
		expect(pedidoDeAlcance([grupo(punto("R01"))], true)).toEqual({ P1: [] })
		expect(resumenDeAlcance(grupo(punto("R01"), indicador(90)))).toBe("Los 2 puntos")
	})
	it("manda solo lo que se aparta de la ficha", () => {
		const g = grupo(punto("R01", { evalua: false }), punto("R02", { evidencia_obligatoria: true }), punto("R03"), indicador(80))
		expect(pedidoDeAlcance([g])).toEqual({ P1: [
			{ clave: "Registro|R01", evalua: false, evidencia_obligatoria: false },
			{ clave: "Registro|R02", evalua: true, evidencia_obligatoria: true },
			{ clave: "Indicador|I01", evalua: true, evidencia_obligatoria: false, valor_meta: 80, sentido: "Mayor o igual" },
		] })
		expect(resumenDeAlcance(g)).toBe("3 de 4 puntos · 1 meta cambiada · 1 exigencia de evidencia cambiada")
	})
	it("dice qué falta", () => {
		expect(faltaEnAlcance([grupo(punto("R01", { evalua: false }))])).toContain("al menos un punto")
		expect(faltaEnAlcance([grupo(punto("R01"), indicador(null))])).toContain("meta")
		expect(faltaEnAlcance([grupo(punto("R01"), indicador(0))])).toBeNull()
	})
})

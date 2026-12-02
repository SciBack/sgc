import { afterEach, describe, expect, it, vi } from "vitest"
import { api, enDesk, ErrorApi } from "./api"

function responder(status: number, cuerpo: unknown = {}) {
	const fetchFalso = vi.fn(async () => new Response(JSON.stringify(cuerpo), { status }))
	vi.stubGlobal("fetch", fetchFalso)
	return fetchFalso
}

afterEach(() => vi.unstubAllGlobals())

describe("cliente de sgc.api.v1", () => {
	it("pide el tablero por GET a la API versionada y sin filtros vacíos", async () => {
		const f = responder(200, { message: { umbral: 75 } })
		const r = await api.tablero({ sede: "SEDE-X", estandar: undefined })
		expect(r).toEqual({ umbral: 75 })
		const [url, opciones] = f.mock.calls[0] as unknown as [string, RequestInit]
		expect(url).toBe("/api/method/sgc.api.v1.acreditacion.tablero?sede=SEDE-X")
		expect(opciones.method ?? "GET").toBe("GET")
		expect(opciones.credentials).toBe("same-origin")
	})

	it("traduce la falta de permiso a un mensaje para la persona", async () => {
		responder(403)
		await expect(api.detalle("AE-1")).rejects.toMatchObject({
			estado: 403,
			message: "No tiene permiso para ver esta información.",
		})
	})

	it("cualquier otro fallo es un ErrorApi, no una excepción sin explicar", async () => {
		responder(500)
		await expect(api.tablero()).rejects.toBeInstanceOf(ErrorApi)
	})

	it("todo lo que hace la capa tiene su camino en el Desk", () => {
		expect(enDesk.inicio).toBe("/desk/sgc")
		expect(enDesk.autoevaluacion("AE 1")).toBe("/desk/autoevaluacion/AE%201")
	})
})

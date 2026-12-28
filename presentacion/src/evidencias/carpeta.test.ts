import { describe, expect, it } from "vitest"
import type { CriterioMatriz, FilaEvidencia, PromedioEstandar } from "../api"
import { destinoDe, proponer } from "./carpeta"

const fila = (id: string, codigo: string) => ({ fila: id, codigo }) as FilaEvidencia
const criterio = (codigo: string, estandar: string, ...evs: string[]) =>
	({
		valoracion: `v${codigo}`,
		codigo,
		estandar,
		evidencias: evs.map((e) => fila(`${codigo}/${e}`, e)),
	}) as CriterioMatriz
const criterios = [
	criterio("1.2", "M-E1", "EV2"),
	criterio("1.3", "M-E1", "EV3", "EV4", "EV5", "EV6"),
	criterio("1.5", "M-E1", "EV8*"),
	criterio("2.1", "M-E2", "EV8"),
	criterio("2.4", "M-E2", "EV9"),
	criterio("2.5", "M-E2", "EV9"),
	criterio("2.7", "M-E2", "EV10"),
	criterio("4.1", "M-E4", "EV20", "EV24"),
	criterio("4.5", "M-E4", "EV26"),
	criterio("10.2", "M-E10", "EV50"),
]
const estandares = ["E1", "E2", "E4", "E10"].map((c) => ({ codigo: c, estandar: `M-${c}` }) as PromedioEstandar)
const a = (ruta: string) => destinoDe(ruta, criterios, estandares)?.fila ?? null

describe("a qué evidencia va cada archivo", () => {
	it("lee criterio y evidencia en el nombre de la carpeta", () => {
		expect(a("Autoevaluación/ESTANDAR 1/C1.2. EV2. Hoja de vida/LIMA/cv.pdf")).toBe("1.2/EV2")
		expect(a("ESTANDAR 1/C1.3. EV6. Informes de evaluación/2024/informe.pdf")).toBe("1.3/EV6")
		expect(a("ESTANDAR 1/C1.5.EV8º. Satisfacción de estudiantes/r.pdf")).toBe("1.5/EV8*")
		expect(a("ESTANDAR 2/C2.4-5. EV9. Silabos/s.pdf")).toBe("2.4/EV9")
		expect(a("ESTANDAR 4/C4.5. EV.26. Plan de Capacitación docente/p.pdf")).toBe("4.5/EV26")
		expect(a("ESTANDAR 10/C10.2 EV50. Procesos del SGC/p.pdf")).toBe("10.2/EV50")
	})
	it("sin evidencia, vale el criterio si solo pide una", () => {
		expect(a("ESTANDAR 2/C2.7/tabla.xlsx")).toBe("2.7/EV10")
		expect(a("E2/2.7/tabla.xlsx")).toBe("2.7/EV10")
		expect(a("ESTANDAR 1/Criterio 1.3/plan.pdf")).toBeNull()
	})
	it("sin criterio, vale la evidencia si es única en su estándar", () => {
		expect(a("LIMA/E4/EV20/cv.pdf")).toBe("4.1/EV20")
		expect(a("E2/EV9/s.pdf")).toBeNull() // está en 2.4 y en 2.5
		expect(a("E2/EV8/s.pdf")).toBe("2.1/EV8")
	})
	it("no adivina", () => {
		expect(a("ESTANDAR 1/CV cuerpo directivo/cv.pdf")).toBeNull()
		expect(a("Reporte 2024.2025.pdf")).toBeNull()
		expect(a("ESTANDAR 1/Nivel 2/x.pdf")).toBeNull()
	})
	it("aparta lo de otra sede, lo muy grande y lo que no es un documento", () => {
		const m = { criterios, estandares, limite_mb: 50 }
		const p = (ruta: string, bytes = 10) => proponer({ ruta, bytes }, m, "Campus Lima", ["Campus Lima", "Campus Juliaca"])
		expect(p("C2.4. EV9. Silabos/Juliaca/s.pdf")).toMatchObject({ descarte: "otra_sede", destino: { fila: "2.4/EV9" } })
		expect(p("C2.4. EV9. Silabos/Lima/s.pdf").descarte).toBeNull()
		expect(p("C2.4. EV9. Silabos/s.zip", 60 * 1024 * 1024).descarte).toBe("grande")
		expect(p("C1.5.EV8º/Abrir bloc.onetoc2").descarte).toBe("basura")
		expect(p("C2.4. EV9/~$silabo.docx").descarte).toBe("basura")
	})
})

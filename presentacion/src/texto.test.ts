import { describe, expect, it } from "vitest"
import { segun } from "./texto"

describe("segun", () => {
	it("elige singular, plural o el texto para cero", () => {
		expect(segun(1, "1 planificada", "9 planificadas", "ninguna planificada")).toBe("1 planificada")
		expect(segun(9, "1 planificada", "9 planificadas", "ninguna planificada")).toBe("9 planificadas")
		expect(segun(0, "1 planificada", "0 planificadas", "ninguna planificada")).toBe("ninguna planificada")
		expect(segun(0, "uno", "varios")).toBe("varios")
	})
})

/**
 * Cifras de avance para la pantalla. Los cortes del SGC son números enteros (50 %, 75 %), así que el redondeo nunca
 * puede subir una cifra a un entero que no alcanza: 49,96 no es «50 %» (se vería en rojo con la cifra del corte).
 * Cuando eso pasaría, se muestra un decimal más.
 */
export function cifra(v: number, decimales = 1): string {
	const f = 10 ** decimales
	const r = Math.round(v * f) / f
	if (Number.isInteger(r) && r > v && decimales < 4) return cifra(v, decimales + 1)
	return String(r)
}

export const pct = (v: number, decimales = 1) => `${cifra(v, decimales)} %`

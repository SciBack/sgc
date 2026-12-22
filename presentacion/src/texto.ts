/** Texto para comparar en los buscadores: en minúsculas y sin tildes («Ingeniería» = «ingenieria»). */
export const sinTildes = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim()

// Concordancia de número en los textos de la capa («1 autoevaluación», «9 autoevaluaciones»).
export function segun(n: number, una: string, varias: string, ninguna = varias): string {
	if (n === 0) return ninguna
	return n === 1 ? una : varias
}

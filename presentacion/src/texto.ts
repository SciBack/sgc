// Concordancia de número en los textos de la capa («1 autoevaluación», «9 autoevaluaciones»).
export function segun(n: number, una: string, varias: string, ninguna = varias): string {
	if (n === 0) return ninguna
	return n === 1 ? una : varias
}

// A qué evidencia esperada va cada archivo de una carpeta, por los nombres de sus carpetas: «ESTANDAR 1 / C1.2. EV2. Hoja
// de vida / Lima / cv.pdf» → criterio 1.2, EV2. Solo propone: la persona ve la lista y corrige antes de subir. Un código
// de evidencia se repite en varios criterios (EV13 está en 3.1, 3.2 y 3.3), así que sin criterio solo vale si es único.
import type { CriterioMatriz, PromedioEstandar } from "../api"
import { sinTildes } from "../texto"

export interface Destino {
	valoracion: string
	fila: string
}
export type Descarte = "otra_sede" | "grande" | "basura"
export interface Propuesta {
	destino: Destino | null
	descarte: Descarte | null
}

const BASURA = /^(\.|~\$|thumbs\.db$|desktop\.ini$)|\.(one|onetoc2|tmp|lnk)$/i
const EVIDENCIA = /(?:^|[^a-z])ev\s*\.?\s*0*(\d{1,3})(?!\d)/
const CRITERIO = /(?:^|^c\s*\.?\s*|[^a-z0-9.]c\s*\.?\s*|criterio\s*)(\d{1,2}\.\d{1,2})(?![\d])/
const ESTANDAR = /^(?:estandar|est|e)\s*[._-]?\s*0*(\d{1,2})(?!\d|\.\d)/

const numero = (codigo: string) => /\d+/.exec(codigo)?.[0]?.replace(/^0+/, "") ?? codigo
const ultimaPalabra = (t: string) => sinTildes(t).split(/\s+/).at(-1) ?? ""

function hallar(tramos: string[], patron: RegExp): string | null {
	for (const t of tramos) {
		const m = patron.exec(t)
		if (m) return m[1] ?? null
	}
	return null
}

export function destinoDe(ruta: string, criterios: CriterioMatriz[], estandares: PromedioEstandar[]): Destino | null {
	// Del tramo más hondo (el propio archivo) al más general.
	const tramos = ruta.split("/").map(sinTildes).reverse()
	const carpetas = tramos.slice(1)
	const ev = hallar(carpetas, EVIDENCIA) ?? hallar(tramos.slice(0, 1), EVIDENCIA)
	const criterio = hallar(carpetas, CRITERIO) ?? hallar(tramos.slice(0, 1), CRITERIO)
	const estandar = hallar(carpetas, ESTANDAR)
	if (!ev && !criterio) return null
	const delEstandar = estandar ? estandares.find((e) => numero(e.codigo) === estandar)?.estandar : undefined
	const posibles = criterio
		? criterios.filter((c) => c.codigo === criterio)
		: delEstandar
			? criterios.filter((c) => c.estandar === delEstandar)
			: criterios
	const filas = posibles.flatMap((c) =>
		c.evidencias.filter((e) => !ev || numero(e.codigo) === ev).map((e) => ({ valoracion: c.valoracion, fila: e.fila })),
	)
	return filas.length === 1 ? (filas[0] ?? null) : null
}

/** `sede` es la de la autoevaluación; `sedes`, todas: una carpeta «Juliaca» no va en la autoevaluación de Lima. */
export function proponer(
	archivo: { ruta: string; bytes: number },
	matriz: { criterios: CriterioMatriz[]; estandares: PromedioEstandar[]; limite_mb: number },
	sede: string | null,
	sedes: string[],
): Propuesta {
	const tramos = archivo.ruta.split("/")
	if (BASURA.test(tramos.at(-1) ?? "") || archivo.bytes === 0) return { destino: null, descarte: "basura" }
	const destino = destinoDe(archivo.ruta, matriz.criterios, matriz.estandares)
	if (archivo.bytes > matriz.limite_mb * 1024 * 1024) return { destino, descarte: "grande" }
	const propia = sede ? ultimaPalabra(sede) : ""
	const ajenas = new Set(sedes.map(ultimaPalabra).filter((s) => s && s !== propia))
	const carpetas = tramos.slice(0, -1).map((t) => sinTildes(t))
	const otra = Boolean(propia) && carpetas.some((c) => ajenas.has(ultimaPalabra(c)))
	return { destino, descarte: otra ? "otra_sede" : null }
}

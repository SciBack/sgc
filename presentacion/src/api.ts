// Cliente de la API de la capa (sgc.api.v1). Solo lectura por GET con la sesión del Desk: los permisos,
// umbrales y estados los decide el servidor (política: docs/desarrollo/nativo-frappe.md).

export type Valoracion = "Logrado" | "En proceso" | "No logrado" | "Sin empezar"
// En qué punto del ciclo de acreditación está un programa (lo decide el servidor con sus cortes).
export type Fase = "Lista para presentarse" | "Brecha básica superada" | "Cerrando brechas" | "Sin empezar"
export type Juicio = "Logrado" | "En proceso" | "No logrado" | "No aplica" | "Sin valorar"

export interface Programa {
	autoevaluacion: string
	titulo: string
	programa: string
	programa_sede: string | null
	sede: string | null
	sede_nombre: string | null
	facultad: string | null
	facultad_nombre: string | null
	estado: string
	iniciada: boolean
	avance: number
	valoracion: Valoracion
	lista: boolean
	fase: Fase
	tipo: "Formal" | "Diagnóstica"
	periodo: string | null
	mas_bajo: { codigo: string; avance: number; valoracion: Valoracion } | null
	logrados: number
	en_proceso: number
	no_logrados: number
	pendientes: number
	por_estandar: AvanceEstandar[]
	por_criterio: Record<string, Juicio>
}

export interface Criterio {
	criterio: string
	codigo: string
	estandar: string
	estandar_codigo: string
	denominacion: string
	logrados: number
	en_proceso: number
	no_logrados: number
	pendientes: number
}

export interface AvanceEstandar {
	estandar: string
	codigo: string
	avance: number
	valoracion: Valoracion
}

export interface PromedioEstandar extends AvanceEstandar {
	denominacion: string
}

export interface Umbrales {
	logrado: number
	en_proceso: number
	brecha_basica?: number
	evaluacion_externa?: number
}

export interface Modelo {
	marco: string
	ente: string | null
	nombre: string
	version: string | null
}

export interface Juicios {
	logrados: number
	en_proceso: number
	no_logrados: number
	pendientes: number
}

export interface Opcion {
	value: string
	label: string
}

/** Una vuelta del ciclo de un programa: una de sus autoevaluaciones iniciadas. */
export interface PuntoEvolucion {
	autoevaluacion: string
	titulo: string
	periodo: string | null
	tipo: "Formal" | "Diagnóstica"
	avance: number
	fase: Fase
}

export interface Tablero {
	umbral: number
	umbrales: Umbrales
	modelos: Modelo[]
	resumen: Juicios & {
		autoevaluaciones: number
		iniciadas: number
		promedio: number
		valoracion: Valoracion
		listas: number
		brecha_superada: number
		estandares: number
		criterios: number
	}
	programas: Programa[]
	estandares: PromedioEstandar[]
	criterios: Criterio[]
	filtros: { sedes: Opcion[]; facultades: Opcion[]; estandares: Opcion[]; periodos: Opcion[] }
	/** Por programa y sede, sus autoevaluaciones iniciadas de la más antigua a la más reciente. */
	evolucion: Record<string, PuntoEvolucion[]>
}

export interface Estandar {
	estandar: string
	codigo: string
	denominacion: string
	avance: number
	valoracion: Valoracion
	criterios: number
	logrados: number
	en_proceso: number
	no_logrados: number
	pendientes: number
	nivel_propuesto: string | null
	nivel: string | null
}

export interface Detalle {
	autoevaluacion: string
	titulo: string
	estado: string
	programa_sede: string | null
	avance: number
	valoracion: Valoracion
	umbral: number
	umbrales: Umbrales
	estandares: Estandar[]
	/** El presidente del comité de autoevaluación del programa en su sede, si lo hay. */
	responsable_calidad: string | null
}

export class ErrorApi extends Error {
	constructor(
		message: string,
		readonly estado: number,
	) {
		super(message)
	}
}

async function leer<T>(metodo: string, parametros: Record<string, string | undefined> = {}): Promise<T> {
	const consulta = new URLSearchParams()
	for (const [clave, valor] of Object.entries(parametros)) if (valor) consulta.set(clave, valor)
	const respuesta = await fetch(`/api/method/sgc.api.v1.${metodo}?${consulta}`, {
		headers: { Accept: "application/json" },
		credentials: "same-origin",
	})
	if (respuesta.status === 401 || respuesta.status === 403) {
		throw new ErrorApi("No tiene permiso para ver esta información.", respuesta.status)
	}
	if (!respuesta.ok) throw new ErrorApi("El servidor no respondió como se esperaba.", respuesta.status)
	return ((await respuesta.json()) as { message: T }).message
}

export const api = {
	tablero: (filtros: { periodo?: string; sede?: string; facultad?: string; estandar?: string } = {}) =>
		leer<Tablero>("acreditacion.tablero", filtros),
	detalle: (autoevaluacion: string) => leer<Detalle>("acreditacion.detalle", { autoevaluacion }),
}

// Enlaces al Desk: todo lo que hace la capa también se hace allí (regla 4 de la política).
export const enDesk = {
	inicio: "/desk/sgc",
	autoevaluacion: (nombre: string) => `/desk/autoevaluacion/${encodeURIComponent(nombre)}`,
	informePorEstandar: (nombre: string) =>
		`/desk/query-report/Avance por Estandar?autoevaluacion=${encodeURIComponent(nombre)}`,
}

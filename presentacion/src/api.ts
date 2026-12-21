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

// ---- Auditoría interna (1.17.0): sgc.api.v1.auditoria ----

/** Resultado de un punto de la lista de verificación. «Conforme parcialmente» vale medio punto (propuesta 1.17.0). */
export type Resultado = "Conforme" | "Conforme parcialmente" | "No conforme" | "Observacion" | "No aplica" | "Pendiente"
export type EstadoAuditoria =
	| "Planificada"
	| "En ejecucion"
	| "Ejecutada"
	| "Verificada"
	| "Informe emitido"
	| "Cerrada"
	| "Anulada"
export type Nivel = "Alto" | "Medio" | "Bajo"

/** Los cortes del cumplimiento los decide el servidor (configuración de la instancia), no la pantalla. */
export interface UmbralesAuditoria {
	alto: number
	medio: number
}

interface Conteos {
	conformes: number
	parciales: number
	no_conformes: number
	no_aplica: number
	pendientes: number
}

export interface AuditoriaFila extends Conteos {
	auditoria: string
	titulo: string
	programa: string
	sede: string | null
	sede_nombre: string | null
	facultad: string | null
	facultad_nombre: string | null
	proceso: string
	estado: EstadoAuditoria
	fecha_plan: string | null
	vencida: boolean
	lider: string | null
	lider_usuario: string | null
	/** Puntos: Conforme 1, parcial 0,5, No conforme 0; «No aplica» y lo pendiente no cuentan. */
	puntos: number
	posibles: number
	/** puntos / posibles × 100; null si aún no hay ningún punto evaluado. */
	cumplimiento: number | null
	hallazgos: number
	/** Puntos «No conforme» que no generaron hallazgo: lo que el auditor dejó sin registrar. */
	sin_hallazgo: number
	/** Puntos conformes (total o parcial) sin evidencia adjunta. */
	sin_evidencia: number
	/** El resultado es oficial cuando el informe de la auditoría está aprobado; antes es preliminar. */
	oficial: boolean
	por_registro: Record<string, Resultado>
	/** 1.18.0: plazo, modalidad, dependencia dueña del proceso e indicadores contra su meta. */
	fecha_limite: string | null
	estado_plazo: string | null
	modalidad: string | null
	dependencia: string | null
	dependencia_nombre: string | null
	indicadores_con_dato: number
	indicadores_en_meta: number
	/** 1.20.0: periodo, días hasta la fecha límite (negativo: vencida), devolución y procedimientos auditados. */
	periodo: string | null
	dias: number | null
	devuelta: boolean
	motivo_devolucion: string | null
	procedimientos: string[]
}

export interface RegistroResumen extends Conteos {
	codigo: string
	procedimiento: string
	nombre: string
}

export interface TableroAuditoria {
	umbrales: UmbralesAuditoria
	programa_auditoria: { codigo: string; titulo: string; periodo: string | null; estado: string } | null
	resumen: Conteos & {
		auditorias: number
		Planificada: number
		"En ejecucion": number
		Ejecutada: number
		Verificada: number
		"Informe emitido": number
		Cerrada: number
		Anulada: number
		vencidas: number
		indicadores_con_dato: number
		indicadores_en_meta: number
		evaluadas: number
		puntos: number
		posibles: number
		cumplimiento: number | null
		hallazgos: number
		hallazgos_abiertos: number
		nc_sin_escalar: number
		sin_hallazgo: number
		sin_evidencia: number
	}
	auditorias: AuditoriaFila[]
	registros: RegistroResumen[]
	hallazgos: {
		por_tipo: Record<string, number>
		total: number
		no_conformidades: number
		escalados: number
		acciones: number
		eficaces: number
		cerrados: number
	}
	auditores: {
		usuario: string
		nombre: string
		asignadas: number
		planificadas: number
		en_ejecucion: number
		terminadas: number
		vencidas: number
	}[]
	/** Cumplimiento por la unidad dueña del proceso auditado (suma de puntos). */
	por_dependencia: {
		dependencia: string | null
		nombre: string
		auditorias: number
		evaluadas: number
		oficiales: number
		puntos: number
		posibles: number
		cumplimiento: number | null
		indicadores_con_dato: number
		indicadores_en_meta: number
	}[]
	filtros: {
		programas_auditoria: Opcion[]
		procesos: Opcion[]
		sedes: Opcion[]
		facultades: Opcion[]
		modalidades: Opcion[]
		estados: Opcion[]
	}
}

export interface PuntoLista {
	orden: number
	codigo: string
	procedimiento: string
	nombre: string
	pregunta: string
	resultado: Resultado
	observacion: string | null
	/** Tiene evidencia enlazada o descrita. */
	evidencia: boolean
	sin_evidencia: boolean
	hallazgo: string | null
	lista: string
	/** 1.18.0: Pregunta, Registro (de la ficha) o Indicador (se mide contra la meta; no suma puntos). */
	tipo: "Pregunta" | "Registro" | "Indicador"
	valor_obtenido: number | null
	meta: number | null
}

export interface DetalleAuditoria extends Omit<AuditoriaFila, "por_registro"> {
	nivel: Nivel | null
	umbrales: UmbralesAuditoria
	periodo: string | null
	programa_auditoria: string | null
	equipo: { nombre: string; rol: string }[]
	registros: PuntoLista[]
	hallazgos_lista: { hallazgo: string; tipo: string; registro: string | null; estado: string; no_conformidad: string | null }[]
}

// ---- Inicio por perfil y bandeja de auditoría (1.20.0) ----
export type Perfil = "dpgc" | "auditor" | "calidad"
export type Grupo = "atender" | "verificacion" | "cerradas" | "otras"
export type Accion = "Iniciar" | "Continuar" | "Ver"

export interface FilaBandeja extends Omit<AuditoriaFila, "por_registro"> {
	accion: Accion
	grupo: Grupo
	mia?: boolean
}

export interface GrupoResultado {
	nombre: string
	auditorias: number
	puntos: number
	posibles: number
	cumplimiento: number | null
	indicadores_con_dato: number
	indicadores_en_meta: number
}

export interface Resultados extends GrupoResultado {
	no_conformes: number
	por_programa: GrupoResultado[]
	por_tipo: GrupoResultado[]
	por_modalidad: GrupoResultado[]
}

export interface Seguimiento {
	total: number
	por_estado: Record<string, number>
	nc_abiertas: number
}

export interface InicioAuditoria {
	usuario: { nombre: string; perfiles: Perfil[] }
	hoy: string
	dias_aviso: number
	umbrales: UmbralesAuditoria
	alertas: { tipo: "Devuelta" | "Vencida" | "Por vencer" | "Finalizada"; auditoria: string; texto: string }[]
	dpgc: {
		por_estado: Record<EstadoAuditoria, number>
		vencidas: number
		devueltas: number
		por_vencer: FilaBandeja[]
		verificacion: { usuario: string; nombre: string; finalizadas: number; verificadas: number }[]
		resultados: Resultados
		seguimiento: Seguimiento
		filtros: { periodos: string[]; programas: string[]; modalidades: string[] }
	} | null
	auditor: { asignadas: number; en_ejecucion: number; devueltas: number; vencidas: number; plazos: FilaBandeja[] } | null
	calidad: {
		informes: { informe: string; auditoria: string; titulo: string; estado: string; fecha: string | null }[]
		resultados: Resultados
		seguimiento: Seguimiento
	} | null
}

export interface Bandeja {
	hoy: string
	dias_aviso: number
	dpgc: boolean
	solo_mias: boolean
	auditorias: FilaBandeja[]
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
	auditorias: (
		filtros: {
			programa_auditoria?: string
			proceso?: string
			sede?: string
			facultad?: string
			estado?: string
			modalidad?: string
		} = {},
	) => leer<TableroAuditoria>("auditoria.tablero", filtros),
	auditoria: (auditoria: string) => leer<DetalleAuditoria>("auditoria.detalle", { auditoria }),
	inicioAuditoria: (filtros: { periodo?: string; programa?: string; modalidad?: string } = {}) =>
		leer<InicioAuditoria>("auditoria.inicio", filtros),
	bandeja: (soloMias = false) => leer<Bandeja>("auditoria.bandeja", { solo_mias: soloMias ? "1" : undefined }),
}

// Enlaces al Desk: todo lo que hace la capa también se hace allí (regla 4 de la política).
export const enDesk = {
	inicio: "/desk/sgc",
	autoevaluacion: (nombre: string) => `/desk/autoevaluacion/${encodeURIComponent(nombre)}`,
	auditoria: (nombre: string) => `/desk/auditoria/${encodeURIComponent(nombre)}`,
	hallazgos: "/desk/hallazgo-auditoria",
	informe: (nombre: string) => `/desk/informe-auditoria/${encodeURIComponent(nombre)}`,
	listaDeVerificacion: (auditoria: string) => `/desk/lista-verificacion?auditoria=${encodeURIComponent(auditoria)}`,
	informePorEstandar: (nombre: string) =>
		`/desk/query-report/Avance por Estandar?autoevaluacion=${encodeURIComponent(nombre)}`,
}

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
	/** 1.24.0: «Registro», «Indicador» o «Pregunta»; las observaciones van también dentro de `conformes`. */
	tipo?: string
	observaciones?: number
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

// ---- Ejecución de una auditoría (1.21.0): sgc.api.v1.ejecucion ----
export interface PuntoEjecucion {
	lista: string
	fila: string
	procedimiento: string
	orden: number
	tipo: "Registro" | "Indicador" | "Pregunta"
	codigo: string
	nombre: string
	pregunta: string
	resultado: "" | Exclude<Resultado, "Pendiente">
	notas: string
	evidencia_vista: string
	evidencia: { nombre: string; titulo: string; url: string | null } | null
	evidencia_obligatoria: boolean
	sensible: boolean
	devuelto: boolean
	editable: boolean
	hallazgo: string | null
	calculo: "Valor directo" | "Porcentaje (V1/V2)" | "" | null
	variable_1: string | null
	valor_v1: number | null
	variable_2: string | null
	valor_v2: number | null
	valor_obtenido: number | null
	meta: number | null
	sentido: "Mayor o igual" | "Menor o igual" | "Igual" | "" | null
}

export interface Ejecucion {
	auditoria: {
		nombre: string
		titulo: string
		programa: string
		sede: string | null
		modalidad: string | null
		periodo: string | null
		proceso: string | null
		procedimientos: string[]
		estado: EstadoAuditoria
		fecha_limite: string | null
		dias: number | null
		devuelta: boolean
		motivo_devolucion: string | null
		equipo: { nombre: string; rol: string }[]
	}
	puede: { iniciar: boolean; editar: boolean; finalizar: boolean; enviar_informe: boolean }
	nota_minima: number
	umbrales: UmbralesAuditoria
	puntos: PuntoEjecucion[]
	hallazgos: { hallazgo: string; tipo: string; descripcion: string | null; estado: string; codigo: string | null }[]
	resumen: {
		puntos: number
		posibles: number
		cumplimiento: number | null
		indicadores_con_dato: number
		indicadores_en_meta: number
		evaluados: number
		total: number
	}
	pendientes: { lista: string; fila: string; codigo: string; motivo: string }[]
	/** 1.22.0: el informe de la auditoría verificada. */
	informe: { nombre: string; estado: string; conclusiones: string; observaciones: string } | null
}

// ---- Verificación y cierre (1.22.0): sgc.api.v1.verificacion ----
export type GrupoVerificacion = "pendientes" | "verificadas" | "devueltas" | "cerradas"
export type AccionVerificacion = "verificar" | "devolver" | "aprobar_informe" | "devolver_informe" | "cerrar" | "reabrir"
export interface FilaVerificacion extends AuditoriaFila {
	grupo: GrupoVerificacion
	paso: "esperando_informe" | "informe_devuelto" | "aprobar_informe" | "cerrar" | null
	verificado_por: string | null
	informe: { nombre: string; estado: string; conclusiones: string | null; resumen: string | null; observaciones: string | null } | null
	acciones: AccionVerificacion[]
}
export interface Verificacion {
	dpgc: boolean
	puntos: { campo: string; etiqueta: string }[]
	periodos: string[]
	auditorias: FilaVerificacion[]
}

// ---- Resultados por proceso y carga de los auditores (1.23.0): sgc.api.v1.resultados ----
export interface ResultadoAuditoria {
	auditoria: string
	etiqueta: string
	programa: string
	sede_nombre: string | null
	estado: EstadoAuditoria
	oficial: boolean
	periodo: string | null
	fecha_fin: string | null
	puntos: number
	posibles: number
	cumplimiento: number | null
	conformes: number
	parciales: number
	no_conformes: number
	no_aplica: number
	indicadores_con_dato: number
	indicadores_en_meta: number
}
export interface IndicadorPorGrupo {
	codigo: string
	nombre: string
	meta: number | null
	por_auditoria: Record<string, { valor: number | null; resultado: Resultado | null }>
}
export interface ResultadosProceso {
	umbrales: UmbralesAuditoria
	filtros: { tipos: string[]; procesos: { value: string; label: string; tipo: string | null }[]; periodos: string[] }
	proceso: { codigo: string; nombre: string; tipo: string | null } | null
	agrupado_por: "campus" | "programa"
	resumen: {
		auditorias: number
		oficiales: number
		puntos: number
		posibles: number
		cumplimiento: number | null
		indicadores_con_dato: number
		indicadores_en_meta: number
	}
	auditorias: ResultadoAuditoria[]
	indicadores: IndicadorPorGrupo[]
}
export interface CargaAuditor {
	usuario: string
	nombre: string
	unidad: string | null
	total: number
	pendientes: number
	en_curso: number
	devueltas: number
	finalizadas: number
	vencidas: number
}
export interface Carga {
	dpgc: boolean
	periodo: string | null
	periodos: string[]
	auditores: CargaAuditor[]
}

// 1.25.0: informes individuales (uno por auditoría verificada) y consolidado.
export type GrupoInforme = "redactar" | "aprobar" | "aprobados"
export type AccionInforme = "redactar" | "aprobar_informe" | "devolver_informe" | "distribuir" | "cerrar"
export type NivelAuditoria = "Alto" | "Medio" | "Bajo"
export interface FilaInforme extends Omit<AuditoriaFila, "por_registro"> {
	grupo: GrupoInforme
	nivel: NivelAuditoria | null
	informe: {
		nombre: string
		estado: "Borrador" | "En revision" | "Aprobado" | "Distribuido"
		emitido_por: string | null
		fecha: string | null
		aprobado_por: string | null
		fecha_aprobacion: string | null
		observaciones: string | null
		destinatarios: string | null
	} | null
	acciones: AccionInforme[]
	/** Por qué quien mira no puede aprobar un informe que está en revisión. */
	sin_aprobar: string | null
}
export interface Informes {
	dpgc: boolean
	periodos: string[]
	procesos: { value: string; label: string }[]
	informes: FilaInforme[]
}
export interface TextosInforme {
	resumen: string
	conclusiones: string
	recomendaciones: string
}
export interface Redaccion {
	auditoria: Omit<AuditoriaFila, "por_registro">
	nivel: NivelAuditoria | null
	puede_redactar: boolean
	informe: TextosInforme & { nombre: string | null; estado: string | null; observaciones: string | null }
	atencion: {
		codigo: string
		nombre: string
		tipo: "Registro" | "Indicador" | "Pregunta"
		resultado: Resultado
		nota: string | null
		valor: number | null
		meta: number | null
	}[]
	hallazgos: { hallazgo: string; tipo: string; descripcion: string; estado: string }[]
	/** Borrador hecho por el servidor con las cifras y las notas del auditor, sin inteligencia artificial. */
	propuesta: TextosInforme
}
export interface GrupoConsolidado {
	nombre: string
	auditorias: number
	puntos: number
	posibles: number
	cumplimiento: number | null
	indicadores_con_dato: number
	indicadores_en_meta: number
}
export interface Consolidado {
	periodo: string | null
	proceso: string | null
	proceso_nombre: string | null
	solo_oficiales: boolean
	umbrales: UmbralesAuditoria
	periodos: string[]
	procesos: { value: string; label: string }[]
	/** Todo lo incluido es oficial y ninguna auditoría programada queda fuera. */
	oficial: boolean
	cobertura: { programadas: number; terminadas: number; oficiales: number; sin_terminar: number; vencidas: number; incluidas: number }
	total: GrupoConsolidado & {
		nivel: NivelAuditoria | null
		conformes: number
		observaciones: number
		parciales: number
		no_conformes: number
		no_aplica: number
	}
	por_tipo: GrupoConsolidado[]
	por_proceso: GrupoConsolidado[]
	por_facultad: GrupoConsolidado[]
	por_sede: GrupoConsolidado[]
	por_modalidad: GrupoConsolidado[]
	por_programa: GrupoConsolidado[]
	indicadores: { codigo: string; nombre: string; en_meta: number; con_dato: number }[]
	incumplimientos: { auditoria: string; programa: string; sede: string; codigo: string; nombre: string; resultado: Resultado; nota: string | null }[]
	seguimiento: { total: number; por_estado: Record<string, number>; nc_abiertas: number }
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

/** La dirección de un PDF de informes: lo abre el navegador con la sesión del Desk. */
export function rutaPdf(metodo: "pdf" | "consolidado_pdf", parametros: Record<string, string | undefined>): string {
	const consulta = new URLSearchParams()
	for (const [clave, valor] of Object.entries(parametros)) if (valor) consulta.set(clave, valor)
	return `/api/method/sgc.api.v1.informes.${metodo}?${consulta}`
}

/** El token CSRF que sgc/www/sgc pone en la página (se lee al escribir, no al importar). */
const csrf = () => (window as unknown as { sgc_boot?: { csrf_token?: string } }).sgc_boot?.csrf_token ?? ""

// Escrituras: POST con el token CSRF de la sesión del Desk. El servidor decide las reglas y devuelve su mensaje.
async function escribir<T>(metodo: string, datos: Record<string, unknown>): Promise<T> {
	const respuesta = await fetch(`/api/method/sgc.api.v1.${metodo}`, {
		method: "POST",
		headers: { Accept: "application/json", "Content-Type": "application/json", "X-Frappe-CSRF-Token": csrf() },
		credentials: "same-origin",
		body: JSON.stringify(datos),
	})
	if (!respuesta.ok) throw new ErrorApi(await mensajeDeError(respuesta), respuesta.status)
	return ((await respuesta.json()) as { message: T }).message
}

/** El texto que Frappe manda con `frappe.throw` (en `_server_messages`), sin el HTML. */
async function mensajeDeError(respuesta: Response): Promise<string> {
	try {
		const cuerpo = (await respuesta.json()) as { _server_messages?: string; exception?: string }
		if (cuerpo._server_messages) {
			const lista = JSON.parse(cuerpo._server_messages) as string[]
			const textos = lista.map((m) => {
				try {
					return (JSON.parse(m) as { message?: string }).message ?? m
				} catch {
					return m
				}
			})
			const limpio = textos.join(" ").replace(/<[^>]+>/g, "").trim()
			if (limpio) return limpio
		}
	} catch {
		/* sin cuerpo legible */
	}
	if (respuesta.status === 403) return "No tiene permiso para hacer esto."
	return "El servidor no pudo guardar el cambio."
}

/** Sube un archivo con el `frappe.handler.upload_file` nativo de Frappe (privado) y devuelve su URL. */
async function subirArchivo(archivo: File, doctype: string, nombre: string): Promise<string> {
	const datos = new FormData()
	datos.append("file", archivo, archivo.name)
	datos.append("is_private", "1")
	datos.append("doctype", doctype)
	datos.append("docname", nombre)
	const respuesta = await fetch("/api/method/frappe.handler.upload_file", {
		method: "POST",
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": csrf() },
		credentials: "same-origin",
		body: datos,
	})
	if (!respuesta.ok) throw new ErrorApi(await mensajeDeError(respuesta), respuesta.status)
	return ((await respuesta.json()) as { message: { file_url: string } }).message.file_url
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
	ejecucion: (auditoria: string) => leer<Ejecucion>("ejecucion.ejecucion", { auditoria }),
	iniciar: (auditoria: string) => escribir<Ejecucion>("ejecucion.iniciar", { auditoria }),
	finalizar: (auditoria: string) => escribir<Ejecucion>("ejecucion.finalizar", { auditoria }),
	guardarPunto: (lista: string, fila: string, valores: Record<string, string | number | null>) =>
		escribir<Ejecucion>("ejecucion.guardar_punto", { lista, fila, ...valores }),
	registrarEvidencia: async (lista: string, fila: string, titulo: string, archivo: File | null, enlace: string) => {
		const url = archivo ? await subirArchivo(archivo, "Lista Verificacion", lista) : null
		return escribir<Ejecucion>("ejecucion.registrar_evidencia", { lista, fila, titulo, archivo: url, enlace: enlace || null })
	},
	generarHallazgos: (auditoria: string) =>
		escribir<{ creados: number; ejecucion: Ejecucion }>("ejecucion.generar_hallazgos", { auditoria }),
	crearHallazgo: (auditoria: string, tipo: string, descripcion: string) =>
		escribir<Ejecucion>("ejecucion.crear_hallazgo", { auditoria, tipo, descripcion }),
	enviarInforme: (auditoria: string, conclusiones: string) =>
		escribir<Ejecucion>("ejecucion.enviar_informe", { auditoria, conclusiones }),
	verificacion: () => leer<Verificacion>("verificacion.verificacion"),
	verificar: (auditoria: string, puntos: string[], comentario: string) =>
		escribir<{ ok: boolean }>("verificacion.verificar", { auditoria, puntos, comentario }),
	devolver: (auditoria: string, motivo: string, puntos: string[], plazo: string | null) =>
		escribir<{ ok: boolean }>("verificacion.devolver", { auditoria, motivo, puntos, plazo }),
	aprobarInforme: (informe: string) => escribir<{ ok: boolean }>("verificacion.aprobar_informe", { informe }),
	devolverInforme: (informe: string, observaciones: string) =>
		escribir<{ ok: boolean }>("verificacion.devolver_informe", { informe, observaciones }),
	cerrar: (auditoria: string) => escribir<{ ok: boolean }>("verificacion.cerrar", { auditoria }),
	reabrir: (auditoria: string, motivo: string) => escribir<{ ok: boolean }>("verificacion.reabrir", { auditoria, motivo }),
	resultadosPorProceso: (proceso?: string, periodo?: string) =>
		leer<ResultadosProceso>("resultados.por_proceso", { proceso, periodo }),
	carga: (periodo?: string) => leer<Carga>("resultados.carga", { periodo }),
	informes: () => leer<Informes>("informes.informes"),
	redaccion: (auditoria: string) => leer<Redaccion>("informes.redaccion", { auditoria }),
	guardarInforme: (auditoria: string, textos: TextosInforme) => escribir<Redaccion>("informes.guardar", { auditoria, ...textos }),
	enviarInformeCompleto: (auditoria: string, textos: TextosInforme) => escribir<Redaccion>("informes.enviar", { auditoria, ...textos }),
	distribuirInforme: (informe: string, destinatarios: string) =>
		escribir<{ ok: boolean }>("informes.distribuir", { informe, destinatarios }),
	consolidado: (periodo?: string, proceso?: string, soloOficiales = false) =>
		leer<Consolidado>("informes.consolidado", { periodo, proceso, solo_oficiales: soloOficiales ? "1" : undefined }),
	bandeja: (soloMias = false) => leer<Bandeja>("auditoria.bandeja", { solo_mias: soloMias ? "1" : undefined }),
}

// Enlaces al Desk: todo lo que hace la capa también se hace allí (regla 4 de la política).
export const enDesk = {
	inicio: "/desk/sgc",
	autoevaluacion: (nombre: string) => `/desk/autoevaluacion/${encodeURIComponent(nombre)}`,
	auditoria: (nombre: string) => `/desk/auditoria/${encodeURIComponent(nombre)}`,
	hallazgos: "/desk/hallazgo-auditoria",
	programasDeAuditoria: "/desk/programa-auditoria",
	hallazgo: (nombre: string) => `/desk/hallazgo-auditoria/${encodeURIComponent(nombre)}`,
	informe: (nombre: string) => `/desk/informe-auditoria/${encodeURIComponent(nombre)}`,
	listaDeVerificacion: (auditoria: string) => `/desk/lista-verificacion?auditoria=${encodeURIComponent(auditoria)}`,
	informePorEstandar: (nombre: string) =>
		`/desk/query-report/Avance por Estandar?autoevaluacion=${encodeURIComponent(nombre)}`,
}

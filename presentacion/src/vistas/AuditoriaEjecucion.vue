<script setup lang="ts">
// Ejecución de una auditoría (1.21.0), como la pantalla del sistema de la DPGC: barra fija con estado, plazo, avance y
// «Finalizar»; pestañas Registros / Indicadores / Hallazgos / Resumen; índice lateral con filtros; cada punto se evalúa
// en su tarjeta (Cumple / Cumple parcialmente / No cumple / No aplica, teclas 1-4) y se guarda con «Guardar» o
// «Guardar y siguiente». Las reglas (nota mínima, evidencia obligatoria, lista congelada, puntos devueltos, cálculo de
// V1/V2 frente a la meta) las aplica el servidor al guardar: esta pantalla solo muestra lo que falta y su mensaje.
import {
	ArrowDown2,
	ArrowLeft,
	ArrowUp2,
	Danger,
	Flag,
	Lock,
	Paperclip,
	Refresh,
	TaskSquare,
	TickCircle,
} from "reicon-vue"
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue"
import { api, type Ejecucion, enDesk, ErrorApi, type PuntoEjecucion } from "../api"
import { fechaCorta, plazoCorto, tonoPlazo } from "../auditoria/comun"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"

const props = defineProps<{ auditoria: string }>()

type Pestana = "registros" | "indicadores" | "hallazgos" | "resumen"
type Filtro = "todos" | "pendientes" | "observacion" | "sin_evidencia"
interface Borrador {
	resultado: string
	notas: string
	evidencia_vista: string
	valor_v1: string
	valor_v2: string
	valor_obtenido: string
}

// Lo que el auditor ve: los resultados del SGC con las palabras de la ficha de la DPGC.
const OPCIONES = [
	{ valor: "Conforme", nombre: "Cumple", tecla: "1", tono: "exito" },
	{ valor: "Conforme parcialmente", nombre: "Cumple parcialmente", tecla: "2", tono: "aviso" },
	{ valor: "No conforme", nombre: "No cumple", tecla: "3", tono: "peligro" },
	{ valor: "No aplica", nombre: "No aplica", tecla: "4", tono: "neutro" },
] as const
const NOMBRE_RESULTADO: Record<string, string> = {
	Conforme: "Cumple",
	"Conforme parcialmente": "Cumple parcialmente",
	"No conforme": "No cumple",
	Observacion: "Observación",
	"No aplica": "No aplica",
}
const TONO: Record<string, string> = {
	Conforme: "bg-relleno-exito/20 text-exito",
	"Conforme parcialmente": "bg-relleno-aviso/25 text-aviso",
	Observacion: "bg-relleno-aviso/25 text-aviso",
	"No conforme": "bg-relleno-peligro/20 text-peligro",
	"No aplica": "bg-superficie-3 text-tinta-suave",
	"": "bg-superficie-3 text-tinta-tenue",
}
const ACTIVO: Record<string, string> = {
	exito: "border-exito bg-relleno-exito/15 text-exito",
	aviso: "border-aviso bg-relleno-aviso/20 text-aviso",
	peligro: "border-peligro bg-relleno-peligro/15 text-peligro",
	neutro: "border-borde-fuerte bg-superficie-3 text-tinta",
}
const EXIGEN_NOTA = new Set(["Conforme parcialmente", "No conforme", "No aplica"])
const TIPOS_HALLAZGO = ["No conformidad mayor", "No conformidad menor", "Observacion", "Oportunidad de mejora"]
const NOMBRE_TIPO: Record<string, string> = { Observacion: "Observación" }

const datos = ref<Ejecucion | null>(null)
const error = ref<string | null>(null)
const aviso = ref<{ tono: "exito" | "peligro"; texto: string } | null>(null)
const pestana = ref<Pestana>("registros")
const filtro = ref<Filtro>("todos")
const abierto = ref<string | null>(null)
const guardando = ref<string | null>(null)
const errores = reactive<Record<string, string>>({})
const borradores = reactive<Record<string, Borrador>>({})
const confirmar = ref<"iniciar" | "finalizar" | null>(null)
const ocupado = ref(false)

const num = (v: number | null | undefined) => (v === null || v === undefined || v === 0 ? "" : String(v))
function desdeServidor(p: PuntoEjecucion): Borrador {
	return {
		resultado: p.resultado,
		notas: p.notas,
		evidencia_vista: p.evidencia_vista,
		valor_v1: num(p.valor_v1),
		valor_v2: num(p.valor_v2),
		valor_obtenido: num(p.valor_obtenido),
	}
}
function aplicar(e: Ejecucion, conservar = true) {
	datos.value = e
	for (const p of e.puntos) {
		const previo = borradores[p.fila]
		if (!conservar || !previo || !sucio(p, previo)) borradores[p.fila] = desdeServidor(p)
	}
}
async function cargar() {
	error.value = null
	try {
		aplicar(await api.ejecucion(props.auditoria), false)
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la auditoría."
	}
}
onMounted(async () => {
	await cargar()
	prepararConclusiones()
})

const puntos = computed(() => datos.value?.puntos ?? [])
const registros = computed(() => puntos.value.filter((p) => p.tipo !== "Indicador"))
const indicadores = computed(() => puntos.value.filter((p) => p.tipo === "Indicador"))
const aud = computed(() => datos.value?.auditoria)
const enEjecucion = computed(() => aud.value?.estado === "En ejecucion")
const iniciada = computed(() => aud.value && aud.value.estado !== "Planificada" && aud.value.estado !== "Anulada")
const minimo = computed(() => Math.max(datos.value?.nota_minima ?? 1, 1))

function sucio(p: PuntoEjecucion, b = borradores[p.fila]) {
	if (!b) return false
	const s = desdeServidor(p)
	// Un <input type="number"> con v-model entrega números: se compara como texto.
	return (Object.keys(s) as (keyof Borrador)[]).some((k) => String(s[k]).trim() !== String(b[k] ?? "").trim())
}
const haySucios = computed(() => puntos.value.some((p) => sucio(p)))
const pendiente = (p: PuntoEjecucion) => !p.resultado
const conObservacion = (p: PuntoEjecucion) => Boolean(p.notas.trim())
const conEvidencia = (p: PuntoEjecucion) => Boolean(p.evidencia || p.evidencia_vista.trim())
function pasa(p: PuntoEjecucion, f: Filtro) {
	if (f === "pendientes") return pendiente(p)
	if (f === "observacion") return conObservacion(p)
	if (f === "sin_evidencia") return !conEvidencia(p)
	return true
}
const lista = computed(() => (pestana.value === "indicadores" ? indicadores.value : registros.value))
const visibles = computed(() => lista.value.filter((p) => pasa(p, filtro.value)))
const FILTROS: { valor: Filtro; nombre: string }[] = [
	{ valor: "todos", nombre: "Todos" },
	{ valor: "pendientes", nombre: "Pendientes" },
	{ valor: "observacion", nombre: "Con observación" },
	{ valor: "sin_evidencia", nombre: "Sin evidencia" },
]

// Indicadores: el valor que saldrá al guardar (el servidor lo recalcula; esto solo lo anticipa).
function valorPrevio(p: PuntoEjecucion): number | null {
	const b = borradores[p.fila]
	if (!b) return null
	if (p.calculo === "Porcentaje (V1/V2)") {
		const v1 = Number(b.valor_v1)
		const v2 = Number(b.valor_v2)
		return String(b.valor_v1) !== "" && v2 ? Math.round((v1 / v2) * 10000) / 100 : null
	}
	return String(b.valor_obtenido) !== "" ? Number(b.valor_obtenido) : null
}
function cumpleMeta(p: PuntoEjecucion, valor: number | null): boolean | null {
	if (valor === null || p.meta === null) return null
	if (p.sentido === "Menor o igual") return valor <= p.meta
	if (p.sentido === "Igual") return Math.abs(valor - p.meta) <= 0.01
	return valor >= p.meta
}
const simbolo = (s: PuntoEjecucion["sentido"]) => (s === "Menor o igual" ? "≤" : s === "Igual" ? "=" : "≥")
const cifra = (v: number | null) => (v === null ? "—" : v.toLocaleString("es-PE", { maximumFractionDigits: 2 }))

function abrir(p: PuntoEjecucion) {
	pestana.value = p.tipo === "Indicador" ? "indicadores" : "registros"
	abierto.value = p.fila
	requestAnimationFrame(() =>
		document.getElementById(`punto-${p.fila}`)?.scrollIntoView({ behavior: "smooth", block: "start" }),
	)
}
function irPendiente(fila: string) {
	const p = puntos.value.find((x) => x.fila === fila)
	if (p) {
		filtro.value = "todos"
		abrir(p)
	}
}
function siguiente(p: PuntoEjecucion) {
	const grupo = p.tipo === "Indicador" ? indicadores.value : registros.value
	const i = grupo.findIndex((x) => x.fila === p.fila)
	const prox = grupo.slice(i + 1).find(pendiente) ?? grupo[i + 1] ?? grupo.find((x) => pendiente(x) && x.fila !== p.fila)
	if (prox) abrir(prox)
	else abierto.value = null
}

async function guardar(p: PuntoEjecucion, yPasar = false) {
	const b = borradores[p.fila]
	if (!b) return
	guardando.value = p.fila
	delete errores[p.fila]
	const valores: Record<string, string | number | null> = {
		resultado: b.resultado,
		notas: b.notas,
		evidencia_vista: b.evidencia_vista,
	}
	if (p.tipo === "Indicador") {
		if (p.calculo === "Porcentaje (V1/V2)") {
			valores.valor_v1 = String(b.valor_v1) === "" ? null : Number(b.valor_v1)
			valores.valor_v2 = String(b.valor_v2) === "" ? null : Number(b.valor_v2)
		} else valores.valor_obtenido = String(b.valor_obtenido) === "" ? null : Number(b.valor_obtenido)
	}
	try {
		const e = await api.guardarPunto(p.lista, p.fila, valores)
		borradores[p.fila] = desdeServidor(e.puntos.find((x) => x.fila === p.fila) ?? p)
		aplicar(e)
		if (yPasar) siguiente(p)
	} catch (e) {
		errores[p.fila] = e instanceof ErrorApi ? e.message : "No se pudo guardar."
	} finally {
		guardando.value = null
	}
}
function descartar(p: PuntoEjecucion) {
	borradores[p.fila] = desdeServidor(p)
	delete errores[p.fila]
}

// Evidencia del punto: un archivo (se sube con el upload_file nativo) o un enlace.
const evidencia = reactive<Record<string, { titulo: string; enlace: string; archivo: File | null; abierta: boolean }>>({})
function formEvidencia(fila: string) {
	evidencia[fila] ??= { titulo: "", enlace: "", archivo: null, abierta: false }
	return evidencia[fila]
}
async function registrarEvidencia(p: PuntoEjecucion) {
	const f = formEvidencia(p.fila)
	guardando.value = p.fila
	delete errores[p.fila]
	try {
		aplicar(await api.registrarEvidencia(p.lista, p.fila, f.titulo, f.archivo, f.enlace))
		evidencia[p.fila] = { titulo: "", enlace: "", archivo: null, abierta: false }
	} catch (e) {
		errores[p.fila] = e instanceof ErrorApi ? e.message : "No se pudo registrar la evidencia."
	} finally {
		guardando.value = null
	}
}

function teclas(p: PuntoEjecucion, ev: KeyboardEvent) {
	const objetivo = ev.target as HTMLElement
	if (!p.editable || p.tipo === "Indicador" || ["INPUT", "TEXTAREA", "SELECT"].includes(objetivo.tagName)) return
	const op = OPCIONES.find((o) => o.tecla === ev.key)
	const b = borradores[p.fila]
	if (op && b) {
		b.resultado = op.valor
		ev.preventDefault()
	}
}

async function accion(tipo: "iniciar" | "finalizar") {
	ocupado.value = true
	aviso.value = null
	try {
		const e = tipo === "iniciar" ? await api.iniciar(props.auditoria) : await api.finalizar(props.auditoria)
		aplicar(e, false)
		aviso.value = {
			tono: "exito",
			texto:
				tipo === "iniciar"
					? "Auditoría iniciada: los criterios de la ficha quedaron fijados."
					: "Auditoría finalizada: pasa a verificación de la DPGC.",
		}
		if (tipo === "iniciar") abierto.value = registros.value.find(pendiente)?.fila ?? null
	} catch (e) {
		aviso.value = { tono: "peligro", texto: e instanceof ErrorApi ? e.message : "No se pudo completar la acción." }
	} finally {
		ocupado.value = false
		confirmar.value = null
	}
}

// Hallazgos: los precargados son los puntos no conformes o parciales que aún no tienen hallazgo.
const precargados = computed(() =>
	puntos.value.filter((p) => ["No conforme", "Conforme parcialmente", "Observacion"].includes(p.resultado) && !p.hallazgo),
)
const nuevo = reactive({ tipo: "Observacion", descripcion: "" })
async function generarHallazgos() {
	ocupado.value = true
	aviso.value = null
	try {
		const r = await api.generarHallazgos(props.auditoria)
		aplicar(r.ejecucion)
		aviso.value = { tono: "exito", texto: `Hallazgos creados: ${r.creados}.` }
	} catch (e) {
		aviso.value = { tono: "peligro", texto: e instanceof ErrorApi ? e.message : "No se pudieron crear los hallazgos." }
	} finally {
		ocupado.value = false
	}
}
async function crearHallazgo() {
	ocupado.value = true
	aviso.value = null
	try {
		aplicar(await api.crearHallazgo(props.auditoria, nuevo.tipo, nuevo.descripcion))
		nuevo.descripcion = ""
		aviso.value = { tono: "exito", texto: "Hallazgo registrado." }
	} catch (e) {
		aviso.value = { tono: "peligro", texto: e instanceof ErrorApi ? e.message : "No se pudo registrar el hallazgo." }
	} finally {
		ocupado.value = false
	}
}

// Informe (1.22.0): el auditor lo envía a la DPGC cuando su auditoría está verificada.
const conclusiones = ref("")
const ESTADO_INFORME: Record<string, string> = {
	Borrador: "Devuelto para corregir",
	"En revision": "En revisión de la DPGC",
	"Por confirmar": "Espera la confirmación del auditor",
	Aprobado: "Aprobado",
	Distribuido: "Aprobado y distribuido",
}
async function enviarInforme() {
	ocupado.value = true
	aviso.value = null
	try {
		aplicar(await api.enviarInforme(props.auditoria, conclusiones.value))
		aviso.value = { tono: "exito", texto: "Informe enviado a la DPGC para su aprobación." }
	} catch (e) {
		aviso.value = { tono: "peligro", texto: e instanceof ErrorApi ? e.message : "No se pudo enviar el informe." }
	} finally {
		ocupado.value = false
	}
}
function prepararConclusiones() {
	if (!conclusiones.value) conclusiones.value = datos.value?.informe?.conclusiones ?? ""
}

// Cambios sin guardar: el navegador avisa al cerrar o recargar la pestaña.
function alSalir(ev: BeforeUnloadEvent) {
	if (!haySucios.value) return
	ev.preventDefault()
	ev.returnValue = ""
}
onMounted(() => window.addEventListener("beforeunload", alSalir))
onBeforeUnmount(() => window.removeEventListener("beforeunload", alSalir))

const avance = computed(() => {
	const r = datos.value?.resumen
	return r ? Math.round((r.evaluados / Math.max(1, r.total)) * 100) : 0
})
const pendientes = computed(() => datos.value?.pendientes ?? [])
const puedeFinalizar = computed(() => Boolean(datos.value?.puede.finalizar) && pendientes.value.length === 0)
const porcentaje = (v: number | null | undefined) =>
	v === null || v === undefined ? "—" : `${v.toLocaleString("es-PE", { maximumFractionDigits: 1 })} %`
</script>

<template>
	<section aria-labelledby="titulo-ejecucion" class="grid gap-4">
		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<div v-else-if="!datos" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
			<USkeleton class="h-10 w-full" />
			<USkeleton class="h-40 w-full" />
		</div>

		<template v-else-if="aud">
			<!-- Barra fija: ubicación, estado, plazo, avance y finalización -->
			<header class="sticky top-0 z-10 -mx-1 rounded-panel border border-borde bg-superficie/95 p-4 backdrop-blur">
				<div class="flex flex-wrap items-start justify-between gap-4">
					<div class="min-w-0 flex-[1_1_380px]">
						<a href="/desk/sgc-auditoria-bandeja" class="inline-flex items-center gap-1 text-xs text-tinta-tenue hover:text-accion">
							<ArrowLeft :size="14" aria-hidden="true" /> Bandeja de auditorías
						</a>
						<span class="text-xs text-tinta-tenue"> › {{ aud.nombre }}</span>
						<div class="mt-1 flex flex-wrap items-center gap-2">
							<h1 id="titulo-ejecucion" class="m-0 min-w-0 truncate text-xl font-bold text-tinta">{{ aud.titulo }}</h1>
							<EstadoAuditoria :estado="aud.estado" :devuelta="aud.devuelta" />
							<span
								v-if="aud.estado === 'Planificada' || aud.estado === 'En ejecucion'"
								class="rounded-full px-2 py-0.5 text-xs font-semibold"
								:class="tonoPlazo(aud.dias, 3)"
							>
								{{ plazoCorto(aud.dias) }} · {{ fechaCorta(aud.fecha_limite) }}
							</span>
							<span v-if="haySucios" class="rounded-full bg-relleno-aviso/25 px-2 py-0.5 text-xs font-semibold text-aviso">
								Cambios sin guardar
							</span>
						</div>
						<p class="m-0 mt-1 text-xs text-tinta-suave">
							{{ [aud.programa, aud.sede, aud.modalidad, aud.periodo].filter(Boolean).join(" · ") }}
						</p>
						<p v-if="aud.procedimientos.length" class="m-0 font-mono text-xs text-tinta-tenue">
							{{ aud.procedimientos.join(" · ") }}
						</p>
						<p v-if="aud.equipo.length" class="m-0 text-xs text-tinta-tenue">
							Equipo: {{ aud.equipo.map((m) => `${m.nombre} (${m.rol})`).join(", ") }}
						</p>
					</div>
					<div class="flex items-center gap-4">
						<div v-if="iniciada" class="hidden w-56 sm:block">
							<div class="mb-1 flex justify-between text-xs font-semibold text-tinta-suave">
								<span>Avance</span><span>{{ datos.resumen.evaluados }} de {{ datos.resumen.total }}</span>
							</div>
							<div
								class="h-2 overflow-hidden rounded-full bg-superficie-3"
								role="progressbar"
								:aria-valuenow="avance"
								aria-valuemin="0"
								aria-valuemax="100"
								aria-label="Avance de la evaluación"
							>
								<div class="h-full rounded-full bg-accion transition-[width] duration-300 ease-out" :style="{ width: `${avance}%` }" />
							</div>
						</div>
						<span
							v-if="datos.puede.finalizar"
							:title="puedeFinalizar ? 'Finalizar la auditoría' : `Faltan ${pendientes.length} elemento(s) para finalizar`"
						>
							<UButton :disabled="!puedeFinalizar || ocupado" label="Finalizar auditoría" @click="confirmar = 'finalizar'">
								<template #leading><TaskSquare :size="16" aria-hidden="true" /></template>
							</UButton>
						</span>
					</div>
				</div>
			</header>

			<div
				v-if="aviso"
				role="status"
				class="rounded-panel border p-3 text-sm"
				:class="aviso.tono === 'exito' ? 'border-exito/40 bg-relleno-exito/10 text-exito' : 'border-peligro/40 bg-relleno-peligro/10 text-peligro'"
			>
				{{ aviso.texto }}
			</div>

			<div v-if="aud.devuelta && aud.estado === 'En ejecucion'" class="rounded-panel border border-aviso/50 bg-relleno-aviso/10 p-4">
				<p class="m-0 font-bold text-aviso">Auditoría devuelta para corrección</p>
				<p class="m-0 mt-1 text-sm text-tinta">{{ aud.motivo_devolucion }}</p>
				<p class="m-0 mt-1 text-sm text-tinta-suave">
					Puntos señalados (los demás están bloqueados):
					{{ puntos.filter((p) => p.devuelto).map((p) => p.codigo).join(", ") || "—" }}
				</p>
			</div>

			<!-- Informe de la auditoría verificada (1.22.0) -->
			<div v-if="datos.puede.enviar_informe || datos.informe" class="rounded-panel border border-borde bg-superficie p-5">
				<div class="flex flex-wrap items-center gap-2">
					<p class="m-0 font-bold text-tinta">Informe de auditoría</p>
					<span v-if="datos.informe" class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs font-semibold text-tinta-suave">
						{{ datos.informe.estado === "Borrador" && !datos.puede.enviar_informe ? "En preparación" : ESTADO_INFORME[datos.informe.estado] ?? datos.informe.estado }}
					</span>
					<a
						v-if="datos.informe"
						:href="`/desk/informe-auditoria/${encodeURIComponent(datos.informe.nombre)}`"
						target="_blank"
						rel="noopener"
						class="font-mono text-xs text-accion underline"
					>{{ datos.informe.nombre }}</a>
				</div>
				<p v-if="datos.puede.enviar_informe && datos.informe?.observaciones && datos.informe.estado === 'Borrador'" class="m-0 mt-2 rounded-control bg-relleno-aviso/10 p-3 text-sm text-aviso">
					La DPGC pide corregir: {{ datos.informe.observaciones }}
				</p>
				<template v-if="datos.puede.enviar_informe">
					<p class="m-0 mt-1 text-sm text-tinta-suave">
						La DPGC verificó la auditoría. Escriba las conclusiones y envíe el informe: los hallazgos se cuentan solos.
					</p>
					<textarea v-model="conclusiones" rows="5" class="mt-3 w-full rounded-control border border-borde bg-superficie px-3 py-2 text-sm" aria-label="Conclusiones del informe" />
					<UButton class="mt-3" label="Enviar el informe a la DPGC" :loading="ocupado" :disabled="!conclusiones.trim()" @click="enviarInforme" />
				</template>
				<template v-else-if="datos.informe?.estado === 'Por confirmar'">
					<p class="m-0 mt-1 text-sm text-tinta-suave">La DPGC cerró la revisión. Quien auditó confirma el informe, o deja una observación.</p>
					<UButton v-if="datos.puede.confirmar_informe" class="mt-3" label="Leer y confirmar" to="/sgc/auditoria/informes?grupo=aprobar" external />
				</template>
				<p v-else-if="datos.informe" class="m-0 mt-2 whitespace-pre-line text-sm text-tinta">{{ datos.informe.conclusiones }}</p>
			</div>

			<!-- Sin iniciar -->
			<div v-if="aud.estado === 'Planificada'" class="rounded-panel border border-borde bg-superficie p-5">
				<template v-if="datos.puede.iniciar">
					<p class="m-0 font-bold text-tinta">La auditoría está lista para iniciarse</p>
					<p class="m-0 mt-1 text-sm text-tinta-suave">
						Al iniciar se fijan los {{ datos.resumen.total }} puntos de la ficha ({{ registros.length }} registros y
						{{ indicadores.length }} indicadores): desde entonces solo se anotan resultados.
					</p>
					<UButton class="mt-4" size="lg" label="Iniciar auditoría" :disabled="ocupado" @click="confirmar = 'iniciar'" />
				</template>
				<p v-else class="m-0 text-sm text-tinta-suave">La auditoría aún no ha sido iniciada.</p>
			</div>

			<!-- Pestañas -->
			<template v-if="iniciada || aud.estado === 'Planificada'">
				<nav class="flex flex-wrap gap-1 border-b border-borde" aria-label="Secciones de la ejecución">
					<button
						v-for="t in [
							{ valor: 'registros', nombre: `Registros (${registros.length})` },
							{ valor: 'indicadores', nombre: `Indicadores (${indicadores.length})` },
							{ valor: 'hallazgos', nombre: `Hallazgos (${datos.hallazgos.length})` },
							{ valor: 'resumen', nombre: 'Resumen y finalización' },
						] as const"
						:key="t.valor"
						type="button"
						class="-mb-px border-b-2 px-3 py-2 text-sm font-semibold transition-colors duration-150"
						:class="pestana === t.valor ? 'border-accion text-accion' : 'border-transparent text-tinta-suave hover:text-tinta'"
						:aria-current="pestana === t.valor ? 'page' : undefined"
						@click="pestana = t.valor"
					>
						{{ t.nombre }}
					</button>
				</nav>

				<!-- Registros e indicadores: índice + tarjetas -->
				<div v-if="pestana === 'registros' || pestana === 'indicadores'" class="grid items-start gap-4 xl:grid-cols-[300px_1fr]">
					<nav aria-label="Índice de elementos" class="rounded-panel border border-borde bg-superficie p-3 xl:sticky xl:top-40">
						<div class="mb-2 flex flex-wrap gap-1">
							<button
								v-for="f in FILTROS"
								:key="f.valor"
								type="button"
								class="rounded-full border px-2.5 py-1 text-xs font-semibold transition-colors duration-150"
								:class="filtro === f.valor ? 'border-accion bg-accion text-tinta' : 'border-borde text-tinta-suave hover:border-borde-fuerte'"
								:aria-pressed="filtro === f.valor"
								@click="filtro = f.valor"
							>
								{{ f.nombre }} ({{ lista.filter((p) => pasa(p, f.valor)).length }})
							</button>
						</div>
						<p v-if="!visibles.length" class="m-0 p-2 text-sm text-tinta-tenue">Ningún elemento coincide con el filtro.</p>
						<ul class="m-0 grid max-h-[60vh] list-none gap-0.5 overflow-auto p-0">
							<li v-for="p in visibles" :key="p.fila">
								<button
									type="button"
									class="flex w-full items-start gap-2 rounded-control px-2 py-1.5 text-left transition-colors duration-150 hover:bg-superficie-2"
									:class="abierto === p.fila ? 'bg-superficie-2' : ''"
									:aria-current="abierto === p.fila ? 'true' : undefined"
									@click="abrir(p)"
								>
									<span class="mt-1 size-2.5 shrink-0 rounded-full" :class="TONO[p.resultado]?.split(' ')[0] ?? 'bg-superficie-3'" aria-hidden="true" />
									<span class="min-w-0">
										<span class="block font-mono text-[11px] text-tinta-tenue">{{ p.codigo }}</span>
										<span class="line-clamp-2 block text-sm text-tinta">{{ p.nombre }}</span>
									</span>
								</button>
							</li>
						</ul>
					</nav>

					<div class="grid gap-3">
						<p v-if="!lista.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
							Esta auditoría no tiene {{ pestana === "indicadores" ? "indicadores" : "registros" }} a evaluar.
						</p>
						<p v-else-if="!visibles.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
							Ningún elemento coincide con el filtro. Cambie el filtro del índice para ver el resto.
						</p>
						<article
							v-for="p in visibles"
							:id="`punto-${p.fila}`"
							:key="p.fila"
							class="scroll-mt-40 rounded-panel border bg-superficie"
							:class="abierto === p.fila ? 'border-borde-fuerte' : 'border-borde'"
							tabindex="-1"
							@keydown="teclas(p, $event)"
						>
							<button
								type="button"
								class="flex w-full items-start gap-3 p-4 text-left"
								:aria-expanded="abierto === p.fila"
								@click="abierto = abierto === p.fila ? null : p.fila"
							>
								<span class="min-w-0 flex-1">
									<span class="block font-mono text-xs text-tinta-tenue">{{ p.codigo }}</span>
									<span class="block font-semibold text-tinta">{{ p.nombre }}</span>
									<span class="mt-1 flex flex-wrap gap-1.5">
										<span class="rounded-full px-2 py-0.5 text-xs font-semibold" :class="TONO[p.resultado] ?? TONO['']">
											{{ p.resultado ? NOMBRE_RESULTADO[p.resultado] ?? p.resultado : "Sin evaluar" }}
										</span>
										<span v-if="p.evidencia_obligatoria" class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs text-tinta-suave">Evidencia obligatoria</span>
										<span v-if="p.sensible" class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs text-tinta-suave">Sensible</span>
										<span v-if="p.devuelto" class="rounded-full bg-relleno-aviso/25 px-2 py-0.5 text-xs font-semibold text-aviso">Devuelto</span>
										<span v-if="!p.editable && enEjecucion" class="inline-flex items-center gap-1 rounded-full bg-superficie-3 px-2 py-0.5 text-xs text-tinta-tenue">
											<Lock :size="12" aria-hidden="true" /> Solo lectura
										</span>
										<span v-if="sucio(p)" class="rounded-full bg-relleno-aviso/25 px-2 py-0.5 text-xs font-semibold text-aviso">Sin guardar</span>
									</span>
								</span>
								<component :is="abierto === p.fila ? ArrowUp2 : ArrowDown2" :size="18" class="mt-1 shrink-0 text-tinta-tenue" aria-hidden="true" />
							</button>

							<div v-if="abierto === p.fila && borradores[p.fila]" class="grid gap-4 border-t border-borde p-4">
								<p v-if="p.pregunta && p.pregunta !== p.nombre" class="m-0 text-sm text-tinta-suave">{{ p.pregunta }}</p>

								<!-- Registro: el resultado -->
								<fieldset v-if="p.tipo !== 'Indicador'" class="m-0 border-0 p-0" :disabled="!p.editable">
									<legend class="mb-2 text-sm font-semibold text-tinta">
										Resultado <span class="font-normal text-tinta-tenue">(teclas 1 a 4)</span>
									</legend>
									<div class="flex flex-wrap gap-2">
										<button
											v-for="o in OPCIONES"
											:key="o.valor"
											type="button"
											class="rounded-control border px-3 py-2 text-sm font-semibold transition-[transform,background-color,border-color] duration-150 ease-out active:scale-[0.97] disabled:opacity-60"
											:class="borradores[p.fila]!.resultado === o.valor ? ACTIVO[o.tono] : 'border-borde bg-superficie text-tinta-suave hover:border-borde-fuerte'"
											:aria-pressed="borradores[p.fila]!.resultado === o.valor"
											:disabled="!p.editable"
											@click="borradores[p.fila]!.resultado = o.valor"
										>
											<span class="mr-1 text-xs text-tinta-tenue">{{ o.tecla }}</span>{{ o.nombre }}
										</button>
									</div>
								</fieldset>

								<!-- Indicador: variables, valor y meta -->
								<div v-else class="grid gap-3">
									<div class="grid gap-3 sm:grid-cols-2">
										<template v-if="p.calculo === 'Porcentaje (V1/V2)'">
											<label class="grid gap-1 text-sm">
												<span class="font-semibold text-tinta">V1 · {{ p.variable_1 || "Numerador" }}</span>
												<input v-model="borradores[p.fila]!.valor_v1" type="number" inputmode="decimal" :disabled="!p.editable" class="rounded-control border border-borde bg-superficie px-3 py-2 text-tinta disabled:opacity-60" />
											</label>
											<label class="grid gap-1 text-sm">
												<span class="font-semibold text-tinta">V2 · {{ p.variable_2 || "Denominador" }}</span>
												<input v-model="borradores[p.fila]!.valor_v2" type="number" inputmode="decimal" :disabled="!p.editable" class="rounded-control border border-borde bg-superficie px-3 py-2 text-tinta disabled:opacity-60" />
											</label>
										</template>
										<label v-else class="grid gap-1 text-sm">
											<span class="font-semibold text-tinta">Valor obtenido</span>
											<input v-model="borradores[p.fila]!.valor_obtenido" type="number" inputmode="decimal" :disabled="!p.editable" class="rounded-control border border-borde bg-superficie px-3 py-2 text-tinta disabled:opacity-60" />
										</label>
									</div>
									<div class="flex flex-wrap items-center gap-3 rounded-control bg-superficie-2 px-3 py-2 text-sm">
										<span>Valor calculado: <b class="text-tinta">{{ cifra(valorPrevio(p)) }}{{ p.calculo === "Porcentaje (V1/V2)" && valorPrevio(p) !== null ? " %" : "" }}</b></span>
										<span>Meta: <b class="text-tinta">{{ simbolo(p.sentido) }} {{ cifra(p.meta) }}</b></span>
										<span
											v-if="cumpleMeta(p, valorPrevio(p)) !== null"
											class="rounded-full px-2 py-0.5 text-xs font-semibold"
											:class="cumpleMeta(p, valorPrevio(p)) ? TONO.Conforme : TONO['No conforme']"
										>
											{{ cumpleMeta(p, valorPrevio(p)) ? "Meta cumplida" : "Meta no cumplida" }}
										</span>
									</div>
									<label class="flex items-center gap-2 text-sm text-tinta-suave">
										<input
											type="checkbox"
											:checked="borradores[p.fila]!.resultado === 'No aplica'"
											:disabled="!p.editable"
											@change="borradores[p.fila]!.resultado = ($event.target as HTMLInputElement).checked ? 'No aplica' : ''"
										/>
										Sin dato o fuera del periodo de medición (no aplica: explíquelo en la observación)
									</label>
								</div>

								<!-- Observación -->
								<label class="grid gap-1 text-sm">
									<span class="font-semibold text-tinta">
										Observación
										<span v-if="EXIGEN_NOTA.has(borradores[p.fila]!.resultado)" class="font-normal text-aviso">· obligatoria</span>
									</span>
									<textarea
										v-model="borradores[p.fila]!.notas"
										rows="3"
										:disabled="!p.editable"
										class="rounded-control border border-borde bg-superficie px-3 py-2 text-tinta disabled:opacity-60"
									/>
									<span
										class="text-xs"
										:class="EXIGEN_NOTA.has(borradores[p.fila]!.resultado) && borradores[p.fila]!.notas.trim().length < minimo ? 'text-aviso' : 'text-tinta-tenue'"
									>
										{{ borradores[p.fila]!.notas.trim().length }} caracteres<template v-if="EXIGEN_NOTA.has(borradores[p.fila]!.resultado)"> · mínimo {{ minimo }}</template>
									</span>
								</label>

								<!-- Evidencia -->
								<div class="grid gap-2 text-sm">
									<span class="font-semibold text-tinta">Evidencia</span>
									<p v-if="p.evidencia" class="m-0 flex items-center gap-2">
										<Paperclip :size="16" class="text-tinta-tenue" aria-hidden="true" />
										<a v-if="p.evidencia.url" :href="p.evidencia.url" target="_blank" rel="noopener" class="text-accion underline">{{ p.evidencia.titulo }}</a>
										<span v-else>{{ p.evidencia.titulo }}</span>
									</p>
									<input
										v-model="borradores[p.fila]!.evidencia_vista"
										type="text"
										placeholder="Qué evidencia vio (documento, acta, enlace…)"
										:disabled="!p.editable"
										class="rounded-control border border-borde bg-superficie px-3 py-2 text-tinta disabled:opacity-60"
									/>
									<template v-if="p.editable">
										<button
											v-if="!formEvidencia(p.fila).abierta"
											type="button"
											class="inline-flex w-fit items-center gap-1 text-sm font-semibold text-accion"
											@click="formEvidencia(p.fila).abierta = true"
										>
											<Paperclip :size="16" aria-hidden="true" /> {{ p.evidencia ? "Reemplazar la evidencia" : "Adjuntar evidencia" }}
										</button>
										<div v-else class="grid gap-2 rounded-control border border-borde p-3">
											<input v-model="formEvidencia(p.fila).titulo" type="text" placeholder="Título (opcional)" class="rounded-control border border-borde bg-superficie px-3 py-2" />
											<input
												type="file"
												class="text-sm"
												@change="formEvidencia(p.fila).archivo = ($event.target as HTMLInputElement).files?.[0] ?? null"
											/>
											<input v-model="formEvidencia(p.fila).enlace" type="url" placeholder="…o el enlace (https://…)" class="rounded-control border border-borde bg-superficie px-3 py-2" />
											<div class="flex gap-2">
												<UButton
													size="sm"
													label="Registrar evidencia"
													:loading="guardando === p.fila"
													:disabled="!formEvidencia(p.fila).archivo && !formEvidencia(p.fila).enlace"
													@click="registrarEvidencia(p)"
												/>
												<UButton size="sm" color="neutral" variant="ghost" label="Cancelar" @click="formEvidencia(p.fila).abierta = false" />
											</div>
										</div>
									</template>
								</div>

								<p v-if="errores[p.fila]" role="alert" class="m-0 rounded-control bg-relleno-peligro/10 p-3 text-sm text-peligro">
									{{ errores[p.fila] }}
								</p>

								<div v-if="p.editable" class="flex flex-wrap items-center justify-end gap-2 border-t border-borde pt-3">
									<span v-if="sucio(p)" class="mr-auto text-xs text-aviso">Tiene cambios sin guardar en este punto.</span>
									<UButton v-if="sucio(p)" size="sm" color="neutral" variant="ghost" label="Descartar" @click="descartar(p)" />
									<UButton size="sm" color="neutral" variant="outline" label="Guardar evaluación" :loading="guardando === p.fila" :disabled="!sucio(p)" @click="guardar(p)" />
									<UButton size="sm" label="Guardar y siguiente" :loading="guardando === p.fila" @click="sucio(p) ? guardar(p, true) : siguiente(p)" />
								</div>
							</div>
						</article>
					</div>
				</div>

				<!-- Hallazgos -->
				<div v-else-if="pestana === 'hallazgos'" class="grid gap-4">
					<div v-if="precargados.length" class="rounded-panel border border-borde bg-superficie p-4">
						<p class="m-0 mb-2 font-bold text-tinta">Elementos parciales o no conformes (precargados)</p>
						<div class="overflow-x-auto">
							<table class="w-full min-w-[520px] border-collapse text-sm">
								<thead>
									<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
										<th class="py-2 pr-3 font-semibold">Elemento</th>
										<th class="py-2 pr-3 font-semibold">Resultado</th>
										<th class="py-2 font-semibold">Observación</th>
									</tr>
								</thead>
								<tbody>
									<tr v-for="p in precargados" :key="p.fila" class="border-b border-borde/60 align-top">
										<td class="py-2 pr-3">
											<span class="block font-mono text-xs text-tinta-tenue">{{ p.codigo }}</span>{{ p.nombre }}
										</td>
										<td class="py-2 pr-3">
											<span class="rounded-full px-2 py-0.5 text-xs font-semibold" :class="TONO[p.resultado]">{{ NOMBRE_RESULTADO[p.resultado] }}</span>
										</td>
										<td class="py-2 text-tinta-suave">{{ p.notas || "—" }}</td>
									</tr>
								</tbody>
							</table>
						</div>
						<UButton v-if="enEjecucion" class="mt-3" variant="soft" label="Crear hallazgos desde todos los precargados" :loading="ocupado" @click="generarHallazgos">
							<template #leading><Flag :size="16" aria-hidden="true" /></template>
						</UButton>
						<p class="m-0 mt-2 text-xs text-tinta-tenue">No cumple → no conformidad menor; cumple parcialmente → observación.</p>
					</div>

					<div class="rounded-panel border border-borde bg-superficie p-4">
						<p class="m-0 mb-2 font-bold text-tinta">Hallazgos de la auditoría</p>
						<p v-if="!datos.hallazgos.length" class="m-0 text-sm text-tinta-tenue">Sin hallazgos registrados.</p>
						<ul class="m-0 grid list-none gap-2 p-0">
							<li v-for="h in datos.hallazgos" :key="h.hallazgo" class="rounded-control border border-borde p-3">
								<div class="flex flex-wrap items-center gap-2 text-xs">
									<a :href="enDesk.hallazgo(h.hallazgo)" class="font-mono text-accion underline">{{ h.hallazgo }}</a>
									<span class="rounded-full bg-superficie-3 px-2 py-0.5 font-semibold text-tinta-suave">{{ NOMBRE_TIPO[h.tipo] ?? h.tipo }}</span>
									<span class="text-tinta-tenue">{{ h.estado }}</span>
									<span v-if="h.codigo" class="font-mono text-tinta-tenue">· {{ h.codigo }}</span>
								</div>
								<p class="m-0 mt-1 line-clamp-3 whitespace-pre-line text-sm text-tinta">{{ h.descripcion }}</p>
							</li>
						</ul>
					</div>

					<form v-if="enEjecucion" class="grid gap-2 rounded-panel border border-borde bg-superficie p-4" @submit.prevent="crearHallazgo">
						<p class="m-0 font-bold text-tinta">Agregar hallazgo u oportunidad de mejora</p>
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Clasificación</span>
							<select v-model="nuevo.tipo" class="rounded-control border border-borde bg-superficie px-3 py-2">
								<option v-for="t in TIPOS_HALLAZGO" :key="t" :value="t">{{ NOMBRE_TIPO[t] ?? t }}</option>
							</select>
						</label>
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Descripción</span>
							<textarea v-model="nuevo.descripcion" rows="3" required class="rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<UButton type="submit" class="w-fit" label="Agregar hallazgo" :loading="ocupado" :disabled="!nuevo.descripcion.trim()" />
					</form>
				</div>

				<!-- Resumen y finalización -->
				<div v-else class="grid gap-4">
					<div class="grid gap-3 sm:grid-cols-3">
						<div class="rounded-panel border border-borde bg-superficie p-4">
							<p class="m-0 text-xs font-semibold text-tinta-tenue">Cumplimiento de registros</p>
							<p class="m-0 text-3xl font-bold text-tinta">{{ porcentaje(datos.resumen.cumplimiento) }}</p>
							<p class="m-0 text-xs text-tinta-tenue">Σ puntos {{ cifra(datos.resumen.puntos) }} / {{ cifra(datos.resumen.posibles) }}</p>
						</div>
						<div class="rounded-panel border border-borde bg-superficie p-4">
							<p class="m-0 text-xs font-semibold text-tinta-tenue">Indicadores con meta cumplida</p>
							<p class="m-0 text-3xl font-bold text-tinta">
								{{ datos.resumen.indicadores_con_dato ? porcentaje((100 * datos.resumen.indicadores_en_meta) / datos.resumen.indicadores_con_dato) : "—" }}
							</p>
							<p class="m-0 text-xs text-tinta-tenue">
								{{ datos.resumen.indicadores_en_meta }} de {{ datos.resumen.indicadores_con_dato }} con dato
							</p>
						</div>
						<div class="rounded-panel border border-borde bg-superficie p-4">
							<p class="m-0 text-xs font-semibold text-tinta-tenue">Avance de la evaluación</p>
							<p class="m-0 text-3xl font-bold text-tinta">{{ avance }} %</p>
							<p class="m-0 text-xs text-tinta-tenue">{{ datos.resumen.evaluados }} de {{ datos.resumen.total }} elementos</p>
						</div>
					</div>

					<div v-if="enEjecucion" class="rounded-panel border border-borde bg-superficie p-4">
						<p class="m-0 font-bold text-tinta">Finalizar auditoría</p>
						<div v-if="pendientes.length" class="mt-2 rounded-control border border-aviso/40 bg-relleno-aviso/10 p-3">
							<p class="m-0 mb-2 text-sm font-semibold text-aviso">Faltan {{ pendientes.length }} elemento(s) para poder finalizar</p>
							<ul class="m-0 grid max-h-72 list-none gap-1 overflow-auto p-0">
								<li v-for="x in pendientes" :key="x.fila" class="flex items-center gap-2 text-sm">
									<button type="button" class="font-mono text-xs font-semibold text-accion underline" @click="irPendiente(x.fila)">Ir a {{ x.codigo }}</button>
									<span class="text-tinta-suave">{{ x.motivo }}</span>
								</li>
							</ul>
						</div>
						<p v-else class="m-0 mt-2 flex items-center gap-2 rounded-control bg-relleno-exito/10 p-3 text-sm text-exito">
							<TickCircle :size="18" aria-hidden="true" /> Todo está completo. Al finalizar, la auditoría pasa a verificación de la DPGC
							(solo lectura para el auditor).
						</p>
						<UButton v-if="datos.puede.finalizar" class="mt-3" label="Finalizar auditoría" :disabled="!puedeFinalizar || ocupado" @click="confirmar = 'finalizar'" />
					</div>
				</div>
			</template>

			<!-- Confirmación -->
			<div
				v-if="confirmar"
				class="fixed inset-0 z-50 grid place-items-center bg-tinta/40 p-4"
				role="dialog"
				aria-modal="true"
				aria-labelledby="titulo-confirmar"
				@click.self="confirmar = null"
				@keydown.esc="confirmar = null"
			>
				<div class="w-full max-w-md rounded-panel border border-borde bg-superficie p-5">
					<p id="titulo-confirmar" class="m-0 text-lg font-bold text-tinta">
						{{ confirmar === "iniciar" ? "¿Iniciar la auditoría?" : "¿Finalizar la auditoría?" }}
					</p>
					<p class="m-0 mt-2 text-sm text-tinta-suave">
						{{
							confirmar === "iniciar"
								? "Se fijan los criterios de la ficha: desde entonces no se añaden ni quitan puntos, solo se anotan resultados."
								: "Se completan las listas y la auditoría pasa a verificación de la DPGC. Ya no podrá cambiar los resultados salvo que se la devuelvan."
						}}
					</p>
					<div class="mt-4 flex justify-end gap-2">
						<UButton color="neutral" variant="ghost" label="Cancelar" @click="confirmar = null" />
						<UButton :label="confirmar === 'iniciar' ? 'Iniciar' : 'Finalizar'" :loading="ocupado" @click="accion(confirmar!)" />
					</div>
				</div>
			</div>
		</template>
	</section>
</template>

<script setup lang="ts">
// Evidencias por estándar (1.27.0): la matriz de autoevaluación con la que trabajan las escuelas. Una fila por evidencia
// que pide el modelo, bajo su estándar y su criterio, con su avance y sus archivos en la misma fila.
import { ArrowDown2, Danger, DocumentText, FolderUp, Link, Refresh, Search, Upload } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute } from "vue-router"
import {
	type AnotacionEvidencia,
	api,
	type CambioMatriz,
	type CriterioMatriz,
	ErrorApi,
	type FilaEvidencia,
	type MatrizEvidencias,
	type OpcionAutoevaluacion,
} from "../api"
import { fechaCorta, usarAltoEnPortada } from "../auditoria/comun"
import BarraAvance from "../componentes/BarraAvance.vue"
import { ESTADO } from "../evidencias/comun"
import PanelEvidencia from "../evidencias/PanelEvidencia.vue"
import SubirCarpeta from "../evidencias/SubirCarpeta.vue"
import { cifra, pct } from "../graficos/formato"
import { segun, sinTildes } from "../texto"

const ruta = useRoute()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const CLAVE = "sgc.evidencias.autoevaluacion"
const lista = ref<OpcionAutoevaluacion[] | null>(null)
const elegida = ref<string | undefined>()
const datos = ref<MatrizEvidencias | null>(null)
const cargando = ref(true)
const error = ref<string | null>(null)

async function iniciar() {
	error.value = null
	cargando.value = true
	try {
		lista.value = await api.autoevaluaciones()
		const pedida = [ruta.query.ae, localStorage.getItem(CLAVE)].find((x) => lista.value?.some((a) => a.autoevaluacion === x))
		elegida.value = String(pedida ?? lista.value[0]?.autoevaluacion ?? "") || undefined
		if (!elegida.value) cargando.value = false
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudieron cargar las autoevaluaciones."
		cargando.value = false
	}
}
onMounted(iniciar)
async function cargar(nombre: string) {
	error.value = null
	cargando.value = true
	try {
		const m = await api.matriz(nombre)
		if (elegida.value !== nombre) return
		datos.value = m
		if (!m.estandares.some((e) => e.estandar === estandar.value)) estandar.value = m.estandares[0]?.estandar ?? TODOS
		localStorage.setItem(CLAVE, nombre)
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la matriz."
	} finally {
		if (elegida.value === nombre) cargando.value = false
	}
}

const actual = computed(() => lista.value?.find((a) => a.autoevaluacion === elegida.value))
const nombreDe = (a: OpcionAutoevaluacion) => [a.programa_nombre, a.sede_nombre].filter(Boolean).join(" · ")
const opciones = computed(() => {
	const nombres = (lista.value ?? []).map(nombreDe)
	return (lista.value ?? []).map((a) => {
		const repetido = nombres.filter((n) => n === nombreDe(a)).length > 1
		return { label: repetido ? `${nombreDe(a)} · ${a.titulo}` : nombreDe(a), value: a.autoevaluacion }
	})
})
const sedes = computed(() => [...new Set((lista.value ?? []).map((a) => a.sede_nombre).filter((s) => s !== null))])

// ---- Qué se ve
const TODOS = "todos"
type Filtro = "todas" | "sin_archivo" | "pendientes" | "por_mejorar"
const FILTROS: { valor: Filtro; nombre: string; pasa: (f: FilaEvidencia) => boolean }[] = [
	{ valor: "todas", nombre: "Todas", pasa: () => true },
	{ valor: "sin_archivo", nombre: "Sin archivo", pasa: (f) => !f.no_aplica && !f.archivos.length },
	{ valor: "pendientes", nombre: "Sin valorar", pasa: (f) => f.valoracion === "Pendiente" },
	{ valor: "por_mejorar", nombre: "Por mejorar", pasa: (f) => f.valoracion === "En proceso" || f.valoracion === "No logrado" },
]
const estandar = ref<string>(TODOS)
const filtro = ref<Filtro>("todas")
const texto = ref("")
watch(elegida, (n) => {
	datos.value = null
	texto.value = ""
	if (n) cargar(n)
})
// Se busca en toda la matriz, no solo en el estándar que se está viendo.
const buscando = computed(() => texto.value.trim().length > 0)
const visibles = computed(() => {
	const pasa = FILTROS.find((f) => f.valor === filtro.value)?.pasa ?? (() => true)
	const palabras = sinTildes(texto.value).split(/\s+/).filter(Boolean)
	return (datos.value?.criterios ?? [])
		.filter((c) => buscando.value || estandar.value === TODOS || c.estandar === estandar.value)
		.map((c) => ({
			...c,
			evidencias: c.evidencias.filter((f) => {
				const donde = sinTildes([c.codigo, c.denominacion, f.codigo, f.descripcion, f.responsable_nombre, ...f.archivos.map((a) => a.titulo)].filter(Boolean).join(" "))
				return pasa(f) && palabras.every((p) => donde.includes(p))
			}),
		}))
		.filter((c) => c.evidencias.length || (filtro.value === "todas" && !buscando.value))
})
const cuenta = (valor: Filtro) => {
	const pasa = FILTROS.find((f) => f.valor === valor)?.pasa ?? (() => true)
	return (datos.value?.criterios ?? [])
		.filter((c) => buscando.value || estandar.value === TODOS || c.estandar === estandar.value)
		.reduce((n, c) => n + c.evidencias.filter(pasa).length, 0)
}
const grupos = computed(() =>
	(datos.value?.estandares ?? [])
		.map((e) => ({ ...e, criterios: visibles.value.filter((c) => c.estandar === e.estandar) }))
		.filter((e) => e.criterios.length),
)

// ---- Escribir
const guardando = ref<Set<string>>(new Set())
const fallos = ref<Record<string, string>>({})
const aviso = ref<string | null>(null)
const abierta = ref<{ valoracion: string; fila: string; avance?: number } | null>(null)
const carpeta = ref(false)

function aplicar(c: CambioMatriz) {
	const d = datos.value
	if (!d) return
	const i = d.criterios.findIndex((x) => x.valoracion === c.criterio.valoracion)
	if (i >= 0) d.criterios[i] = c.criterio
	d.resumen = c.resumen
	d.estandares = c.estandares
}
async function escribir(fila: string, fn: () => Promise<CambioMatriz>): Promise<boolean> {
	guardando.value.add(fila)
	delete fallos.value[fila]
	try {
		aplicar(await fn())
		return true
	} catch (e) {
		fallos.value[fila] = e instanceof ErrorApi ? e.message : "No se pudo guardar. Revise su conexión."
		return false
	} finally {
		guardando.value.delete(fila)
	}
}
async function anotarAvance(c: CriterioMatriz, f: FilaEvidencia, evento: Event) {
	const campo = evento.target as HTMLInputElement
	const vacio = campo.value.trim() === ""
	const valor = vacio ? 0 : Number(campo.value)
	if ((vacio && f.avance === null) || valor === f.avance) return
	if (Number.isNaN(valor) || valor < 0 || valor > 100) {
		fallos.value[f.fila] = "El avance va de 0 a 100."
		return
	}
	if (!vacio && valor === 0 && !f.observacion) {
		// Un 0 % se registra con su brecha: se abre la evidencia para escribirla.
		campo.value = f.avance === null ? "" : String(f.avance)
		abrir(c, f, 0)
		return
	}
	const bien = await escribir(f.fila, () => api.anotarEvidencia(c.valoracion, f.fila, { avance: valor }))
	if (!bien) campo.value = f.avance === null ? "" : String(f.avance)
}
async function subir(valoracion: string, f: FilaEvidencia, archivos: File[]) {
	aviso.value = null
	const limite = (datos.value?.limite_mb ?? 25) * 1024 * 1024
	let subidos = 0
	for (const a of archivos) {
		if (a.size > limite) {
			fallos.value[f.fila] = `«${a.name}» supera ${datos.value?.limite_mb} MB. Añádalo como enlace.`
			break
		}
		if (!(await escribir(f.fila, () => api.aportarArchivo(valoracion, f.fila, a)))) break
		subidos++
	}
	if (subidos) aviso.value = `${f.codigo}: ${subidos} ${segun(subidos, "archivo subido", "archivos subidos")}.${f.avance === null && !f.no_aplica ? " Ahora indique su avance." : ""}`
}
let destinoArchivo: { valoracion: string; f: FilaEvidencia } | null = null
const campoArchivo = ref<HTMLInputElement | null>(null)
function pedirArchivo(c: CriterioMatriz, f: FilaEvidencia) {
	destinoArchivo = { valoracion: c.valoracion, f }
	campoArchivo.value?.click()
}
function archivoElegido(e: Event) {
	const campo = e.target as HTMLInputElement
	const archivos = [...(campo.files ?? [])]
	campo.value = ""
	if (destinoArchivo && archivos.length) subir(destinoArchivo.valoracion, destinoArchivo.f, archivos)
}
const encima = ref<string | null>(null)
function soltar(c: CriterioMatriz, f: FilaEvidencia, e: DragEvent) {
	encima.value = null
	const archivos = [...(e.dataTransfer?.files ?? [])]
	if (datos.value?.puede_aportar && archivos.length) subir(c.valoracion, f, archivos)
}

// ---- La evidencia abierta en el panel
function abrir(c: CriterioMatriz, f: FilaEvidencia, avance?: number) {
	aviso.value = null
	delete fallos.value[f.fila]
	abierta.value = { valoracion: c.valoracion, fila: f.fila, avance }
}
const enPanel = computed(() => {
	const c = datos.value?.criterios.find((x) => x.valoracion === abierta.value?.valoracion)
	const f = c?.evidencias.find((x) => x.fila === abierta.value?.fila)
	return c && f ? { c, f } : null
})
// El orden se fija al abrir: si al guardar la fila deja de cumplir el filtro, «siguiente» sigue siendo la siguiente.
const orden = ref<{ valoracion: string; fila: string }[]>([])
watch(
	() => Boolean(abierta.value),
	(si) => {
		if (si) orden.value = visibles.value.flatMap((c) => c.evidencias.map((f) => ({ valoracion: c.valoracion, fila: f.fila })))
	},
)
const siguiente = computed(() => orden.value[orden.value.findIndex((o) => o.fila === abierta.value?.fila) + 1] ?? null)
async function guardarPanel(valores: AnotacionEvidencia, seguir: boolean) {
	const p = enPanel.value
	if (!p) return
	const proxima = siguiente.value
	const cambia = Object.keys(valores).length > 0
	if (cambia && !(await escribir(p.f.fila, () => api.anotarEvidencia(p.c.valoracion, p.f.fila, valores)))) return
	abierta.value = seguir ? proxima : null
	if (cambia && !seguir) aviso.value = `${p.f.codigo} guardada.`
}
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-evidencias" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<input ref="campoArchivo" type="file" multiple class="hidden" @change="archivoElegido" />
		<div class="flex flex-wrap items-end justify-between gap-3">
			<div class="grid gap-2">
				<h1 id="titulo-evidencias" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Evidencias por estándar</h1>
				<label v-if="opciones.length" class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Programa y sede
					<USelectMenu v-model="elegida" :items="opciones" value-key="value" :search-input="{ placeholder: 'Buscar programa' }" class="w-96 max-w-full">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						<template #empty>Sin coincidencias</template>
					</USelectMenu>
				</label>
			</div>
			<UButton v-if="datos?.puede_aportar" color="neutral" variant="outline" label="Subir una carpeta" @click="carpeta = true">
				<template #leading><FolderUp :size="18" aria-hidden="true" /></template>
			</UButton>
		</div>

		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="elegida && lista ? cargar(elegida) : iniciar()">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
		<div v-else-if="cargando && !datos" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
			<USkeleton class="h-72 w-full" />
		</div>
		<p v-else-if="!datos" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
			Todavía no hay autoevaluaciones iniciadas de sus programas. Cuando la dirección de calidad inicie una, su matriz aparece aquí.
		</p>

		<template v-else>
			<div class="grid gap-2 rounded-panel border border-borde bg-superficie p-4">
				<div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
					<p class="m-0 text-sm text-tinta-suave">
						<strong class="font-display text-2xl tabular-nums text-tinta">{{ pct(datos.resumen.avance) }}</strong> de avance
					</p>
					<p class="m-0 text-sm text-tinta-suave">
						{{ datos.resumen.con_archivo }} de {{ datos.resumen.evidencias }} evidencias con archivo o enlace · {{ datos.resumen.pendientes }} sin valorar
					</p>
				</div>
				<BarraAvance :avance="datos.resumen.avance" :valoracion="datos.resumen.valoracion" :umbral="datos.umbrales.evaluacion_externa" etiqueta="Avance de la autoevaluación" />
				<p class="m-0 text-xs text-tinta-tenue">
					{{ [actual?.marco_nombre, actual?.periodo].filter(Boolean).join(" · ") }}. Logrado desde {{ datos.umbrales.logrado }} %, en proceso con más de {{ datos.umbrales.en_proceso }} %.
				</p>
			</div>

			<nav class="flex gap-2 overflow-x-auto pb-1" aria-label="Estándares">
				<button
					v-for="e in datos.estandares"
					:key="e.estandar"
					type="button"
					class="grid min-w-19 flex-1 gap-1 rounded-control border px-2.5 py-2 text-left transition-colors duration-150"
					:class="estandar === e.estandar && !buscando ? 'border-accion bg-accion/5' : 'border-borde bg-superficie hover:bg-superficie-2'"
					:aria-current="estandar === e.estandar && !buscando ? 'true' : undefined"
					:title="e.denominacion"
					@click="((estandar = e.estandar), (texto = ''))"
				>
					<span class="text-sm font-bold text-tinta">{{ e.codigo }}</span>
					<span class="flex items-center gap-1.5 text-xs tabular-nums text-tinta-suave">
						<span class="size-2 shrink-0 rounded-full" :class="ESTADO[e.valoracion === 'Sin empezar' ? 'Pendiente' : e.valoracion].punto" aria-hidden="true" />
						{{ pct(e.avance, 0) }}
						<span class="sr-only">{{ e.valoracion }}. {{ e.denominacion }}</span>
					</span>
				</button>
				<button
					type="button"
					class="min-w-16 rounded-control border px-2.5 py-2 text-sm font-bold text-tinta transition-colors duration-150"
					:class="estandar === TODOS && !buscando ? 'border-accion bg-accion/5' : 'border-borde bg-superficie hover:bg-superficie-2'"
					:aria-current="estandar === TODOS && !buscando ? 'true' : undefined"
					@click="((estandar = TODOS), (texto = ''))"
				>
					Todos
				</button>
			</nav>

			<div class="flex flex-wrap items-center gap-3">
				<label class="flex w-72 items-center gap-2 rounded-control border border-borde bg-superficie px-3 py-1.5">
					<Search :size="16" class="text-tinta-tenue" aria-hidden="true" />
					<span class="sr-only">Buscar en toda la matriz</span>
					<input v-model="texto" type="search" placeholder="Buscar en toda la matriz" class="min-w-0 flex-1 border-0 bg-transparent text-sm text-tinta outline-none" />
				</label>
				<div class="flex flex-wrap gap-1" role="group" aria-label="Mostrar">
					<UButton
						v-for="f in FILTROS"
						:key="f.valor"
						size="sm"
						color="neutral"
						:variant="filtro === f.valor ? 'solid' : 'ghost'"
						:aria-pressed="filtro === f.valor"
						:label="`${f.nombre} (${cuenta(f.valor)})`"
						@click="filtro = f.valor"
					/>
				</div>
			</div>

			<p v-if="aviso" role="status" class="m-0 rounded-panel border border-exito/40 bg-relleno-exito/10 p-3 text-sm text-exito">{{ aviso }}</p>
			<p v-if="!grupos.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">Ninguna evidencia coincide.</p>

			<div v-for="g in grupos" :key="g.estandar" class="overflow-x-auto rounded-panel border border-borde bg-superficie">
				<table class="w-full min-w-[920px] table-fixed border-collapse text-sm">
					<caption class="border-b border-borde px-4 py-3 text-left">
						<span class="font-display text-base font-bold text-tinta">{{ g.codigo }}. {{ g.denominacion }}</span>
						<span class="ml-3 text-sm tabular-nums text-tinta-suave">{{ pct(g.avance) }}</span>
					</caption>
					<thead>
						<tr class="border-b border-borde text-left align-top text-xs text-tinta-tenue">
							<th class="w-[34%] px-4 py-2 font-semibold">Evidencia que pide el modelo</th>
							<th class="w-32 px-3 py-2 font-semibold">Avance</th>
							<th class="w-[26%] px-3 py-2 font-semibold">Archivos y enlaces</th>
							<th class="px-3 py-2 font-semibold">Brecha y responsable</th>
							<th class="w-24 px-3 py-2"><span class="sr-only">Abrir</span></th>
						</tr>
					</thead>
					<tbody v-for="c in g.criterios" :key="c.valoracion">
						<tr class="border-b border-borde bg-superficie-2">
							<th colspan="5" scope="rowgroup" class="px-4 py-2 text-left font-normal text-tinta">
								<strong>{{ c.codigo }}</strong> {{ c.denominacion }}
								<span v-if="!c.evidencias.length" class="text-tinta-tenue"> · Este criterio no tiene evidencias definidas en el modelo.</span>
							</th>
						</tr>
						<tr
							v-for="f in c.evidencias"
							:key="f.fila"
							class="border-b border-borde/60 align-top transition-colors duration-150 last:border-0"
							:class="encima === f.fila ? 'bg-accion/10' : ''"
							@dragover.prevent="datos.puede_aportar && (encima = f.fila)"
							@dragleave="encima = null"
							@drop.prevent="soltar(c, f, $event)"
						>
							<td class="px-4 py-3">
								<span class="mr-1 font-bold text-tinta-suave">{{ f.codigo }}</span>
								<span class="text-tinta">{{ f.descripcion }}</span>
								<p v-if="fallos[f.fila] && abierta?.fila !== f.fila" role="alert" class="m-0 mt-1 text-xs text-peligro">{{ fallos[f.fila] }}</p>
							</td>
							<td class="px-3 py-3">
								<label v-if="datos.puede_editar && !f.no_aplica" class="flex items-center gap-1 text-tinta-suave">
									<span class="sr-only">Avance de {{ f.codigo }} en el criterio {{ c.codigo }}</span>
									<input
										type="number"
										min="0"
										max="100"
										inputmode="decimal"
										:value="f.avance === null ? '' : cifra(f.avance)"
										placeholder="—"
										:disabled="guardando.has(f.fila)"
										class="w-16 rounded-control border border-borde bg-superficie px-2 py-1 text-right [font-family:inherit] tabular-nums text-tinta disabled:opacity-60"
										@change="anotarAvance(c, f, $event)"
										@keydown.enter="($event.target as HTMLInputElement).blur()"
									/>
									%
								</label>
								<span v-else-if="f.avance !== null" class="tabular-nums text-tinta">{{ pct(f.avance) }}</span>
								<span class="mt-1 flex items-center gap-1.5 text-xs text-tinta-suave">
									<span class="size-2 shrink-0 rounded-full" :class="ESTADO[f.valoracion].punto" aria-hidden="true" />{{ ESTADO[f.valoracion].nombre }}
								</span>
							</td>
							<td class="px-3 py-3">
								<ul v-if="f.archivos.length" class="m-0 mb-1 grid list-none gap-1 p-0">
									<li v-for="a in f.archivos.slice(0, 3)" :key="a.evidencia" class="flex items-start gap-1.5">
										<component :is="a.es_enlace ? Link : DocumentText" :size="16" class="mt-0.5 shrink-0 text-tinta-tenue" aria-hidden="true" />
										<a :href="a.url ?? undefined" target="_blank" rel="noopener" class="line-clamp-2 min-w-0 break-words text-accion underline">{{ a.titulo }}</a>
									</li>
								</ul>
								<button v-if="f.archivos.length > 3" type="button" class="mb-1 text-xs text-accion underline" @click="abrir(c, f)">y {{ f.archivos.length - 3 }} más</button>
								<UButton v-if="datos.puede_aportar && !f.no_aplica" size="xs" color="neutral" variant="outline" label="Subir archivo" :loading="guardando.has(f.fila)" :disabled="guardando.has(f.fila)" @click="pedirArchivo(c, f)">
									<template #leading><Upload :size="14" aria-hidden="true" /></template>
								</UButton>
								<span v-else-if="!f.archivos.length" class="text-tinta-tenue">—</span>
							</td>
							<td class="px-3 py-3">
								<span v-if="f.observacion" class="line-clamp-3 text-tinta">{{ f.observacion }}</span>
								<span v-if="f.responsable_nombre || f.plazo" class="block text-xs text-tinta-tenue">{{ [f.responsable_nombre, f.plazo ? `hasta ${fechaCorta(f.plazo)}` : null].filter(Boolean).join(" · ") }}</span>
								<span v-if="!f.observacion && !f.responsable_nombre && !f.plazo" class="text-tinta-tenue">—</span>
							</td>
							<td class="px-3 py-3 text-right">
								<UButton size="sm" color="neutral" variant="ghost" :label="datos.puede_editar ? 'Editar' : 'Ver'" :aria-label="`${datos.puede_editar ? 'Editar' : 'Ver'} ${f.codigo} del criterio ${c.codigo}`" @click="abrir(c, f)" />
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</template>

		<PanelEvidencia
			v-if="enPanel && datos"
			:criterio="enPanel.c"
			:fila="enPanel.f"
			:editable="datos.puede_editar"
			:aportable="datos.puede_aportar"
			:personas="datos.personas"
			:limite-mb="datos.limite_mb"
			:ocupado="guardando.has(enPanel.f.fila)"
			:error="fallos[enPanel.f.fila] ?? null"
			:hay-siguiente="Boolean(siguiente)"
			:avance-inicial="abierta?.avance"
			@cerrar="abierta = null"
			@guardar="guardarPanel"
			@archivos="subir(enPanel.c.valoracion, enPanel.f, $event)"
			@enlace="(e, t) => enPanel && escribir(enPanel.f.fila, () => api.aportarEnlace(enPanel!.c.valoracion, enPanel!.f.fila, e, t))"
			@quitar="(e) => enPanel && escribir(enPanel.f.fila, () => api.quitarArchivo(enPanel!.c.valoracion, enPanel!.f.fila, e))"
		/>
		<SubirCarpeta v-if="carpeta && datos" :matriz="datos" :sede="actual?.sede_nombre ?? null" :sedes="sedes" :programa="actual ? nombreDe(actual) : ''" @cerrar="carpeta = false" @cambio="aplicar" />
	</section>
</template>

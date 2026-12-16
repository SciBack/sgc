<script setup lang="ts">
// Tablero de auditoría interna (diseño del 15-dic-2026). Solo lee: los estados, los permisos, los puntos y
// los cortes los decide el servidor; cada cifra lleva a su lista en el Desk.
import { Activity, ArrowDown2, Calendar, Chart, Danger, Flag, Paperclip, Refresh, TaskSquare, Timer } from "reicon-vue"
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, ErrorApi, type EstadoAuditoria, type TableroAuditoria } from "../api"
import Panel from "../componentes/Panel.vue"
import Tarjeta from "../componentes/Tarjeta.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import { etiquetaAuditoria, mapaRegistros, nivelDe, rankingCumplimiento } from "../graficos/opciones-auditoria"
import { segun } from "../texto"

const router = useRouter()
// Incrustado en la portada de Auditoría del Desk (iframe): sin título propio, el detalle se abre en otra pestaña
// y avisa su alto a la portada.
const incrustado = Boolean(useRoute().meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
let observador: ResizeObserver | null = null
function avisarAlto() {
	if (window.parent !== window && raiz.value) {
		window.parent.postMessage({ sgcAltura: raiz.value.scrollHeight }, window.location.origin)
	}
}
function abrirAuditoria(nombre: string) {
	if (incrustado) window.open(`/sgc/auditoria/${encodeURIComponent(nombre)}`, "_blank", "noopener")
	else router.push({ name: "auditoria-detalle", params: { auditoria: nombre } })
}
const datos = ref<TableroAuditoria | null>(null)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)
const programaAuditoria = ref<string | undefined>()
const proceso = ref<string | undefined>()
const sede = ref<string | undefined>()
const facultad = ref<string | undefined>()
const estado = ref<string | undefined>()
const modalidad = ref<string | undefined>()
let pedido = 0

async function cargar() {
	const este = ++pedido
	error.value = null
	try {
		const r = await api.auditorias({
			programa_auditoria: programaAuditoria.value,
			proceso: proceso.value,
			sede: sede.value,
			facultad: facultad.value,
			estado: estado.value,
			modalidad: modalidad.value,
		})
		if (este === pedido) datos.value = r
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el tablero."
	}
}

const estrecha = window.matchMedia("(max-width: 640px)")
const compacto = ref(estrecha.matches)
const alCambiarAncho = () => (compacto.value = estrecha.matches)
onMounted(() => {
	if (incrustado && raiz.value) {
		observador = new ResizeObserver(avisarAlto)
		observador.observe(raiz.value)
	}
	colores.value = leerColores()
	estrecha.addEventListener("change", alCambiarAncho)
	cargar()
})
onBeforeUnmount(() => {
	estrecha.removeEventListener("change", alCambiarAncho)
	observador?.disconnect()
})
watch([programaAuditoria, proceso, sede, facultad, estado, modalidad], cargar)

const auditorias = computed(() => datos.value?.auditorias ?? [])
// Las anuladas no se ejecutan: se cuentan en su estado, pero no en el cumplimiento.
const vigentes = computed(() => auditorias.value.filter((a) => a.estado !== "Anulada"))
const evaluadas = computed(() => vigentes.value.filter((a) => a.posibles > 0))
const hayFiltros = computed(() =>
	Boolean(programaAuditoria.value || proceso.value || sede.value || facultad.value || estado.value || modalidad.value),
)

// Las cifras se recalculan sobre lo filtrado: suma de puntos, nunca promedio de porcentajes.
const resumen = computed(() => {
	const a = auditorias.value
	const v = vigentes.value
	const puntos = v.reduce((s, x) => s + x.puntos, 0)
	const posibles = v.reduce((s, x) => s + x.posibles, 0)
	const cuenta = (e: EstadoAuditoria) => a.filter((x) => x.estado === e).length
	return {
		total: a.length,
		porEstado: ESTADOS.map((e) => ({ ...e, n: cuenta(e.valor) })),
		terminadas: cuenta("Ejecutada") + cuenta("Verificada") + cuenta("Informe emitido") + cuenta("Cerrada"),
		indicadoresConDato: v.reduce((s, x) => s + x.indicadores_con_dato, 0),
		indicadoresEnMeta: v.reduce((s, x) => s + x.indicadores_en_meta, 0),
		vencidas: a.filter((x) => x.vencida).length,
		puntos,
		posibles,
		cumplimiento: posibles ? (100 * puntos) / posibles : null,
		oficiales: a.filter((x) => x.oficial && x.posibles).length,
		sinHallazgo: a.reduce((s, x) => s + x.sin_hallazgo, 0),
		sinEvidencia: a.reduce((s, x) => s + x.sin_evidencia, 0),
		hallazgos: a.reduce((s, x) => s + x.hallazgos, 0),
	}
})
const nivel = computed(() => (datos.value ? nivelDe(resumen.value.cumplimiento, datos.value.umbrales) : null))

const ESTADOS: { valor: EstadoAuditoria; nombre: string; relleno: string; nota: string }[] = [
	{ valor: "Planificada", nombre: "Planificada", relleno: "bg-borde-fuerte", nota: "sin empezar" },
	{ valor: "En ejecucion", nombre: "En ejecución", relleno: "bg-info", nota: "el auditor está evaluando" },
	{ valor: "Ejecutada", nombre: "Ejecutada", relleno: "bg-relleno-aviso", nota: "la DPGC la verifica" },
	{ valor: "Verificada", nombre: "Verificada", relleno: "bg-info", nota: "falta emitir el informe" },
	{ valor: "Informe emitido", nombre: "Informe emitido", relleno: "bg-tinta-suave", nota: "falta aprobarlo y cerrar" },
	{ valor: "Cerrada", nombre: "Cerrada", relleno: "bg-relleno-exito", nota: "resultado oficial" },
	{ valor: "Anulada", nombre: "Anulada", relleno: "bg-borde", nota: "no se ejecuta" },
]

// Cumplimiento por la dependencia dueña del proceso (la API suma puntos; aquí solo se ordena y pinta).
const dependencias = computed(() => (datos.value?.por_dependencia ?? []).filter((d) => d.auditorias))

const opciones = computed(() => {
	const d = datos.value
	const c = colores.value
	if (!d || !c || !evaluadas.value.length) return null
	return {
		ranking: rankingCumplimiento(evaluadas.value, d.umbrales, c, compacto.value),
		mapa: mapaRegistros(evaluadas.value, d.registros, c, compacto.value),
	}
})
const altoFilas = (n: number) => `${Math.max(12, n * 2.1 + 3)}rem`
const rankingOrdenado = computed(() => [...evaluadas.value].sort((a, b) => (b.cumplimiento ?? 0) - (a.cumplimiento ?? 0)))
function abrir(i: number) {
	const a = rankingOrdenado.value[i]
	if (a) abrirAuditoria(a.auditoria)
}
function abrirCelda(_i: number, valor: unknown) {
	const fila = (valor as number[])[1]
	const orden = [...evaluadas.value].sort((a, b) => (b.cumplimiento ?? -1) - (a.cumplimiento ?? -1))
	const a = orden[fila]
	if (a) abrirAuditoria(a.auditoria)
}

// Los registros que más fallan en el conjunto: un registro que falla en muchos programas es del proceso.
const registrosCriticos = computed(() =>
	[...(datos.value?.registros ?? [])]
		.map((r) => {
			const evaluados = r.conformes + r.parciales + r.no_conformes
			return { ...r, evaluados, perdida: evaluados ? (100 * (r.no_conformes + r.parciales / 2)) / evaluados : 0 }
		})
		.filter((r) => r.evaluados)
		.sort((a, b) => b.perdida - a.perdida)
		.slice(0, 6),
)

// Del hallazgo a la mejora: cuánto llega a cada paso.
const embudo = computed(() => {
	const h = datos.value?.hallazgos
	if (!h) return []
	return [
		{ nombre: "Hallazgos", n: h.total, nota: "de las listas de verificación" },
		{ nombre: "No conformidades", n: h.no_conformidades, nota: "mayores y menores" },
		{ nombre: "Escaladas a NC", n: h.escalados, nota: "pasan a mejora continua" },
		{ nombre: "Con acción", n: h.acciones, nota: "plan de acción registrado" },
		{ nombre: "Eficaces", n: h.eficaces, nota: "verificada la eficacia" },
	]
})
const maxEmbudo = computed(() => Math.max(1, ...embudo.value.map((p) => p.n)))

function quitarFiltros() {
	programaAuditoria.value = proceso.value = sede.value = facultad.value = estado.value = modalidad.value = undefined
}
const fecha = (iso: string | null) =>
	iso ? new Date(`${iso}T12:00:00`).toLocaleDateString("es-PE", { day: "numeric", month: "short" }) : "—"
const COLOR_NIVEL = { Alto: "text-exito", Medio: "text-aviso", Bajo: "text-peligro" } as const
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-tablero" :class="incrustado ? 'bg-fondo p-1' : ''">
		<div v-if="!incrustado" class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
			<div class="min-w-0">
				<p class="mb-1 text-xs font-bold uppercase tracking-widest text-tinta-tenue">Auditoría interna</p>
				<h1 id="titulo-tablero" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta sm:text-3xl">
					Tablero de auditorías
				</h1>
				<p v-if="datos?.programa_auditoria" class="m-0 mt-1 text-sm text-tinta-suave">
					{{ datos.programa_auditoria.titulo }}
				</p>
			</div>
			<p class="m-0 max-w-xl text-sm text-tinta-suave">
				Cada punto de la lista vale 1 si es conforme, ½ si es parcial y 0 si no es conforme; «no aplica» no cuenta.
				Pulsa una auditoría para ver sus registros.
			</p>
		</div>

		<div class="mt-6 flex flex-wrap items-end gap-3" role="search" aria-label="Filtrar el tablero">
			<label v-if="(datos?.filtros.programas_auditoria.length ?? 0) > 1" class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Programa de auditoría
				<USelect v-model="programaAuditoria" :items="datos?.filtros.programas_auditoria ?? []" placeholder="Todos" class="w-72 max-w-full">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label v-if="(datos?.filtros.procesos.length ?? 0) > 1" class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Proceso
				<USelect v-model="proceso" :items="datos?.filtros.procesos ?? []" placeholder="Todos" class="w-72 max-w-full">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Sede
				<USelect v-model="sede" :items="datos?.filtros.sedes ?? []" placeholder="Todas" class="w-44" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Facultad
				<USelect v-model="facultad" :items="datos?.filtros.facultades ?? []" placeholder="Todas" class="w-72 max-w-full" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label v-if="(datos?.filtros.modalidades?.length ?? 0) > 0" class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Modalidad
				<USelect v-model="modalidad" :items="datos?.filtros.modalidades ?? []" placeholder="Todas" class="w-44" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Estado
				<USelect v-model="estado" :items="datos?.filtros.estados ?? []" placeholder="Todos" class="w-44" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<UButton v-if="hayFiltros" color="neutral" variant="ghost" label="Quitar filtros" @click="quitarFiltros" />
		</div>

		<div
			v-if="error"
			role="alert"
			class="mt-6 flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5"
		>
			<Danger :size="22" class="text-peligro" aria-hidden="true" />
			<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
			<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<template v-else>
			<!-- Cifras -->
			<div class="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
				<Tarjeta :icono="TaskSquare" etiqueta="Auditorías del programa" :valor="resumen.total" :nota="`${resumen.terminadas} terminadas`" :cargando="!datos" />
				<Tarjeta
					:icono="Chart"
					etiqueta="Cumplimiento"
					:valor="resumen.cumplimiento === null ? '—' : pct(resumen.cumplimiento)"
					:nota="`${cifra(resumen.puntos)} de ${resumen.posibles} puntos · ${segun(resumen.oficiales, '1 oficial', `${resumen.oficiales} oficiales`, 'aún ninguna oficial')}${resumen.indicadoresConDato ? ` · ${resumen.indicadoresEnMeta} de ${resumen.indicadoresConDato} indicadores en meta` : ''}`"
					:cargando="!datos"
				/>
				<Tarjeta :icono="Flag" etiqueta="Hallazgos" :valor="resumen.hallazgos" :nota="`${datos?.resumen.nc_sin_escalar ?? 0} no conformidades sin escalar`" :cargando="!datos" />
				<Tarjeta :icono="Timer" etiqueta="Vencidas" :valor="resumen.vencidas" nota="pasó su fecha y no terminan" :cargando="!datos" />
				<Tarjeta
					class="sm:col-span-2 xl:col-span-1"
					:icono="Paperclip"
					etiqueta="Por revisar"
					:valor="resumen.sinHallazgo + resumen.sinEvidencia"
					:nota="`${resumen.sinHallazgo} «no conforme» sin hallazgo · ${resumen.sinEvidencia} conformes sin evidencia`"
					:cargando="!datos"
				/>
			</div>

			<div v-if="!datos" class="mt-4 grid gap-4 lg:grid-cols-3" aria-busy="true">
				<USkeleton v-for="n in 3" :key="n" class="h-72 rounded-panel" />
			</div>

			<template v-else>
				<!-- Estado, registros que más fallan y del hallazgo a la mejora -->
				<div class="mt-4 grid gap-4 lg:grid-cols-3">
					<Panel id="titulo-estado" titulo="Estado del programa" :nota="`${resumen.total} auditorías · pulsa un estado para filtrar`">
						<div class="flex h-3 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
							<span v-for="e in resumen.porEstado" :key="e.valor" :class="e.relleno" :style="{ width: `${resumen.total ? (100 * e.n) / resumen.total : 0}%` }" />
						</div>
						<ul class="m-0 mt-4 grid list-none gap-1 p-0">
							<li v-for="e in resumen.porEstado" :key="e.valor">
								<button
									type="button"
									class="fila grid w-full grid-cols-[0.75rem_minmax(0,1fr)_auto] items-center gap-3 rounded-control px-2 py-1.5 text-left"
									:class="estado === e.valor ? 'bg-superficie-3' : ''"
									:aria-pressed="estado === e.valor"
									@click="estado = estado === e.valor ? undefined : e.valor"
								>
									<span class="size-3 rounded-full" :class="e.relleno" aria-hidden="true" />
									<span class="min-w-0">
										<span class="block text-sm font-semibold text-tinta">{{ e.nombre }}</span>
										<span class="block text-xs text-tinta-tenue">{{ e.nota }}</span>
									</span>
									<strong class="font-display text-xl tabular-nums text-tinta">{{ e.n }}</strong>
								</button>
							</li>
						</ul>
					</Panel>

					<Panel id="titulo-criticos" titulo="Registros que más fallan" nota="en todas las auditorías evaluadas · si falla en muchos programas, el problema es del proceso">
						<p v-if="!registrosCriticos.length" class="m-0 text-sm text-tinta-suave">
							Aparece en cuanto los auditores marquen los primeros puntos de sus listas.
						</p>
						<ul v-else class="m-0 grid list-none gap-3 p-0">
							<li v-for="r in registrosCriticos" :key="r.codigo" class="grid gap-1.5">
								<div class="flex items-baseline justify-between gap-3">
									<span class="min-w-0 text-sm text-tinta">
										<strong class="mr-1.5 tabular-nums">{{ r.codigo }}</strong>{{ r.nombre }}
									</span>
									<span class="shrink-0 text-xs text-tinta-tenue tabular-nums">{{ r.no_conformes }} ✕ · {{ r.parciales }} ½ · de {{ r.evaluados }}</span>
								</div>
								<div class="flex h-2.5 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
									<span class="bg-relleno-exito" :style="{ width: `${(100 * r.conformes) / r.evaluados}%` }" />
									<span class="bg-relleno-aviso" :style="{ width: `${(100 * r.parciales) / r.evaluados}%` }" />
									<span class="bg-relleno-peligro" :style="{ width: `${(100 * r.no_conformes) / r.evaluados}%` }" />
								</div>
							</li>
						</ul>
					</Panel>

					<Panel id="titulo-embudo" titulo="Del hallazgo a la mejora" nota="cuántos llegan a cada paso · la no conformidad se trata en Mejora continua">
						<ol class="m-0 grid list-none gap-2 p-0">
							<li v-for="(p, i) in embudo" :key="p.nombre" class="grid grid-cols-[minmax(0,10rem)_minmax(0,1fr)_2.5rem] items-center gap-3">
								<span class="min-w-0">
									<span class="block text-sm font-semibold text-tinta">{{ p.nombre }}</span>
									<span class="block truncate text-xs text-tinta-tenue">{{ p.nota }}</span>
								</span>
								<span class="h-6 overflow-hidden rounded-control bg-superficie-3" aria-hidden="true">
									<span
										class="block h-full rounded-control"
										:class="i === embudo.length - 1 ? 'bg-relleno-exito' : 'bg-info'"
										:style="{ width: `${(100 * p.n) / maxEmbudo}%`, opacity: 1 - i * 0.12 }"
									/>
								</span>
								<strong class="text-right font-display text-lg tabular-nums text-tinta">{{ p.n }}</strong>
							</li>
						</ol>
					</Panel>
				</div>

				<!-- Cumplimiento por auditoría -->
				<Panel
				id="titulo-cumplimiento"
				class="mt-4"
				titulo="Cumplimiento por auditoría"
				:nota="`líneas: medio (${datos.umbrales.medio} %) y alto (${datos.umbrales.alto} %) · * preliminar hasta que se apruebe el informe · pulsa una para abrirla`"
			>
				<Grafico
					v-if="opciones"
					:opciones="opciones.ranking"
					:alto="altoFilas(evaluadas.length)"
					descripcion="Cumplimiento de cada auditoría evaluada, de mayor a menor"
					@clic="abrir"
				/>
				<p v-else class="m-0 text-sm text-tinta-suave">Aparece en cuanto un auditor marque el primer punto de su lista.</p>
			</Panel>

				<!-- Cumplimiento por dependencia dueña del proceso -->
				<Panel
					v-if="dependencias.length"
					id="titulo-dependencias"
					class="mt-4"
					titulo="Cumplimiento por dependencia"
					:nota="`la unidad dueña del proceso auditado · suma de puntos · líneas: medio (${datos.umbrales.medio} %) y alto (${datos.umbrales.alto} %)`"
				>
					<ul class="m-0 grid list-none gap-3 p-0">
						<li v-for="d in dependencias" :key="d.dependencia ?? 'sin'" class="grid gap-1.5">
							<div class="flex items-baseline justify-between gap-3">
								<span class="min-w-0 text-sm text-tinta">{{ d.nombre }}</span>
								<span class="shrink-0 text-xs text-tinta-tenue tabular-nums">
									<strong class="mr-1 text-sm text-tinta">{{ d.cumplimiento === null ? "—" : pct(d.cumplimiento) }}</strong>
									{{ d.evaluadas }} de {{ d.auditorias }} evaluadas<template v-if="d.indicadores_con_dato"> · {{ d.indicadores_en_meta }} de {{ d.indicadores_con_dato }} indicadores en meta</template>
								</span>
							</div>
							<div class="relative h-2.5 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
								<span
									class="absolute inset-y-0 left-0"
									:class="{
										'bg-relleno-exito': nivelDe(d.cumplimiento, datos.umbrales) === 'Alto',
										'bg-relleno-aviso': nivelDe(d.cumplimiento, datos.umbrales) === 'Medio',
										'bg-relleno-peligro': nivelDe(d.cumplimiento, datos.umbrales) === 'Bajo',
									}"
									:style="{ width: `${d.cumplimiento ?? 0}%` }"
								/>
								<span class="absolute inset-y-0 w-px bg-tinta-tenue" :style="{ left: `${datos.umbrales.medio}%` }" />
								<span class="absolute inset-y-0 w-px bg-tinta" :style="{ left: `${datos.umbrales.alto}%` }" />
							</div>
						</li>
					</ul>
				</Panel>

				<!-- Mapa programas × registros -->
				<Panel
					v-if="opciones && datos.registros.length <= 40"
					id="titulo-mapa"
					class="mt-4"
					titulo="Programas × registros"
					nota="el resultado de cada registro en cada auditoría · pulsa una celda para abrir la auditoría"
				>
					<template #accion>
						<div class="flex flex-wrap gap-3 text-xs font-semibold text-tinta-suave">
							<span class="inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-relleno-exito" />Conforme</span>
							<span class="inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-relleno-aviso" />Parcial</span>
							<span class="inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-relleno-peligro" />No conforme</span>
							<span class="inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-borde" />No aplica</span>
						</div>
					</template>
					<Grafico
						:opciones="opciones.mapa"
						:alto="altoFilas(evaluadas.length)"
						descripcion="Resultado de cada registro en cada auditoría"
						@clic="abrirCelda"
					/>
				</Panel>

				<!-- Auditores y lista -->
				<div class="mt-4 grid gap-4 lg:grid-cols-5">
					<Panel id="titulo-auditores" class="lg:col-span-2" titulo="Carga de los auditores" nota="auditorías que lidera cada uno">
						<table class="w-full border-collapse text-sm">
							<thead class="text-xs text-tinta-suave">
								<tr>
									<th scope="col" class="py-2 text-left font-semibold">Auditor</th>
									<th scope="col" class="py-2 text-right font-semibold">Asignadas</th>
									<th scope="col" class="py-2 text-right font-semibold">Terminadas</th>
									<th scope="col" class="py-2 text-right font-semibold">Vencidas</th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="u in datos.auditores" :key="u.usuario" class="border-t border-borde">
									<th scope="row" class="py-2 text-left font-normal text-tinta">{{ u.nombre }}</th>
									<td class="py-2 text-right tabular-nums text-tinta">{{ u.asignadas }}</td>
									<td class="py-2 text-right tabular-nums text-tinta">{{ u.terminadas }}</td>
									<td class="py-2 text-right tabular-nums" :class="u.vencidas ? 'font-bold text-peligro' : 'text-tinta-tenue'">{{ u.vencidas }}</td>
								</tr>
							</tbody>
						</table>
					</Panel>

					<Panel id="titulo-lista" class="lg:col-span-3" titulo="Auditorías" :nota="`${auditorias.length} · las vencidas primero`">
						<div class="max-h-[26rem] overflow-auto">
							<ul class="m-0 grid list-none gap-0 p-0">
								<li
									v-for="a in [...auditorias].sort((x, y) => Number(y.vencida) - Number(x.vencida) || (x.fecha_plan ?? '').localeCompare(y.fecha_plan ?? ''))"
									:key="a.auditoria"
									class="border-t border-borde first:border-t-0"
								>
									<RouterLink
										:to="{ name: 'auditoria-detalle', params: { auditoria: a.auditoria } }"
										:target="incrustado ? '_blank' : undefined"
										class="fila grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 rounded-control px-2 py-2 no-underline"
									>
										<span class="min-w-0">
											<span class="block truncate text-sm font-semibold text-tinta">{{ etiquetaAuditoria(a) }}</span>
											<span class="block truncate text-xs text-tinta-tenue">
												{{ a.auditoria }} · {{ ESTADOS.find((e) => e.valor === a.estado)?.nombre }} · {{ a.lider }}
											</span>
										</span>
										<span class="inline-flex items-center gap-1 text-xs tabular-nums" :class="a.vencida ? 'font-bold text-peligro' : 'text-tinta-tenue'">
											<Calendar :size="14" aria-hidden="true" />{{ fecha(a.fecha_plan) }}
										</span>
										<span class="w-16 text-right text-sm font-bold tabular-nums" :class="COLOR_NIVEL[nivelDe(a.cumplimiento, datos.umbrales) ?? 'Alto']">
											<template v-if="a.cumplimiento !== null">{{ pct(a.cumplimiento, 0) }}</template>
											<Activity v-else :size="16" class="ml-auto text-tinta-tenue" aria-label="sin evaluar" />
										</span>
									</RouterLink>
								</li>
							</ul>
						</div>
					</Panel>
				</div>
				<p v-if="nivel" class="sr-only">Cumplimiento del conjunto: {{ nivel }}</p>
			</template>
		</template>
	</section>
</template>

<style scoped>
.fila {
	transition: background-color var(--duration-fast) var(--ease-out);
}
.fila:hover {
	background: var(--color-superficie-3);
}
</style>

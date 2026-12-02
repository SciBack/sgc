<script setup lang="ts">
import { Activity, ArrowDown2, ArrowRight2, Award, CloseCircle, Danger, Layer, Refresh, TaskSquare } from "reicon-vue"
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue"
import { useRouter } from "vue-router"
import { api, ErrorApi, type Programa, type Tablero } from "../api"
import EstadoValoracion from "../componentes/EstadoValoracion.vue"
import Panel from "../componentes/Panel.vue"
import Tarjeta from "../componentes/Tarjeta.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import Grafico from "../graficos/Grafico.vue"
import * as g from "../graficos/opciones"
import { segun } from "../texto"

const router = useRouter()
const datos = ref<Tablero | null>(null)
const cargando = ref(true)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)

// Filtros del servidor (cambian los datos) y programa elegido (solo enfoca los gráficos).
const sede = ref<string | undefined>()
const facultad = ref<string | undefined>()
const estandar = ref<string | undefined>()
const seleccionado = ref<string | undefined>()
let pedido = 0

async function cargar() {
	const este = ++pedido
	cargando.value = true
	error.value = null
	try {
		const r = await api.tablero({ sede: sede.value, facultad: facultad.value, estandar: estandar.value })
		if (este !== pedido) return
		datos.value = r
		if (!r.programas.some((p) => p.iniciada && p.autoevaluacion === seleccionado.value)) seleccionado.value = undefined
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el tablero."
	} finally {
		if (este === pedido) cargando.value = false
	}
}

// En pantallas estrechas los nombres de los programas se acortan para dejar sitio a las barras.
const estrecha = window.matchMedia("(max-width: 640px)")
const compacto = ref(estrecha.matches)
const alCambiarAncho = () => (compacto.value = estrecha.matches)

onMounted(() => {
	colores.value = leerColores()
	estrecha.addEventListener("change", alCambiarAncho)
	cargar()
})
onBeforeUnmount(() => estrecha.removeEventListener("change", alCambiarAncho))
watch([sede, facultad, estandar], cargar)

const iniciadas = computed(() => datos.value?.programas.filter((p) => p.iniciada) ?? [])
const planificadas = computed(() => datos.value?.programas.filter((p) => !p.iniciada) ?? [])
const porAvance = computed(() => [...iniciadas.value].sort((a, b) => b.avance - a.avance))
const programa = computed(() => iniciadas.value.find((p) => p.autoevaluacion === seleccionado.value))
const denominaciones = computed(() => new Map(datos.value?.estandares.map((e) => [e.estandar, e.denominacion]) ?? []))
const nombreEstandar = computed(() => datos.value?.filtros.estandares.find((e) => e.value === estandar.value)?.label)
const hayFiltros = computed(() => Boolean(sede.value || facultad.value || estandar.value || seleccionado.value))

// Lo que enseñan el velocímetro, la dona y las barras por estándar: un programa o el conjunto.
const foco = computed(() => {
	const d = datos.value
	if (!d) return null
	const p = programa.value
	if (p) {
		return {
			titulo: g.etiquetaPrograma(p),
			avance: p.avance,
			valoracion: p.valoracion,
			juicios: p,
			estandares: p.por_estandar.map((e) => ({ ...e, denominacion: denominaciones.value.get(e.estandar) })),
		}
	}
	return {
		titulo: null,
		avance: d.resumen.promedio,
		valoracion: d.resumen.valoracion,
		juicios: d.resumen,
		estandares: d.estandares,
	}
})

const faltan = computed(() => (datos.value && foco.value ? Math.max(0, datos.value.umbral - foco.value.avance) : 0))
const criteriosValorados = computed(() => {
	const j = foco.value?.juicios
	return j ? j.logrados + j.en_proceso + j.no_logrados + j.pendientes : 0
})

const opciones = computed(() => {
	const d = datos.value
	const c = colores.value
	const f = foco.value
	if (!d || !c || !f) return null
	return {
		velocimetro: g.velocimetro(f.avance, f.valoracion, d.umbrales, c),
		estandares: g.barrasPorEstandar(f.estandares, d.umbral, c, estandar.value),
		ranking: g.rankingProgramas(iniciadas.value, d.umbral, c, seleccionado.value, compacto.value),
		dona: g.donaCriterios(f.juicios, c),
		calor: g.mapaDeCalor(iniciadas.value, d.umbrales, c, compacto.value),
	}
})
// «promedio de los programas en curso», o «del programa en curso» cuando solo hay uno
const delConjunto = computed(() =>
	segun(iniciadas.value.length, "del programa en curso", "promedio de los programas en curso"),
)
const hayMapa = computed(() => iniciadas.value.some((p) => p.por_estandar.length))
const altoFilas = (n: number) => `${Math.max(12, n * 2.75 + 3)}rem`

function elegirPrograma(indice: number) {
	const p = porAvance.value[indice]
	if (p) seleccionado.value = seleccionado.value === p.autoevaluacion ? undefined : p.autoevaluacion
}
function elegirEstandar(indice: number) {
	const e = foco.value?.estandares[indice]
	if (e) estandar.value = estandar.value === e.estandar ? undefined : e.estandar
}
function abrirCelda(_indice: number, valor: unknown) {
	const p: Programa | undefined = porAvance.value[(valor as number[])[1]]
	if (p) router.push({ name: "autoevaluacion", params: { autoevaluacion: p.autoevaluacion } })
}
function quitarFiltros() {
	sede.value = facultad.value = estandar.value = seleccionado.value = undefined
}
</script>

<template>
	<section aria-labelledby="titulo-tablero">
		<div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
			<div class="min-w-0">
				<p class="mb-1 text-xs font-bold uppercase tracking-widest text-tinta-tenue">Acreditación</p>
				<h1 id="titulo-tablero" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta sm:text-3xl">
					Tablero de autoevaluaciones
				</h1>
			</div>
			<p class="m-0 max-w-xl text-sm text-tinta-suave">
				Un programa se acredita cuando todos sus estándares están logrados. Pulsa un programa o un estándar
				para enfocar el tablero en él.
			</p>
		</div>

		<!-- Filtros -->
		<div class="mt-6 flex flex-wrap items-end gap-3" role="search" aria-label="Filtrar el tablero">
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Sede
				<USelect v-model="sede" :items="datos?.filtros.sedes ?? []" placeholder="Todas" class="w-44" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Facultad
				<USelect v-model="facultad" :items="datos?.filtros.facultades ?? []" placeholder="Todas" class="w-64 max-w-full" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Estándar
				<USelect v-model="estandar" :items="datos?.filtros.estandares ?? []" placeholder="Todos" class="w-72 max-w-full" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<UButton v-if="programa" color="neutral" variant="soft" :label="`Programa: ${programa.programa}`" @click="seleccionado = undefined">
				<template #trailing><CloseCircle :size="16" aria-hidden="true" /></template>
			</UButton>
			<UButton v-if="hayFiltros" color="neutral" variant="ghost" label="Quitar filtros" @click="quitarFiltros" />
		</div>
		<p v-if="nombreEstandar" class="mt-3 text-sm text-tinta-suave" aria-live="polite">
			Avance de cada programa solo en el estándar <strong class="text-tinta">{{ nombreEstandar }}</strong>.
		</p>

		<!-- Error -->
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
			<div class="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
				<Tarjeta :icono="Layer" etiqueta="Estándares" :valor="datos?.resumen.estandares" nota="del modelo de acreditación" :cargando="!datos" />
				<Tarjeta :icono="TaskSquare" etiqueta="Criterios" :valor="datos?.resumen.criterios" nota="a valorar en cada programa" :cargando="!datos" />
				<Tarjeta
					:icono="Activity"
					etiqueta="Autoevaluaciones en curso"
					:valor="datos?.resumen.iniciadas"
					:sufijo="`de ${datos?.resumen.autoevaluaciones ?? 0}`"
					:nota="segun(planificadas.length, '1 planificada', `${planificadas.length} planificadas`, 'ninguna planificada')"
					:cargando="!datos"
				/>
				<Tarjeta
					:icono="Award"
					etiqueta="Listas para la evaluación externa"
					:valor="datos?.resumen.listas"
					:nota="`con el avance ≥ ${datos?.umbral ?? 75} %`"
					:cargando="!datos"
				/>
			</div>

			<div v-if="cargando && !datos" class="mt-4 grid gap-4 lg:grid-cols-3" aria-busy="true">
				<USkeleton v-for="n in 3" :key="n" class="h-72 rounded-panel" />
			</div>

			<Panel v-else-if="!iniciadas.length" id="titulo-vacio" titulo="Todavía no hay autoevaluaciones en curso" class="mt-4">
				<p class="m-0 text-sm text-tinta-suave">
					{{ hayFiltros ? "Ninguna con estos filtros." : "Los gráficos aparecen en cuanto un programa inicia su autoevaluación." }}
				</p>
			</Panel>

			<template v-else-if="opciones && foco">
				<!-- Velocímetro y estándares -->
				<div class="mt-4 grid gap-4 lg:grid-cols-3">
					<Panel
						id="titulo-velocimetro"
						:titulo="foco.titulo ? 'Avance del programa' : 'Avance promedio'"
						:nota="foco.titulo ?? segun(iniciadas.length, 'de la autoevaluación en curso', `de las ${iniciadas.length} autoevaluaciones en curso`)"
					>
						<Grafico
							:opciones="opciones.velocimetro"
							alto="14rem"
							:descripcion="`Avance ${foco.avance} %, ${foco.valoracion}`"
						/>
						<p class="m-0 text-center text-sm text-tinta-suave" aria-live="polite">
							<template v-if="faltan > 0">
								Faltan <strong class="text-tinta">{{ faltan.toFixed(1) }} puntos</strong> para la evaluación externa
							</template>
							<strong v-else class="text-exito">Alcanza la evaluación externa</strong>
						</p>
						<div v-if="programa" class="mt-3 flex justify-center">
							<UButton
								:to="{ name: 'autoevaluacion', params: { autoevaluacion: programa.autoevaluacion } }"
								color="neutral"
								variant="outline"
								size="sm"
								label="Ver el detalle"
							>
								<template #trailing><ArrowRight2 :size="14" aria-hidden="true" /></template>
							</UButton>
						</div>
					</Panel>

					<Panel
						id="titulo-estandares"
						class="lg:col-span-2"
						titulo="Avance por estándar"
						:nota="foco.titulo ? `de ${foco.titulo}` : `${delConjunto} · pulsa uno para filtrar`"
					>
						<Grafico
							:opciones="opciones.estandares"
							alto="17rem"
							descripcion="Avance de cada estándar con su estado"
							@clic="elegirEstandar"
						/>
					</Panel>
				</div>

				<!-- Ranking y criterios -->
				<div class="mt-4 grid gap-4 lg:grid-cols-5">
					<Panel id="titulo-ranking" class="lg:col-span-3" titulo="Avance por programa" nota="pulsa un programa para enfocar el tablero">
						<Grafico
							:opciones="opciones.ranking"
							:alto="altoFilas(iniciadas.length)"
							descripcion="Avance de cada programa en curso, de mayor a menor"
							@clic="elegirPrograma"
						/>
					</Panel>
					<Panel id="titulo-criterios" class="lg:col-span-2" titulo="Valoración de los criterios" :nota="foco.titulo ?? (iniciadas.length === 1 ? 'del programa en curso' : 'de los programas en curso')">
						<div class="relative">
							<Grafico
								:opciones="opciones.dona"
								alto="17rem"
								:descripcion="`${foco.juicios.logrados} logrados, ${foco.juicios.en_proceso} en proceso, ${foco.juicios.no_logrados} no logrados, ${foco.juicios.pendientes} sin valorar`"
							/>
							<div class="pointer-events-none absolute inset-x-0 top-[44%] -translate-y-1/2 text-center" aria-hidden="true">
								<p class="m-0 font-display text-3xl font-bold tabular-nums text-tinta">{{ criteriosValorados }}</p>
								<p class="m-0 text-xs text-tinta-tenue">criterios</p>
							</div>
						</div>
					</Panel>
				</div>

				<!-- Mapa de calor -->
				<Panel
					v-if="hayMapa"
					id="titulo-calor"
					class="mt-4"
					titulo="Programas × estándares"
					nota="el avance de cada estándar en cada programa · pulsa una celda para abrir la autoevaluación"
				>
					<template #accion>
						<div class="flex flex-wrap gap-3">
							<EstadoValoracion valoracion="Logrado" />
							<EstadoValoracion valoracion="En proceso" />
							<EstadoValoracion valoracion="No logrado" />
						</div>
					</template>
					<Grafico
						:opciones="opciones.calor"
						:alto="altoFilas(iniciadas.length)"
						descripcion="Mapa de calor del avance de cada estándar en cada programa"
						@clic="abrirCelda"
					/>
				</Panel>
			</template>

			<!-- Planificadas -->
			<section v-if="planificadas.length" class="mt-8" aria-labelledby="titulo-planificadas">
				<h2 id="titulo-planificadas" class="m-0 text-sm font-bold text-tinta">
					Planificadas <span class="font-normal text-tinta-tenue">({{ planificadas.length }})</span>
				</h2>
				<p class="mt-1 text-xs text-tinta-tenue">Aún sin empezar: entran en los gráficos cuando se inician.</p>
				<ul class="mt-3 grid list-none gap-x-6 p-0 sm:grid-cols-2 lg:grid-cols-3">
					<li v-for="p in planificadas" :key="p.autoevaluacion" class="flex justify-between gap-3 border-b border-borde py-2 text-sm">
						<span class="truncate text-tinta-suave">{{ p.programa }}</span>
						<span class="shrink-0 text-xs text-tinta-tenue">{{ p.sede_nombre }}</span>
					</li>
				</ul>
			</section>
		</template>
	</section>
</template>

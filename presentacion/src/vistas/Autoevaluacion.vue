<script setup lang="ts">
import { ArrowLeft, Danger, Export, Refresh } from "reicon-vue"
import { computed, onMounted, ref, shallowRef, watch } from "vue"
import { api, type Detalle, enDesk, ErrorApi } from "../api"
import BarraAvance from "../componentes/BarraAvance.vue"
import EstadoValoracion from "../componentes/EstadoValoracion.vue"
import Panel from "../componentes/Panel.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import * as g from "../graficos/opciones"

const props = defineProps<{ autoevaluacion: string }>()
const datos = ref<Detalle | null>(null)
const cargando = ref(true)
const error = ref<string | null>(null)

async function cargar() {
	cargando.value = true
	error.value = null
	try {
		datos.value = await api.detalle(props.autoevaluacion)
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la autoevaluación."
	} finally {
		cargando.value = false
	}
}

const colores = shallowRef<Colores | null>(null)
onMounted(() => {
	colores.value = leerColores()
	cargar()
})
watch(() => props.autoevaluacion, cargar)

const faltan = computed(() => (datos.value ? Math.max(0, datos.value.umbral - datos.value.avance) : 0))
const opciones = computed(() => {
	const d = datos.value
	const c = colores.value
	if (!d || !c) return null
	return {
		velocimetro: g.velocimetro(d.avance, d.valoracion, d.umbrales, c),
		estandares: g.barrasPorEstandar(d.estandares, d.umbral, c),
		criterios: g.criteriosPorEstandar(d.estandares, c),
	}
})
</script>

<template>
	<section aria-labelledby="titulo-autoevaluacion">
		<UButton :to="{ name: 'acreditacion' }" color="neutral" variant="ghost" label="Todas las autoevaluaciones" class="-ml-3">
			<template #leading><ArrowLeft :size="16" aria-hidden="true" /></template>
		</UButton>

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

		<div v-else-if="cargando && !datos" class="mt-6 grid gap-4" aria-busy="true">
			<USkeleton class="h-9 w-2/3" />
			<USkeleton class="h-4 w-1/3" />
			<USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
		</div>

		<template v-else-if="datos">
			<div class="mt-4 flex flex-wrap items-end justify-between gap-6">
				<div class="min-w-0">
					<p class="mb-2 text-xs font-bold uppercase tracking-widest text-tinta-tenue">Autoevaluación · {{ datos.estado }}</p>
					<h1 id="titulo-autoevaluacion" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta sm:text-3xl">
						{{ datos.titulo }}
					</h1>
					<p class="mt-2 mb-0 text-sm text-tinta-suave">
						<template v-if="datos.responsable_calidad">Responsable de calidad: <strong>{{ datos.responsable_calidad }}</strong></template>
						<span v-else class="text-tinta-tenue">Sin responsable de calidad asignado</span>
					</p>
				</div>
				<div class="flex flex-wrap gap-2">
					<UButton :to="enDesk.informePorEstandar(datos.autoevaluacion)" color="neutral" variant="outline" label="Informe en el Desk">
						<template #trailing><Export :size="16" aria-hidden="true" /></template>
					</UButton>
					<UButton :to="enDesk.autoevaluacion(datos.autoevaluacion)" label="Abrir para trabajar">
						<template #trailing><Export :size="16" aria-hidden="true" /></template>
					</UButton>
				</div>
			</div>

			<template v-if="opciones">
				<div class="mt-6 grid gap-4 lg:grid-cols-3">
					<Panel id="titulo-velocimetro" titulo="Avance de la autoevaluación" :nota="datos.estado">
						<Grafico :opciones="opciones.velocimetro" alto="14rem" :descripcion="`Avance ${datos.avance} %, ${datos.valoracion}`" />
						<p class="m-0 text-center text-sm text-tinta-suave">
							<template v-if="faltan > 0">
								Faltan <strong class="text-tinta">{{ cifra(faltan) }} puntos</strong> para la evaluación externa
							</template>
							<strong v-else class="text-exito">Alcanza la evaluación externa</strong>
						</p>
					</Panel>
					<Panel id="titulo-avance-estandar" class="lg:col-span-2" titulo="Avance por estándar" :nota="`la línea marca la evaluación externa (${datos.umbral} %)`">
						<Grafico :opciones="opciones.estandares" alto="17rem" descripcion="Avance de cada estándar con su estado" />
					</Panel>
				</div>
				<Panel id="titulo-criterios" class="mt-4" titulo="Criterios de cada estándar" nota="cuántos están logrados, en proceso, no logrados o sin valorar">
					<Grafico :opciones="opciones.criterios" alto="17rem" descripcion="Criterios de cada estándar según su valoración" />
				</Panel>
			</template>

			<section class="mt-8 rounded-panel border border-borde bg-superficie" aria-labelledby="titulo-estandares">
				<header class="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 border-b border-borde px-5 py-4">
					<h2 id="titulo-estandares" class="m-0 shrink-0 font-display text-lg font-bold tracking-tight text-tinta">Detalle por estándar</h2>
					<span class="text-xs text-tinta-tenue">La línea marca la evaluación externa ({{ datos.umbral }} %)</span>
				</header>
				<ul class="m-0 list-none p-0">
					<li
						v-for="e in datos.estandares"
						:key="e.estandar"
						class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-2 border-b border-borde px-5 py-4 last:border-b-0 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)_10rem]"
					>
						<span class="grid min-w-0">
							<strong class="text-sm text-tinta"><span class="tabular-nums text-tinta-tenue">{{ e.codigo }}</span> {{ e.denominacion }}</strong>
							<span class="text-xs text-tinta-tenue">
								{{ e.logrados }} logrados · {{ e.en_proceso }} en proceso · {{ e.no_logrados }} no logrados · {{ e.pendientes }} pendientes
							</span>
						</span>
						<span class="col-span-2 flex items-center gap-3 md:col-span-1">
							<BarraAvance :avance="e.avance" :valoracion="e.valoracion" :umbral="datos.umbral" :etiqueta="`Avance del estándar ${e.codigo}`" />
							<span class="w-14 shrink-0 text-right text-sm font-bold tabular-nums text-tinta">{{ pct(e.avance) }}</span>
						</span>
						<span class="grid text-xs">
							<EstadoValoracion :valoracion="e.valoracion" />
							<span v-if="e.nivel || e.nivel_propuesto" class="mt-1 text-tinta-tenue">
								Nivel: <strong class="text-tinta-suave">{{ e.nivel ?? `${e.nivel_propuesto} (propuesto)` }}</strong>
							</span>
						</span>
					</li>
				</ul>
			</section>
		</template>
	</section>
</template>

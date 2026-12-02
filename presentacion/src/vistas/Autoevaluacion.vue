<script setup lang="ts">
import { ArrowLeft, Danger, Export, Refresh } from "reicon-vue"
import { onMounted, ref, watch } from "vue"
import { api, type Detalle, enDesk, ErrorApi } from "../api"
import BarraAvance from "../componentes/BarraAvance.vue"
import EstadoValoracion from "../componentes/EstadoValoracion.vue"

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

onMounted(cargar)
watch(() => props.autoevaluacion, cargar)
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

			<div class="mt-8 grid gap-2 border-y border-borde py-5">
				<div class="flex items-baseline justify-between gap-4">
					<span class="text-xs font-semibold text-tinta-suave">Avance de la autoevaluación</span>
					<span class="flex items-baseline gap-3">
						<EstadoValoracion :valoracion="datos.valoracion" />
						<strong class="font-display text-2xl tabular-nums text-tinta">{{ datos.avance }} %</strong>
					</span>
				</div>
				<BarraAvance :avance="datos.avance" :valoracion="datos.valoracion" :umbral="datos.umbral" etiqueta="Avance de la autoevaluación" />
			</div>

			<section class="mt-8 rounded-panel border border-borde bg-superficie" aria-labelledby="titulo-estandares">
				<header class="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 border-b border-borde px-5 py-4">
					<h2 id="titulo-estandares" class="m-0 shrink-0 font-display text-lg font-bold tracking-tight text-tinta">Por estándar</h2>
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
							<span class="w-14 shrink-0 text-right text-sm font-bold tabular-nums text-tinta">{{ e.avance }} %</span>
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

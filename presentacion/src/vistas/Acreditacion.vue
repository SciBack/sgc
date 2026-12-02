<script setup lang="ts">
import { ArrowDown2, ArrowRight2, Danger, Refresh } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { api, ErrorApi, type Tablero } from "../api"
import BarraAvance from "../componentes/BarraAvance.vue"
import EstadoValoracion from "../componentes/EstadoValoracion.vue"

const datos = ref<Tablero | null>(null)
const cargando = ref(true)
const error = ref<string | null>(null)
const sede = ref<string | undefined>()
const estandar = ref<string | undefined>()
let pedido = 0

async function cargar() {
	const este = ++pedido
	cargando.value = true
	error.value = null
	try {
		const r = await api.tablero({ sede: sede.value, estandar: estandar.value })
		if (este === pedido) datos.value = r
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el tablero."
	} finally {
		if (este === pedido) cargando.value = false
	}
}

onMounted(cargar)
watch([sede, estandar], cargar)

const iniciadas = computed(() => datos.value?.programas.filter((p) => p.iniciada) ?? [])
const planificadas = computed(() => datos.value?.programas.filter((p) => !p.iniciada) ?? [])
const nombreEstandar = computed(
	() => datos.value?.filtros.estandares.find((e) => e.value === estandar.value)?.label,
)
const hayFiltros = computed(() => Boolean(sede.value || estandar.value))
function quitarFiltros() {
	sede.value = undefined
	estandar.value = undefined
}
</script>

<template>
	<section aria-labelledby="titulo-tablero">
		<p class="mb-2 text-xs font-bold uppercase tracking-widest text-tinta-tenue">Acreditación</p>
		<h1 id="titulo-tablero" class="m-0 font-display text-3xl font-bold tracking-tight text-tinta sm:text-4xl">
			Avance de las autoevaluaciones
		</h1>
		<p class="mt-3 max-w-2xl text-sm text-tinta-suave">
			Cuánto lleva cada programa y qué estándar lo frena. Un programa se acredita solo si todos sus
			estándares están logrados, así que además del promedio importa el estándar más bajo.
		</p>

		<!-- Error -->
		<div
			v-if="error"
			role="alert"
			class="mt-8 flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5"
		>
			<Danger :size="22" class="text-peligro" aria-hidden="true" />
			<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
			<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<template v-else>
			<!-- Indicadores -->
			<dl class="mt-8 grid grid-cols-1 border-y border-borde sm:grid-cols-3">
				<div class="border-b border-borde px-1 py-5 sm:border-r sm:border-b-0 sm:px-6 sm:first:pl-0">
					<dt class="text-xs font-semibold text-tinta-suave">Autoevaluaciones iniciadas</dt>
					<dd class="m-0 mt-1 font-display text-3xl font-bold tabular-nums text-tinta">
						<USkeleton v-if="cargando && !datos" class="h-8 w-20" />
						<template v-else>{{ datos?.resumen.iniciadas }}<span class="text-lg text-tinta-tenue"> de {{ datos?.resumen.autoevaluaciones }}</span></template>
					</dd>
				</div>
				<div class="border-b border-borde px-1 py-5 sm:border-r sm:border-b-0 sm:px-6">
					<dt class="text-xs font-semibold text-tinta-suave">Avance promedio de las iniciadas</dt>
					<dd class="m-0 mt-1 font-display text-3xl font-bold tabular-nums text-tinta">
						<USkeleton v-if="cargando && !datos" class="h-8 w-24" />
						<template v-else>{{ datos?.resumen.promedio }} %</template>
					</dd>
				</div>
				<div class="px-1 py-5 sm:px-6">
					<dt class="text-xs font-semibold text-tinta-suave">Listas para la evaluación externa</dt>
					<dd class="m-0 mt-1 font-display text-3xl font-bold tabular-nums text-tinta">
						<USkeleton v-if="cargando && !datos" class="h-8 w-12" />
						<template v-else>{{ datos?.resumen.listas }}<span class="text-sm font-normal text-tinta-tenue"> con el promedio ≥ {{ datos?.umbral }} %</span></template>
					</dd>
				</div>
			</dl>

			<!-- Filtros -->
			<div class="mt-6 flex flex-wrap items-end gap-3" role="search" aria-label="Filtrar el tablero">
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Sede
					<USelect
						v-model="sede"
						:items="datos?.filtros.sedes ?? []"
						placeholder="Todas las sedes"
						class="w-56"
						:disabled="!datos"
					>
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Estándar
					<USelect
						v-model="estandar"
						:items="datos?.filtros.estandares ?? []"
						placeholder="Todos los estándares"
						class="w-80 max-w-full"
						:disabled="!datos"
					>
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<UButton v-if="hayFiltros" color="neutral" variant="ghost" label="Quitar filtros" @click="quitarFiltros" />
			</div>
			<p v-if="nombreEstandar" class="mt-3 text-sm text-tinta-suave" aria-live="polite">
				Avance y criterios solo del estándar <strong class="text-tinta">{{ nombreEstandar }}</strong>.
			</p>

			<!-- En curso -->
			<section class="mt-6 rounded-panel border border-borde bg-superficie" aria-labelledby="titulo-en-curso">
				<header class="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 border-b border-borde px-5 py-4">
					<h2 id="titulo-en-curso" class="m-0 shrink-0 font-display text-lg font-bold tracking-tight text-tinta">En curso</h2>
					<span class="text-xs text-tinta-tenue">La línea marca la evaluación externa ({{ datos?.umbral ?? 75 }} %)</span>
				</header>

				<ul v-if="cargando && !datos" class="m-0 list-none p-0" aria-busy="true">
					<li v-for="n in 3" :key="n" class="grid gap-3 border-b border-borde px-5 py-4 last:border-b-0">
						<USkeleton class="h-4 w-1/3" />
						<USkeleton class="h-2.5 w-full" />
					</li>
				</ul>

				<p v-else-if="!iniciadas.length" class="m-0 px-5 py-10 text-center text-sm text-tinta-suave">
					{{ hayFiltros ? "Ninguna autoevaluación en curso con estos filtros." : "Todavía no hay autoevaluaciones en curso." }}
				</p>

				<ul v-else class="m-0 list-none p-0" :aria-busy="cargando">
					<li v-for="p in iniciadas" :key="p.autoevaluacion" class="border-b border-borde last:border-b-0">
						<RouterLink
							:to="{ name: 'autoevaluacion', params: { autoevaluacion: p.autoevaluacion } }"
							class="fila grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-3 px-5 py-4 text-tinta no-underline md:grid-cols-[minmax(0,16rem)_minmax(0,1fr)_9rem_auto]"
						>
							<span class="grid min-w-0">
								<strong class="truncate text-sm">{{ p.programa }}</strong>
								<span class="text-xs text-tinta-tenue">{{ p.sede_nombre }} · {{ p.estado }}</span>
							</span>
							<span class="col-span-2 flex items-center gap-3 md:col-span-1">
								<BarraAvance
									:avance="p.avance"
									:valoracion="p.valoracion"
									:umbral="datos!.umbral"
									:etiqueta="`Avance de ${p.programa}, ${p.sede_nombre}`"
								/>
								<span class="w-14 shrink-0 text-right text-sm font-bold tabular-nums">{{ p.avance }} %</span>
							</span>
							<span class="grid text-xs">
								<EstadoValoracion :valoracion="p.valoracion" />
								<span v-if="p.mas_bajo" class="mt-1 text-tinta-tenue">
									Más bajo: <strong class="text-tinta-suave">{{ p.mas_bajo.codigo }} · {{ p.mas_bajo.avance }} %</strong>
								</span>
							</span>
							<ArrowRight2 :size="18" class="hidden text-tinta-tenue md:block" aria-hidden="true" />
						</RouterLink>
					</li>
				</ul>
			</section>

			<!-- Planificadas -->
			<section v-if="planificadas.length" class="mt-8" aria-labelledby="titulo-planificadas">
				<h2 id="titulo-planificadas" class="m-0 text-sm font-bold text-tinta">
					Planificadas <span class="font-normal text-tinta-tenue">({{ planificadas.length }})</span>
				</h2>
				<p class="mt-1 text-xs text-tinta-tenue">Aún sin empezar: entran en el tablero cuando se inician.</p>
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

<style scoped>
.fila {
	transition: background-color var(--duration-fast) var(--ease-out);
}
.fila:hover {
	background: var(--color-superficie-2);
}
</style>

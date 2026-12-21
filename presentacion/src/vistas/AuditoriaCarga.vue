<script setup lang="ts">
// Carga de los auditores (1.23.0), como la pantalla de la DPGC en su sistema de auditoría: cuántas auditorías tiene
// cada auditor en el periodo, por estado, con las vencidas destacadas y una barra para comparar a simple vista. La
// DPGC ve también a los auditores sin auditorías en el periodo, para repartir la carga.
import { ArrowDown2, ArrowLeft, Danger, Refresh } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, type Carga, ErrorApi } from "../api"
import { usarAltoEnPortada } from "../auditoria/comun"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const periodo = ref<string | undefined>()
const datos = ref<Carga | null>(null)
const error = ref<string | null>(null)

async function cargar() {
	error.value = null
	try {
		datos.value = await api.carga(periodo.value)
		periodo.value = datos.value.periodo ?? undefined
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la carga de los auditores."
	}
}
onMounted(cargar)
watch(periodo, (nuevo, antes) => {
	if (antes !== undefined && nuevo !== antes) cargar()
})

const periodos = computed(() => (datos.value?.periodos ?? []).map((p) => ({ label: p, value: p })))
const maximo = computed(() => Math.max(1, ...(datos.value?.auditores ?? []).map((a) => a.total)))
const totales = computed(() => {
	const a = datos.value?.auditores ?? []
	return { auditores: a.filter((x) => x.total).length, sin: a.filter((x) => !x.total).length, vencidas: a.reduce((s, x) => s + x.vencidas, 0) }
})
function volver() {
	router.push({ name: incrustado ? "auditoria-resumen" : "auditoria-inicio" })
}
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-carga" class="grid gap-4" :class="incrustado ? 'bg-fondo p-1' : ''">
		<div>
			<UButton color="neutral" variant="ghost" size="sm" label="Inicio de auditoría" class="-ml-2" @click="volver">
				<template #leading><ArrowLeft :size="16" aria-hidden="true" /></template>
			</UButton>
			<h1 id="titulo-carga" class="m-0 text-2xl font-bold text-tinta">Carga de los auditores</h1>
			<p class="m-0 text-sm text-tinta-suave">Distribución de las auditorías por auditor en el periodo, con las vencidas destacadas.</p>
		</div>

		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
		<div v-else-if="!datos" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-12 w-64" />
			<USkeleton class="h-64 w-full" />
		</div>

		<template v-else>
			<div class="flex flex-wrap items-end gap-4">
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Periodo
					<USelect v-model="periodo" :items="periodos" placeholder="Sin periodos" class="w-44" :disabled="!periodos.length">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<p class="m-0 text-sm text-tinta-suave">
					{{ totales.auditores }} auditor(es) con auditorías<template v-if="datos.dpgc && totales.sin"> · {{ totales.sin }} sin ninguna</template>
					<template v-if="totales.vencidas"> · <span class="font-semibold text-peligro">{{ totales.vencidas }} vencida(s)</span></template>
				</p>
			</div>

			<p v-if="!datos.auditores.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
				No hay auditores con auditorías en este periodo.
			</p>
			<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
				<table class="w-full min-w-[760px] border-collapse text-sm">
					<thead>
						<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
							<th class="px-4 py-2 font-semibold">Auditor</th>
							<th class="px-4 py-2 text-right font-semibold">Total</th>
							<th class="px-4 py-2 text-right font-semibold">Pendientes</th>
							<th class="px-4 py-2 text-right font-semibold">En curso</th>
							<th class="px-4 py-2 text-right font-semibold">Finalizadas</th>
							<th class="px-4 py-2 text-right font-semibold">Vencidas</th>
							<th class="w-52 px-4 py-2"><span class="sr-only">Carga relativa</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="a in datos.auditores" :key="a.usuario" class="border-b border-borde/60 last:border-0">
							<td class="px-4 py-3">
								<span class="block font-medium text-tinta">{{ a.nombre }}</span>
								<span class="text-xs text-tinta-tenue">{{ a.unidad ?? a.usuario }}</span>
							</td>
							<td class="px-4 py-3 text-right font-bold tabular-nums text-tinta">{{ a.total }}</td>
							<td class="px-4 py-3 text-right tabular-nums text-tinta-suave">{{ a.pendientes }}</td>
							<td class="px-4 py-3 text-right tabular-nums text-tinta-suave">
								{{ a.en_curso }}<span v-if="a.devueltas" class="block text-xs text-aviso">{{ a.devueltas }} devuelta(s)</span>
							</td>
							<td class="px-4 py-3 text-right tabular-nums text-tinta-suave">{{ a.finalizadas }}</td>
							<td class="px-4 py-3 text-right tabular-nums">
								<span v-if="a.vencidas" class="rounded-full bg-relleno-peligro/15 px-2 py-0.5 text-xs font-semibold text-peligro">{{ a.vencidas }} vencida(s)</span>
								<span v-else class="text-tinta-tenue">0</span>
							</td>
							<td class="px-4 py-3">
								<div
									class="h-2 overflow-hidden rounded-full bg-superficie-3"
									role="img"
									:aria-label="`${a.nombre}: ${a.total} auditoría(s)`"
								>
									<div class="h-full rounded-full bg-accion" :style="{ width: `${(a.total / maximo) * 100}%` }" />
								</div>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</template>
	</section>
</template>

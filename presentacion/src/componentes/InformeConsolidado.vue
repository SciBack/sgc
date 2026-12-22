<script setup lang="ts">
// El informe consolidado (1.25.0), como el de la DPGC: cobertura, resultado global, resultados por grupo, indicadores e
// incumplimientos de las auditorías terminadas de un periodo. Dice siempre cuánto de lo que cuenta es oficial.
import { ArrowDown2, Danger, Download, Refresh } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { api, type Consolidado, ErrorApi, type GrupoConsolidado, rutaPdf } from "../api"
import { pct } from "../graficos/formato"
import { nivelDe } from "../graficos/opciones-auditoria"
import Panel from "./Panel.vue"

const periodo = ref<string | undefined>()
const proceso = ref<string | undefined>()
const soloOficiales = ref(false)
const datos = ref<Consolidado | null>(null)
const error = ref<string | null>(null)
const cargando = ref(false)
let pedido = 0
async function cargar() {
	const este = ++pedido
	error.value = null
	cargando.value = true
	try {
		const r = await api.consolidado(periodo.value, proceso.value, soloOficiales.value)
		if (este === pedido) datos.value = r
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo preparar el consolidado."
	} finally {
		if (este === pedido) cargando.value = false
	}
}
onMounted(cargar)
watch([periodo, proceso, soloOficiales], cargar)

const GRUPOS = [
	{ clave: "por_proceso", nombre: "Proceso" },
	{ clave: "por_tipo", nombre: "Tipo de proceso" },
	{ clave: "por_facultad", nombre: "Facultad" },
	{ clave: "por_sede", nombre: "Campus" },
	{ clave: "por_modalidad", nombre: "Modalidad" },
	{ clave: "por_programa", nombre: "Programa" },
] as const
const grupo = ref<(typeof GRUPOS)[number]["clave"]>("por_facultad")
const filas = computed<GrupoConsolidado[]>(() => datos.value?.[grupo.value] ?? [])
const RELLENO = { Alto: "bg-relleno-exito", Medio: "bg-relleno-aviso", Bajo: "bg-relleno-peligro" } as const
const tono = (v: number | null) => {
	const n = datos.value ? nivelDe(v, datos.value.umbrales) : null
	return n ? RELLENO[n] : "bg-tinta-tenue"
}

const COBERTURA = [
	{ clave: "programadas", nombre: "Programadas" },
	{ clave: "terminadas", nombre: "Terminadas" },
	{ clave: "oficiales", nombre: "Con resultado oficial" },
	{ clave: "sin_terminar", nombre: "Sin terminar" },
	{ clave: "vencidas", nombre: "Vencidas" },
] as const
const PARTES = [
	{ clave: "conformes", nombre: "Cumple", clase: "bg-relleno-exito" },
	{ clave: "observaciones", nombre: "Con observación", clase: "bg-info" },
	{ clave: "parciales", nombre: "Cumple parcialmente", clase: "bg-relleno-aviso" },
	{ clave: "no_conformes", nombre: "No cumple", clase: "bg-relleno-peligro" },
] as const
const evaluados = computed(() => PARTES.reduce((s, p) => s + (datos.value?.total[p.clave] ?? 0), 0))

const TOPE = 10
const todos = ref(false)
const incumplimientos = computed(() => (todos.value ? datos.value?.incumplimientos : datos.value?.incumplimientos.slice(0, TOPE)) ?? [])
const pdf = computed(() =>
	rutaPdf("consolidado_pdf", { periodo: periodo.value, proceso: proceso.value, solo_oficiales: soloOficiales.value ? "1" : undefined }),
)
const sello = computed(() => {
	const d = datos.value
	if (!d) return ""
	if (d.oficial) return "Oficial"
	return d.solo_oficiales ? "Preliminar · cobertura parcial" : "Preliminar · no oficial"
})
</script>

<template>
	<div class="grid gap-4">
		<div class="flex flex-wrap items-end gap-3 rounded-panel border border-borde bg-superficie p-4">
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Periodo
				<USelect v-model="periodo" :items="(datos?.periodos ?? []).map((p) => ({ label: p, value: p }))" placeholder="Todos" class="w-36">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid min-w-0 gap-1 text-xs font-semibold text-tinta-suave">
				Proceso
				<USelect v-model="proceso" :items="datos?.procesos ?? []" placeholder="Todos" class="w-80 max-w-full">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="flex min-h-9 items-center gap-2 text-sm text-tinta">
				<input v-model="soloOficiales" type="checkbox" /> Solo resultados oficiales
			</label>
			<UButton v-if="periodo || proceso" color="neutral" variant="ghost" label="Quitar filtros" @click="periodo = proceso = undefined" />
			<UButton v-if="datos?.cobertura.incluidas" class="ml-auto" :to="pdf" target="_blank" external label="Descargar PDF">
				<template #leading><Download :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
		<div v-else-if="!datos" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
			<USkeleton class="h-48 w-full" />
		</div>

		<div v-else class="grid gap-4" :class="cargando ? 'opacity-60' : ''" :aria-busy="cargando">
			<Panel id="consolidado-cobertura" titulo="Cobertura" :nota="`El informe reúne ${datos.cobertura.incluidas} de ${datos.cobertura.programadas} auditorías programadas.`">
				<template #accion>
					<span class="rounded-full px-2 py-0.5 text-xs font-semibold" :class="datos.oficial ? 'bg-relleno-exito/15 text-exito' : 'bg-relleno-aviso/20 text-aviso'">{{ sello }}</span>
				</template>
				<dl class="m-0 grid grid-cols-2 gap-3 sm:grid-cols-5">
					<div v-for="c in COBERTURA" :key="c.clave">
						<dt class="text-xs text-tinta-suave">{{ c.nombre }}</dt>
						<dd class="m-0 font-display text-2xl font-bold tabular-nums text-tinta">{{ datos.cobertura[c.clave] }}</dd>
					</div>
				</dl>
			</Panel>

			<p v-if="!datos.cobertura.incluidas" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
				{{ soloOficiales ? "Todavía no hay resultados oficiales: una auditoría es oficial cuando su informe está aprobado." : "No hay auditorías terminadas para lo elegido." }}
			</p>
			<template v-else>
				<div class="grid gap-4 lg:grid-cols-3">
					<Panel id="consolidado-global" titulo="Resultado global" class="lg:col-span-2" :nota="`${datos.total.puntos} de ${datos.total.posibles} puntos. Lo que no aplica (${datos.total.no_aplica}) no cuenta.`">
						<p class="m-0 font-display text-4xl font-bold tabular-nums text-tinta">
							{{ datos.total.cumplimiento === null ? "—" : pct(datos.total.cumplimiento) }}
							<span v-if="datos.total.nivel" class="align-middle text-sm font-semibold text-tinta-suave">Nivel {{ datos.total.nivel.toLowerCase() }}</span>
						</p>
						<div class="mt-3 flex h-3 gap-0.5 overflow-hidden rounded-full" aria-hidden="true">
							<span v-for="p in PARTES.filter((x) => datos!.total[x.clave])" :key="p.clave" :class="p.clase" :style="{ flex: datos.total[p.clave] }" />
						</div>
						<ul class="m-0 mt-2 flex list-none flex-wrap gap-x-4 gap-y-1 p-0 text-sm text-tinta-suave">
							<li v-for="p in PARTES" :key="p.clave" class="flex items-center gap-1.5">
								<span class="size-2.5 rounded-full" :class="p.clase" aria-hidden="true" />
								{{ p.nombre }} <b class="tabular-nums text-tinta">{{ datos.total[p.clave] }}</b>
							</li>
						</ul>
						<p class="m-0 mt-1 text-xs text-tinta-tenue">{{ evaluados }} registros evaluados</p>
					</Panel>
					<Panel id="consolidado-seguimiento" titulo="Seguimiento">
						<p class="m-0 text-sm text-tinta-suave">
							<template v-if="datos.seguimiento.total">
								{{ datos.seguimiento.total }} hallazgos registrados; {{ datos.seguimiento.nc_abiertas }} no conformidades sin cerrar.
							</template>
							<template v-else>No hay hallazgos registrados en estas auditorías.</template>
						</p>
					</Panel>
				</div>

				<Panel id="consolidado-grupos" titulo="Resultados por grupo" nota="El cumplimiento suma puntos: no promedia porcentajes.">
					<template #accion>
						<div class="flex flex-wrap gap-1" role="group" aria-label="Agrupar por">
							<button
								v-for="g in GRUPOS"
								:key="g.clave"
								type="button"
								class="min-h-8 rounded-control px-2.5 text-xs font-semibold"
								:class="grupo === g.clave ? 'bg-tinta text-superficie' : 'text-tinta-suave hover:bg-superficie-3'"
								:aria-pressed="grupo === g.clave"
								@click="grupo = g.clave"
							>{{ g.nombre }}</button>
						</div>
					</template>
					<div class="overflow-x-auto">
						<table class="w-full min-w-[620px] border-collapse text-sm">
							<thead>
								<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
									<th class="px-2 py-2 font-semibold">{{ GRUPOS.find((g) => g.clave === grupo)?.nombre }}</th>
									<th class="px-2 py-2 text-right font-semibold">Auditorías</th>
									<th class="w-1/3 px-2 py-2 font-semibold">Cumplimiento</th>
									<th class="px-2 py-2 text-right font-semibold">Indicadores en meta</th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="g in filas" :key="g.nombre" class="border-b border-borde/60 last:border-0">
									<td class="px-2 py-2 text-tinta">{{ g.nombre }}</td>
									<td class="px-2 py-2 text-right tabular-nums text-tinta-suave">{{ g.auditorias }}</td>
									<td class="px-2 py-2">
										<div v-if="g.cumplimiento !== null" class="flex items-center gap-3">
											<span class="h-2.5 flex-1 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
												<span class="block h-full rounded-full" :class="tono(g.cumplimiento)" :style="{ width: `${g.cumplimiento}%` }" />
											</span>
											<span class="w-16 text-right font-semibold tabular-nums text-tinta">{{ pct(g.cumplimiento) }}</span>
										</div>
										<span v-else class="text-tinta-tenue">Sin puntos</span>
									</td>
									<td class="px-2 py-2 text-right tabular-nums text-tinta-suave">{{ g.indicadores_en_meta }} de {{ g.indicadores_con_dato }}</td>
								</tr>
							</tbody>
						</table>
					</div>
				</Panel>

				<Panel v-if="datos.indicadores.length" id="consolidado-indicadores" titulo="Indicadores" nota="En cuántas auditorías con dato alcanza su meta cada indicador.">
					<ul class="m-0 grid list-none gap-3 p-0 md:grid-cols-2 md:gap-x-8">
						<li v-for="i in datos.indicadores" :key="i.codigo" class="grid gap-1 text-sm">
							<span class="flex justify-between gap-3"><span class="text-tinta">{{ i.nombre }}</span><b class="whitespace-nowrap tabular-nums text-tinta">{{ i.en_meta }} de {{ i.con_dato }}</b></span>
							<span class="h-2 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true"><span class="block h-full rounded-full bg-info" :style="{ width: `${(100 * i.en_meta) / i.con_dato}%` }" /></span>
						</li>
					</ul>
				</Panel>

				<Panel id="consolidado-incumplimientos" :titulo="`Incumplimientos (${datos.incumplimientos.length})`" nota="Registros que no cumplen o cumplen en parte.">
					<p v-if="!datos.incumplimientos.length" class="m-0 text-sm text-tinta-suave">Ninguno.</p>
					<div v-else class="overflow-x-auto">
						<table class="w-full min-w-[620px] border-collapse text-sm">
							<tbody>
								<tr v-for="i in incumplimientos" :key="i.auditoria + i.codigo" class="border-b border-borde/60 align-top last:border-0">
									<td class="w-1/4 px-2 py-2"><span class="block font-medium text-tinta">{{ i.programa }}</span><span class="text-xs text-tinta-tenue">{{ [i.sede, i.auditoria].filter(Boolean).join(" · ") }}</span></td>
									<td class="px-2 py-2"><span class="block text-tinta">{{ i.nombre }}</span><span v-if="i.nota" class="whitespace-pre-line text-tinta-suave">{{ i.nota }}</span></td>
									<td class="whitespace-nowrap px-2 py-2 font-semibold" :class="i.resultado === 'No conforme' ? 'text-peligro' : 'text-aviso'">{{ i.resultado === "No conforme" ? "No cumple" : "Cumple parcialmente" }}</td>
								</tr>
							</tbody>
						</table>
					</div>
					<UButton v-if="datos.incumplimientos.length > TOPE" class="mt-2" color="neutral" variant="ghost" :label="todos ? 'Ver menos' : `Ver los ${datos.incumplimientos.length}`" @click="todos = !todos" />
				</Panel>
			</template>
		</div>
	</div>
</template>

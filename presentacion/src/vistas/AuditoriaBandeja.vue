<script setup lang="ts">
// Bandeja de auditorías (1.20.0), como la del sistema de la DPGC: grupos Por atender / En verificación / Cerradas /
// Todas, búsqueda, periodo y auditor, y un botón por fila con el siguiente paso. El servidor decide qué filas ve
// cada uno; la DPGC ve todas y el auditor las suyas.
import { ArrowDown2, ArrowLeft, Danger, Refresh, SearchNormal } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, type Bandeja, ErrorApi, type FilaBandeja, type Grupo } from "../api"
import { abrirAuditoria, fechaCorta, GRUPOS, plazoCorto, tonoPlazo, usarAltoEnPortada } from "../auditoria/comun"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const POR_PAGINA = 20
const valido = (g: unknown): g is Grupo | "todas" => GRUPOS.some((x) => x.valor === g)
const grupo = ref<Grupo | "todas">(valido(ruta.query.grupo) ? ruta.query.grupo : "atender")
const pideMias = ruta.query.mias === "1"
const busqueda = ref("")
const periodo = ref<string | undefined>(typeof ruta.query.periodo === "string" ? ruta.query.periodo : undefined)
const auditor = ref<string | undefined>()
const pagina = ref(1)

const datos = ref<Bandeja | null>(null)
const error = ref<string | null>(null)
async function cargar() {
	error.value = null
	try {
		datos.value = await api.bandeja(pideMias)
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la bandeja."
	}
}
onMounted(cargar)
watch([grupo, busqueda, periodo, auditor], () => (pagina.value = 1))

const todas = computed(() => datos.value?.auditorias ?? [])
const periodos = computed(() => [...new Set(todas.value.map((f) => f.periodo).filter(Boolean))].sort().reverse())
const auditores = computed(() => {
	const m = new Map<string, string>()
	for (const f of todas.value) if (f.lider_usuario) m.set(f.lider_usuario, f.lider ?? f.lider_usuario)
	return [...m].map(([value, label]) => ({ value, label })).sort((a, b) => a.label.localeCompare(b.label))
})
const normal = (t: string) => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase()
const filtradas = computed(() => {
	const q = normal(busqueda.value.trim())
	return todas.value.filter(
		(f) =>
			(!periodo.value || f.periodo === periodo.value) &&
			(!auditor.value || f.lider_usuario === auditor.value) &&
			(!q ||
				[f.auditoria, f.programa, f.modalidad ?? "", f.sede_nombre ?? "", f.lider ?? "", ...f.procedimientos].some((t) =>
					normal(t).includes(q),
				)),
	)
})
const enGrupo = (g: Grupo | "todas", f: FilaBandeja) => g === "todas" || f.grupo === g
const cuenta = (g: Grupo | "todas") => filtradas.value.filter((f) => enGrupo(g, f)).length
const filas = computed(() =>
	filtradas.value
		.filter((f) => enGrupo(grupo.value, f))
		.sort((a, b) => (a.dias ?? 9999) - (b.dias ?? 9999) || a.auditoria.localeCompare(b.auditoria)),
)
const paginas = computed(() => Math.max(1, Math.ceil(filas.value.length / POR_PAGINA)))
const visibles = computed(() => filas.value.slice((pagina.value - 1) * POR_PAGINA, pagina.value * POR_PAGINA))
const soloMias = computed(() => datos.value?.solo_mias ?? pideMias)
const abiertas = new Set(["Planificada", "En ejecucion"])

function volver() {
	router.push({ name: incrustado ? "auditoria-resumen" : "auditoria-inicio" })
}
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-bandeja" class="grid gap-4" :class="incrustado ? 'bg-fondo p-1' : ''">
		<div>
			<UButton color="neutral" variant="ghost" size="sm" label="Inicio de auditoría" class="-ml-2" @click="volver">
				<template #leading><ArrowLeft :size="16" aria-hidden="true" /></template>
			</UButton>
			<h1 id="titulo-bandeja" class="m-0 mt-1 font-display text-2xl font-bold tracking-tight text-tinta">
				{{ soloMias || !datos?.dpgc ? "Mis auditorías" : "Todas las auditorías" }}
			</h1>
			<p class="m-0 mt-1 text-sm text-tinta-suave">
				{{
					soloMias || !datos?.dpgc
						? "Sus auditorías asignadas, ordenadas por plazo. Inicie o continúe desde la columna de acción."
						: "Todas las auditorías. Use los grupos y filtros para centrarse en lo que requiere atención."
				}}
			</p>
		</div>

		<div class="flex flex-wrap items-end justify-between gap-3 rounded-panel border border-borde bg-superficie p-4">
			<div class="flex flex-wrap gap-2" role="group" aria-label="Grupos de auditorías">
				<button
					v-for="g in GRUPOS"
					:key="g.valor"
					type="button"
					class="grupo inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm font-semibold"
					:class="grupo === g.valor ? 'border-accion bg-accion text-accion-texto' : 'border-borde bg-superficie text-tinta-suave'"
					:aria-pressed="grupo === g.valor"
					@click="grupo = g.valor"
				>
					{{ g.nombre }}
					<span
						class="rounded-full px-1.5 text-xs tabular-nums"
						:class="grupo === g.valor ? 'bg-superficie text-tinta' : 'bg-superficie-3 text-tinta-suave'"
					>
						{{ cuenta(g.valor) }}
					</span>
				</button>
			</div>
			<div class="flex flex-wrap items-end gap-2">
				<UInput v-model="busqueda" placeholder="Buscar por procedimiento, programa…" aria-label="Buscar auditorías" class="w-64">
					<template #leading><SearchNormal :size="16" aria-hidden="true" /></template>
				</UInput>
				<USelect
					v-model="periodo"
					:items="periodos.map((p) => ({ value: p as string, label: p as string }))"
					placeholder="Todos los periodos"
					aria-label="Periodo"
					class="w-44"
				>
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
				<USelect v-if="datos?.dpgc && !soloMias" v-model="auditor" :items="auditores" placeholder="Todos los auditores" aria-label="Auditor" class="w-56">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
				<UButton v-if="periodo || auditor || busqueda" color="neutral" variant="ghost" label="Limpiar" @click="periodo = auditor = undefined; busqueda = ''" />
			</div>
		</div>

		<div
			v-if="error"
			role="alert"
			class="flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5"
		>
			<Danger :size="22" class="text-peligro" aria-hidden="true" />
			<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
			<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
		<USkeleton v-else-if="!datos" class="h-80 rounded-panel" />
		<div v-else-if="!filas.length" class="rounded-panel border border-dashed border-borde-fuerte bg-superficie p-8 text-center">
			<p class="m-0 font-semibold text-tinta">No hay auditorías en este grupo</p>
			<p class="m-0 mt-1 text-sm text-tinta-suave">
				{{ todas.length ? "Pruebe con otro grupo o limpie la búsqueda y los filtros." : "Aún no tiene auditorías asignadas." }}
			</p>
		</div>
		<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
			<table class="w-full min-w-[56rem] border-collapse text-sm">
				<thead class="bg-superficie-2 text-xs text-tinta-suave">
					<tr>
						<th scope="col" class="px-4 py-2.5 text-left font-semibold">Procedimiento</th>
						<th scope="col" class="px-4 py-2.5 text-left font-semibold">Ámbito</th>
						<th v-if="datos.dpgc && !soloMias" scope="col" class="px-4 py-2.5 text-left font-semibold">Auditor</th>
						<th scope="col" class="px-4 py-2.5 text-left font-semibold">Plazo</th>
						<th scope="col" class="px-4 py-2.5 text-left font-semibold">Estado</th>
						<th scope="col" class="px-4 py-2.5"><span class="sr-only">Acción</span></th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="f in visibles" :key="f.auditoria" class="border-t border-borde align-top">
						<td class="max-w-80 px-4 py-3">
							<p class="m-0 text-xs text-tinta-tenue">{{ f.auditoria }}<template v-if="f.proceso"> · {{ f.proceso }}</template></p>
							<p class="m-0 font-semibold text-tinta">{{ f.procedimientos.join(", ") || "—" }}</p>
						</td>
						<td class="px-4 py-3">
							<p class="m-0 font-medium text-tinta">{{ f.programa }}</p>
							<p class="m-0 text-xs text-tinta-tenue">
								{{ [f.modalidad, f.sede_nombre, f.periodo].filter(Boolean).join(" · ") }}
							</p>
						</td>
						<td v-if="datos.dpgc && !soloMias" class="px-4 py-3 text-tinta">{{ f.lider ?? "—" }}</td>
						<td class="whitespace-nowrap px-4 py-3">
							<p class="m-0 text-tinta">{{ fechaCorta(f.fecha_limite) }}</p>
							<span
								v-if="abiertas.has(f.estado)"
								class="mt-1 inline-flex rounded-full px-2 py-0.5 text-xs font-semibold"
								:class="tonoPlazo(f.dias, datos.dias_aviso)"
							>
								{{ plazoCorto(f.dias) }}
							</span>
						</td>
						<td class="px-4 py-3"><EstadoAuditoria :estado="f.estado" :devuelta="f.devuelta" /></td>
						<td class="px-4 py-3 text-right">
							<UButton
								size="sm"
								:variant="f.accion === 'Ver' ? 'outline' : 'solid'"
								:color="f.accion === 'Ver' ? 'neutral' : 'primary'"
								:label="f.accion"
								@click="abrirAuditoria(f.auditoria, f.accion, incrustado)"
							/>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-if="filas.length > POR_PAGINA" class="flex items-center justify-between gap-3">
			<p class="m-0 text-sm text-tinta-suave">{{ filas.length }} auditorías</p>
			<div class="flex items-center gap-2">
				<UButton color="neutral" variant="outline" size="sm" label="Anterior" :disabled="pagina === 1" @click="pagina--" />
				<span class="text-sm tabular-nums text-tinta-suave">{{ pagina }} de {{ paginas }}</span>
				<UButton color="neutral" variant="outline" size="sm" label="Siguiente" :disabled="pagina === paginas" @click="pagina++" />
			</div>
		</div>
	</section>
</template>

<style scoped>
.grupo {
	transition: background-color var(--duration-fast) var(--ease-out), transform 160ms var(--ease-out);
}
.grupo:active {
	transform: scale(0.97);
}
</style>

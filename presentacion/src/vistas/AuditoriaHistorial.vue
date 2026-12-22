<script setup lang="ts">
// Historial de auditorías (1.26.0), como la consulta histórica de la DPGC en su sistema: buscador, tres filtros a la
// vista, el resto en «Más filtros», lo elegido como etiquetas que se quitan, y el Excel de lo filtrado. Filtra y pagina
// el servidor: el Excel lleva exactamente lo mismo, completo.
import { ArrowDown2, CloseCircle, Danger, DocumentDownload, Filter, Refresh, Search } from "reicon-vue"
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue"
import { useRoute } from "vue-router"
import { api, ErrorApi, type FiltrosHistorial, type Historial, rutaExcelHistorial } from "../api"
import { abrirAuditoria, fechaCorta, NOMBRE_ESTADO, usarAltoEnPortada } from "../auditoria/comun"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import Paginas from "../componentes/Paginas.vue"
import { pct } from "../graficos/formato"
import { segun } from "../texto"

const ruta = useRoute()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

type Clave = Exclude<keyof FiltrosHistorial, "texto">
const NOMBRES: Record<Clave, string> = {
	periodo: "Periodo",
	programa: "Programa",
	estado: "Estado",
	modalidad: "Modalidad",
	sede: "Sede",
	tipo: "Tipo de proceso",
	macroproceso: "Macroproceso",
	proceso: "Proceso",
}
const PRINCIPALES: Clave[] = ["periodo", "programa", "estado"]
const OTROS: Clave[] = ["modalidad", "sede", "tipo", "macroproceso", "proceso"]
const filtros = reactive<FiltrosHistorial>({})
const texto = ref("")
const mas = ref(false)
const datos = ref<Historial | null>(null)
const error = ref<string | null>(null)
const cargando = ref(false)

let pedido = 0
async function cargar(pagina = 1) {
	const este = ++pedido
	cargando.value = true
	error.value = null
	try {
		const r = await api.historial({ ...filtros, texto: texto.value.trim() || undefined }, pagina)
		if (este === pedido) datos.value = r // solo vale la última búsqueda
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el historial."
	} finally {
		if (este === pedido) cargando.value = false
	}
}
onMounted(() => cargar())
let espera: ReturnType<typeof setTimeout> | undefined
watch(texto, () => {
	clearTimeout(espera)
	espera = setTimeout(() => cargar(), 300)
})
onBeforeUnmount(() => clearTimeout(espera))

function poner(clave: Clave, valor: string | undefined) {
	filtros[clave] = valor
	if (clave === "tipo") filtros.macroproceso = filtros.proceso = undefined
	if (clave === "macroproceso") filtros.proceso = undefined
	cargar()
}
function limpiar() {
	for (const c of [...PRINCIPALES, ...OTROS]) filtros[c] = undefined
	const conTexto = Boolean(texto.value)
	texto.value = ""
	if (!conTexto) cargar()
}
const sueltas = (xs: string[]) => xs.map((x) => ({ label: x, value: x }))
const opciones = computed<Record<Clave, { label: string; value: string }[]>>(() => {
	const f = datos.value?.filtros
	return {
		periodo: sueltas(f?.periodos ?? []),
		programa: sueltas(f?.programas ?? []),
		estado: (f?.estados ?? []).map((e) => ({ label: NOMBRE_ESTADO[e.value as keyof typeof NOMBRE_ESTADO] ?? e.label, value: e.value })),
		modalidad: sueltas(f?.modalidades ?? []),
		sede: f?.sedes ?? [],
		tipo: sueltas(f?.tipos ?? []),
		macroproceso: (f?.macroprocesos ?? []).filter((m) => !filtros.tipo || m.tipo === filtros.tipo),
		proceso: (f?.procesos ?? []).filter((p) => !filtros.macroproceso || p.macroproceso === filtros.macroproceso),
	}
})
const activos = computed(() =>
	[...PRINCIPALES, ...OTROS]
		.filter((c) => filtros[c])
		.map((c) => ({ clave: c, nombre: NOMBRES[c], valor: opciones.value[c].find((o) => o.value === filtros[c])?.label ?? filtros[c] })),
)
const otrosActivos = computed(() => OTROS.filter((c) => filtros[c]).length)
const excel = computed(() => rutaExcelHistorial({ ...filtros, texto: texto.value.trim() || undefined }))
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-historial" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<div class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 id="titulo-historial" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Historial de auditorías</h1>
				<p class="m-0 text-sm text-tinta-suave">Las auditorías de cualquier periodo, con su resultado.</p>
			</div>
			<UButton v-if="datos?.puede_exportar" :to="excel" external color="neutral" variant="outline" label="Descargar Excel" :disabled="!datos.total" download>
				<template #leading><DocumentDownload :size="18" aria-hidden="true" /></template>
			</UButton>
		</div>

		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar()">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
		<div v-if="!datos && !error" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
			<USkeleton class="h-64 w-full" />
		</div>

		<template v-if="datos">
			<div class="grid gap-3 rounded-panel border border-borde bg-superficie p-4">
				<div class="flex flex-wrap items-end gap-3">
					<label class="grid min-w-64 flex-1 gap-1 text-xs font-semibold text-tinta-suave">
						Buscar
						<span class="flex items-center gap-2 rounded-control border border-borde bg-superficie px-3 py-1.5">
							<Search :size="16" class="text-tinta-tenue" aria-hidden="true" />
							<input v-model="texto" type="search" placeholder="Programa, procedimiento, auditor, código…" class="min-w-0 flex-1 border-0 bg-transparent text-sm font-normal text-tinta outline-none" />
						</span>
					</label>
					<label v-for="c in PRINCIPALES" :key="c" class="grid gap-1 text-xs font-semibold text-tinta-suave">
						{{ NOMBRES[c] }}
						<USelect :model-value="filtros[c]" :items="opciones[c]" placeholder="Todos" :class="c === 'programa' ? 'w-60' : 'w-40'" @update:model-value="poner(c, $event as string)">
							<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						</USelect>
					</label>
					<UButton color="neutral" variant="outline" :label="otrosActivos ? `Más filtros (${otrosActivos})` : 'Más filtros'" :aria-expanded="mas" aria-controls="mas-filtros" @click="mas = !mas">
						<template #leading><Filter :size="16" aria-hidden="true" /></template>
					</UButton>
				</div>
				<div v-if="mas" id="mas-filtros" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
					<label v-for="c in OTROS" :key="c" class="grid min-w-0 gap-1 text-xs font-semibold text-tinta-suave">
						{{ NOMBRES[c] }}
						<USelect :model-value="filtros[c]" :items="opciones[c]" placeholder="Todos" :disabled="!opciones[c].length" class="w-full" @update:model-value="poner(c, $event as string)">
							<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						</USelect>
					</label>
				</div>
				<div v-if="activos.length" class="flex flex-wrap items-center gap-2" aria-label="Filtros elegidos">
					<button
						v-for="a in activos"
						:key="a.clave"
						type="button"
						class="inline-flex items-center gap-1 rounded-full bg-superficie-3 px-2.5 py-1 text-xs text-tinta hover:bg-borde"
						:aria-label="`Quitar el filtro ${a.nombre}: ${a.valor}`"
						@click="poner(a.clave, undefined)"
					>
						<span class="text-tinta-suave">{{ a.nombre }}:</span> <strong>{{ a.valor }}</strong>
						<CloseCircle :size="14" aria-hidden="true" />
					</button>
					<UButton size="sm" color="neutral" variant="ghost" label="Quitar todos" @click="limpiar" />
				</div>
			</div>

			<p class="m-0 text-sm tabular-nums text-tinta-suave" aria-live="polite">
				{{ datos.total }} {{ segun(datos.total, "auditoría", "auditorías") }}{{ datos.total < datos.sin_filtrar ? ` de ${datos.sin_filtrar}` : "" }}
			</p>
			<p v-if="!datos.total" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
				{{ datos.sin_filtrar ? "Ninguna auditoría coincide. Pruebe con otros filtros." : "Todavía no hay auditorías." }}
			</p>
			<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie transition-opacity duration-150" :class="cargando ? 'opacity-60' : ''">
				<table class="w-full min-w-[980px] border-collapse text-sm">
					<thead>
						<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
							<th class="px-4 py-2 font-semibold">Periodo</th>
							<th class="px-4 py-2 font-semibold">Programa y sede</th>
							<th class="px-4 py-2 font-semibold">Proceso y procedimiento</th>
							<th class="px-4 py-2 font-semibold">Auditor</th>
							<th class="px-4 py-2 font-semibold">Fecha límite</th>
							<th class="px-4 py-2 font-semibold">Estado</th>
							<th class="px-4 py-2 text-right font-semibold">Cumplimiento</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="f in datos.auditorias" :key="f.auditoria" class="border-b border-borde/60 align-top last:border-0">
							<td class="whitespace-nowrap px-4 py-3 text-tinta-suave">{{ f.periodo ?? "—" }}</td>
							<td class="px-4 py-3">
								<button type="button" class="block text-left font-medium text-accion underline-offset-2 hover:underline" @click="abrirAuditoria(f.auditoria, 'Ver', incrustado)">{{ f.programa }}</button>
								<span class="text-xs text-tinta-tenue">{{ [f.sede_nombre, f.modalidad, f.auditoria].filter(Boolean).join(" · ") }}</span>
							</td>
							<td class="px-4 py-3">
								<span class="block text-xs text-tinta-tenue">{{ [f.tipo, f.macroproceso_nombre].filter(Boolean).join(" › ") }}</span>
								<span class="block text-tinta">{{ f.proceso }} · {{ f.proceso_nombre }}</span>
								<span v-for="p in f.procedimientos" :key="p" class="block font-mono text-xs text-tinta-suave">{{ p }}</span>
							</td>
							<td class="px-4 py-3 text-tinta-suave">{{ f.lider ?? "—" }}</td>
							<td class="whitespace-nowrap px-4 py-3 text-tinta-suave">{{ fechaCorta(f.fecha_limite) }}</td>
							<td class="px-4 py-3"><EstadoAuditoria :estado="f.estado" :devuelta="f.devuelta" /></td>
							<td class="whitespace-nowrap px-4 py-3 text-right tabular-nums">
								<span class="block text-tinta">{{ f.cumplimiento === null ? "—" : pct(f.cumplimiento) }}</span>
								<span v-if="f.resultado" class="text-xs" :class="f.resultado === 'Oficial' ? 'text-exito' : 'text-tinta-tenue'">{{ f.resultado }}</span>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<Paginas :pagina="datos.pagina" :paginas="datos.paginas" :total="datos.total" :por-pagina="datos.por_pagina" :cargando="cargando" @ir="cargar" />
		</template>
	</section>
</template>

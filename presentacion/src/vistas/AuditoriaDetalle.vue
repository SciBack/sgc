<script setup lang="ts">
// Una auditoría: su cumplimiento en puntos, una casilla por registro y lo que el auditor debe revisar
// antes de cerrar. Solo lee; se trabaja en el SGC (lista de verificación y hallazgos).
import { ArrowLeft, Danger, Export, Flag, InfoCircle, Paperclip, People, Refresh, ShieldTick } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { api, type DetalleAuditoria, enDesk, ErrorApi, type PuntoLista, type Resultado } from "../api"
import Panel from "../componentes/Panel.vue"
import { cifra, pct } from "../graficos/formato"
import { segun } from "../texto"

const props = defineProps<{ auditoria: string }>()
const datos = ref<DetalleAuditoria | null>(null)
const error = ref<string | null>(null)
const filtro = ref<"todos" | "revisar" | "pendientes">("todos")

async function cargar() {
	error.value = null
	datos.value = null
	try {
		datos.value = await api.auditoria(props.auditoria)
		if (!datos.value) error.value = "No existe esa auditoría o no tiene permiso para verla."
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la auditoría."
	}
}
onMounted(cargar)
watch(() => props.auditoria, cargar)

const RESULTADO: Record<Resultado, { corto: string; clase: string; casilla: string }> = {
	Conforme: { corto: "Conforme", clase: "bg-exito/10 text-exito", casilla: "bg-relleno-exito text-tinta" },
	"Conforme parcialmente": { corto: "Parcial", clase: "bg-aviso/10 text-aviso", casilla: "bg-relleno-aviso text-tinta" },
	"No conforme": { corto: "No conforme", clase: "bg-peligro/10 text-peligro", casilla: "bg-relleno-peligro text-white" },
	// Observación: se cumple, con algo que mejorar (cuenta como conforme)
	Observacion: { corto: "Observación", clase: "bg-exito/10 text-exito", casilla: "bg-relleno-exito text-tinta" },
	"No aplica": { corto: "No aplica", clase: "bg-superficie-3 text-tinta-suave", casilla: "bg-borde text-tinta-suave" },
	Pendiente: { corto: "Pendiente", clase: "bg-superficie-3 text-tinta-tenue", casilla: "border border-dashed border-borde-fuerte text-tinta-tenue" },
}

// Lo que no cuadra: un «no conforme» sin hallazgo, o un conforme sin evidencia que lo sostenga (lo decide el servidor).
const revisar = (p: PuntoLista) => (p.resultado === "No conforme" && !p.hallazgo) || p.sin_evidencia

const porProcedimiento = computed(() => {
	const grupos = new Map<string, PuntoLista[]>()
	for (const p of datos.value?.registros ?? []) {
		if (filtro.value === "revisar" && !revisar(p)) continue
		if (filtro.value === "pendientes" && p.resultado !== "Pendiente") continue
		grupos.set(p.procedimiento, [...(grupos.get(p.procedimiento) ?? []), p])
	}
	return [...grupos]
})
const nRevisar = computed(() => (datos.value?.registros ?? []).filter(revisar).length)

// El anillo del cumplimiento: circunferencia de r = 52.
const CIRC = 2 * Math.PI * 52
const arco = computed(() => (datos.value?.cumplimiento ?? 0) / 100)
const COLOR_NIVEL = { Alto: "var(--color-relleno-exito)", Medio: "var(--color-relleno-aviso)", Bajo: "var(--color-relleno-peligro)" }
const ESTADO: Record<string, string> = { "En ejecucion": "En ejecución" }
const fecha = (iso: string | null) =>
	iso ? new Date(`${iso}T12:00:00`).toLocaleDateString("es-PE", { day: "numeric", month: "long", year: "numeric" }) : "sin fecha"
</script>

<template>
	<section aria-labelledby="titulo-auditoria">
		<UButton :to="{ name: 'auditoria' }" color="neutral" variant="ghost" size="sm" label="Tablero de auditorías" class="-ml-2 mb-2">
			<template #leading><ArrowLeft :size="16" aria-hidden="true" /></template>
		</UButton>

		<div v-if="error" role="alert" class="flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5">
			<Danger :size="22" class="text-peligro" aria-hidden="true" />
			<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
			<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<USkeleton v-else-if="!datos" class="h-64 rounded-panel" />

		<template v-else>
			<div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
				<div class="min-w-0">
					<p class="mb-1 text-xs font-bold uppercase tracking-widest text-tinta-tenue">
						{{ datos.auditoria }} · {{ datos.proceso }}
					</p>
					<h1 id="titulo-auditoria" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta sm:text-3xl">
						{{ datos.programa }}<span class="text-tinta-tenue"> · {{ datos.sede_nombre }}</span>
					</h1>
					<p class="m-0 mt-1 text-sm text-tinta-suave">
						{{ ESTADO[datos.estado] ?? datos.estado }} · {{ datos.programa_auditoria }} · {{ fecha(datos.fecha_plan) }}
					</p>
				</div>
				<div class="flex flex-wrap gap-2">
					<UButton :to="enDesk.listaDeVerificacion(datos.auditoria)" target="_blank" color="neutral" variant="outline" label="Lista de verificación">
						<template #trailing><Export :size="16" aria-hidden="true" /></template>
					</UButton>
					<UButton :to="enDesk.auditoria(datos.auditoria)" target="_blank" color="neutral" variant="outline" label="Abrir en el SGC">
						<template #trailing><Export :size="16" aria-hidden="true" /></template>
					</UButton>
				</div>
			</div>

			<!-- Resultado -->
			<div class="mt-6 grid gap-4 lg:grid-cols-3">
				<section class="relative overflow-hidden rounded-panel border border-borde bg-superficie p-6 lg:col-span-2" aria-labelledby="titulo-resultado">
					<h2 id="titulo-resultado" class="sr-only">Resultado</h2>
					<span
						class="absolute right-5 top-5 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold"
						:class="datos.oficial ? 'bg-exito/10 text-exito' : 'bg-aviso/10 text-aviso'"
					>
						<ShieldTick v-if="datos.oficial" :size="14" aria-hidden="true" />
						<InfoCircle v-else :size="14" aria-hidden="true" />
						{{ datos.oficial ? "Oficial · informe aprobado" : "Preliminar · puede cambiar" }}
					</span>
					<div class="flex flex-wrap items-center gap-8">
						<svg viewBox="0 0 120 120" class="size-36 shrink-0" role="img" :aria-label="`Cumplimiento ${datos.cumplimiento === null ? 'sin evaluar' : pct(datos.cumplimiento)}`">
							<circle cx="60" cy="60" r="52" fill="none" stroke="var(--color-superficie-3)" stroke-width="12" />
							<circle
								class="anillo"
								transform="rotate(-90 60 60)"
								cx="60" cy="60" r="52" fill="none" stroke-width="12" stroke-linecap="round"
								:stroke="datos.nivel ? COLOR_NIVEL[datos.nivel] : 'transparent'"
								:stroke-dasharray="`${CIRC * arco} ${CIRC}`"
							/>
							<text x="60" y="64" text-anchor="middle" class="fill-tinta font-display text-[24px] font-bold">
								{{ datos.cumplimiento === null ? "—" : pct(datos.cumplimiento, 0) }}
							</text>
							<text x="60" y="80" text-anchor="middle" class="fill-tinta-tenue text-[9px]">{{ cifra(datos.puntos) }} de {{ datos.posibles }} puntos</text>
						</svg>
						<div class="min-w-0">
							<p v-if="datos.nivel" class="m-0 font-display text-xl font-bold text-tinta">Cumplimiento {{ datos.nivel.toLowerCase() }}</p>
							<p v-else class="m-0 font-display text-xl font-bold text-tinta">Sin evaluar todavía</p>
							<dl class="m-0 mt-3 grid grid-cols-2 gap-x-8 gap-y-2 sm:grid-cols-4">
								<div><dt class="text-xs text-tinta-tenue">Puntos</dt><dd class="m-0 font-display text-lg font-bold tabular-nums text-tinta">{{ cifra(datos.puntos) }} de {{ datos.posibles }}</dd></div>
								<div><dt class="text-xs text-tinta-tenue">Conformes</dt><dd class="m-0 font-display text-lg font-bold tabular-nums text-tinta">{{ datos.conformes }}</dd></div>
								<div><dt class="text-xs text-tinta-tenue">Parciales</dt><dd class="m-0 font-display text-lg font-bold tabular-nums text-tinta">{{ datos.parciales }}</dd></div>
								<div><dt class="text-xs text-tinta-tenue">No conformes</dt><dd class="m-0 font-display text-lg font-bold tabular-nums text-tinta">{{ datos.no_conformes }}</dd></div>
							</dl>
							<p class="m-0 mt-2 text-xs text-tinta-tenue">
								{{ datos.no_aplica }} no aplican y {{ datos.pendientes }} pendientes: no cuentan. Cortes: medio {{ datos.umbrales.medio }} %, alto {{ datos.umbrales.alto }} %.
							</p>
						</div>
					</div>
					<!-- Una casilla por registro -->
					<div class="mt-6 border-t border-borde pt-4">
						<p class="m-0 mb-2 text-xs font-semibold text-tinta-suave">Una casilla por registro · pasa el cursor para ver cuál es</p>
						<ul class="m-0 flex list-none flex-wrap gap-1.5 p-0">
							<li v-for="p in datos.registros" :key="p.codigo">
								<span
									class="grid size-8 place-items-center rounded-md text-[11px] font-bold tabular-nums"
									:class="RESULTADO[p.resultado].casilla"
									:title="`${p.codigo} · ${p.nombre}: ${p.resultado}`"
								>{{ p.orden }}</span>
							</li>
						</ul>
					</div>
				</section>

				<Panel id="titulo-revisar" titulo="Antes de cerrar" nota="lo que el sistema encontró en la lista">
					<ul class="m-0 grid list-none gap-3 p-0 text-sm">
						<li class="flex gap-3">
							<Flag :size="18" class="mt-0.5 shrink-0" :class="datos.sin_hallazgo ? 'text-peligro' : 'text-exito'" aria-hidden="true" />
							<span>
								<strong class="text-tinta">{{ segun(datos.sin_hallazgo, "1 «no conforme» sin hallazgo.", `${datos.sin_hallazgo} «no conforme» sin hallazgo.`, "Todo «no conforme» tiene su hallazgo.") }}</strong>
								<span class="block text-tinta-suave">Todo punto no conforme debe tener su hallazgo; «Generar hallazgos» los crea.</span>
							</span>
						</li>
						<li class="flex gap-3">
							<Paperclip :size="18" class="mt-0.5 shrink-0" :class="datos.sin_evidencia ? 'text-aviso' : 'text-exito'" aria-hidden="true" />
							<span>
								<strong class="text-tinta">{{ segun(datos.sin_evidencia, "1 conforme sin evidencia.", `${datos.sin_evidencia} conformes sin evidencia.`, "Todo conforme tiene su evidencia.") }}</strong>
								<span class="block text-tinta-suave">Un «conforme» se sostiene con la evidencia vista.</span>
							</span>
						</li>
						<li class="flex gap-3">
							<People :size="18" class="mt-0.5 shrink-0 text-tinta-suave" aria-hidden="true" />
							<span>
								<strong class="text-tinta">Equipo</strong>
								<span v-for="m in datos.equipo" :key="m.nombre" class="block text-tinta-suave">{{ m.nombre }} · {{ m.rol }}</span>
							</span>
						</li>
					</ul>
				</Panel>
			</div>

			<!-- Registros -->
			<Panel id="titulo-registros" class="mt-4" titulo="Registros evaluados" :nota="`${datos.registros.length} puntos de la lista de verificación, por procedimiento`">
				<template #accion>
					<div class="flex gap-1" role="group" aria-label="Filtrar los registros">
						<UButton size="xs" :variant="filtro === 'todos' ? 'solid' : 'ghost'" color="neutral" label="Todos" @click="filtro = 'todos'" />
						<UButton size="xs" :variant="filtro === 'revisar' ? 'solid' : 'ghost'" color="neutral" :label="`Por revisar (${nRevisar})`" @click="filtro = 'revisar'" />
						<UButton size="xs" :variant="filtro === 'pendientes' ? 'solid' : 'ghost'" color="neutral" :label="`Pendientes (${datos.pendientes})`" @click="filtro = 'pendientes'" />
					</div>
				</template>
				<p v-if="!porProcedimiento.length" class="m-0 text-sm text-tinta-suave">Nada con este filtro.</p>
				<div v-for="[proc, puntos] in porProcedimiento" :key="proc" class="mt-2 first:mt-0">
					<h3 class="m-0 mb-1 text-xs font-bold uppercase tracking-wider text-tinta-tenue">{{ proc }}</h3>
					<ul class="m-0 grid list-none gap-0 p-0">
						<li v-for="p in puntos" :key="p.codigo" class="grid grid-cols-[3.5rem_minmax(0,1fr)_auto] items-start gap-3 border-t border-borde py-2.5 first:border-t-0">
							<span class="pt-0.5 text-xs font-bold tabular-nums text-tinta-suave">{{ p.codigo.replace(/^.*-(R\d+)$/, "$1") }}</span>
							<span class="min-w-0">
								<span class="block text-sm text-tinta">{{ p.nombre }}</span>
								<span v-if="p.observacion" class="block text-xs text-tinta-suave">{{ p.observacion }}</span>
								<span class="mt-1 flex flex-wrap gap-3 text-xs">
									<span v-if="p.evidencia" class="inline-flex items-center gap-1 text-tinta-tenue"><Paperclip :size="12" aria-hidden="true" />con evidencia</span>
									<span v-else-if="p.sin_evidencia" class="inline-flex items-center gap-1 font-semibold text-aviso"><Paperclip :size="12" aria-hidden="true" />sin evidencia</span>
									<span v-if="p.hallazgo" class="inline-flex items-center gap-1 text-tinta-tenue"><Flag :size="12" aria-hidden="true" />{{ p.hallazgo }}</span>
									<span v-else-if="p.resultado === 'No conforme'" class="inline-flex items-center gap-1 font-semibold text-peligro"><Flag :size="12" aria-hidden="true" />sin hallazgo</span>
								</span>
							</span>
							<span class="whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold" :class="RESULTADO[p.resultado].clase">{{ RESULTADO[p.resultado].corto }}</span>
						</li>
					</ul>
				</div>
			</Panel>
		</template>
	</section>
</template>

<style scoped>
.anillo {
	transition: stroke-dasharray 600ms var(--ease-out);
}
</style>

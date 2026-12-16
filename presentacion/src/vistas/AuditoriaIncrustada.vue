<script setup lang="ts">
// El tablero de auditoría, en corto, para incrustarlo en la portada del área de Auditoría del Desk (Custom HTML
// Block con un iframe a /sgc/auditoria/resumen, como el ranking de Acreditación). Al entrar al área se ve cómo va
// el programa sin abrir otra pestaña. Misma API y mismos permisos que el tablero completo.
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from "vue"
import { api, ErrorApi, type EstadoAuditoria, type TableroAuditoria } from "../api"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import { colorDeNivel, nivelDe, rankingCumplimiento } from "../graficos/opciones-auditoria"

const datos = ref<TableroAuditoria | null>(null)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)
const raiz = ref<HTMLElement | null>(null)
const compacto = ref(false)

const ESTADOS: { valor: EstadoAuditoria; nombre: string; relleno: string }[] = [
	{ valor: "Planificada", nombre: "Planificada", relleno: "bg-borde-fuerte" },
	{ valor: "En ejecucion", nombre: "En ejecución", relleno: "bg-info" },
	{ valor: "Ejecutada", nombre: "Por verificar", relleno: "bg-relleno-aviso" },
	{ valor: "Verificada", nombre: "Verificada", relleno: "bg-info" },
	{ valor: "Informe emitido", nombre: "Informe emitido", relleno: "bg-tinta-suave" },
	{ valor: "Cerrada", nombre: "Cerrada", relleno: "bg-relleno-exito" },
	{ valor: "Anulada", nombre: "Anulada", relleno: "bg-borde" },
]

const auditorias = computed(() => datos.value?.auditorias ?? [])
const vigentes = computed(() => auditorias.value.filter((a) => a.estado !== "Anulada"))
const evaluadas = computed(() => vigentes.value.filter((a) => a.posibles > 0))
// En la portada caben pocas: las de menor cumplimiento, que son las que piden atención. Las demás, en el tablero.
const MAXIMO = 10
const mostradas = computed(() =>
	[...evaluadas.value].sort((a, b) => (a.cumplimiento ?? 0) - (b.cumplimiento ?? 0)).slice(0, MAXIMO),
)
const orden = computed(() => [...mostradas.value].sort((a, b) => (b.cumplimiento ?? 0) - (a.cumplimiento ?? 0)))

// Suma de puntos, nunca promedio de porcentajes (igual que el tablero completo).
const resumen = computed(() => {
	const v = vigentes.value
	const puntos = v.reduce((s, x) => s + x.puntos, 0)
	const posibles = v.reduce((s, x) => s + x.posibles, 0)
	const cuenta = (e: EstadoAuditoria) => auditorias.value.filter((x) => x.estado === e).length
	return {
		total: auditorias.value.length,
		porEstado: ESTADOS.map((e) => ({ ...e, n: cuenta(e.valor) })).filter((e) => e.n),
		terminadas: cuenta("Ejecutada") + cuenta("Verificada") + cuenta("Informe emitido") + cuenta("Cerrada"),
		vencidas: auditorias.value.filter((x) => x.vencida).length,
		porVerificar: cuenta("Ejecutada"),
		hallazgos: auditorias.value.reduce((s, x) => s + x.hallazgos, 0),
		puntos,
		posibles,
		cumplimiento: posibles ? (100 * puntos) / posibles : null,
	}
})
const colorCumplimiento = computed(() =>
	datos.value && colores.value
		? colorDeNivel(nivelDe(resumen.value.cumplimiento, datos.value.umbrales), colores.value)
		: undefined,
)

const ranking = computed(() =>
	datos.value && colores.value && evaluadas.value.length
		? rankingCumplimiento(mostradas.value, datos.value.umbrales, colores.value, compacto.value)
		: null,
)
const alto = computed(() => `${Math.max(9, mostradas.value.length * 2.1 + 3)}rem`)

// Cada auditoría abre su vista en el tablero, en otra pestaña: dentro del Desk no hay sitio para ella.
function abrir(i: number) {
	const a = orden.value[i]
	if (a) window.open(`/sgc/auditoria/${encodeURIComponent(a.auditoria)}`, "_blank", "noopener")
}

// La portada ajusta el alto del iframe a lo que ocupa esto (mismo origen; el bloque escucha el mensaje).
let observador: ResizeObserver | null = null
function avisarAlto() {
	if (raiz.value) compacto.value = raiz.value.clientWidth < 560
	if (window.parent !== window && raiz.value) {
		window.parent.postMessage({ sgcAltura: raiz.value.scrollHeight }, window.location.origin)
	}
}

onMounted(async () => {
	colores.value = leerColores()
	observador = new ResizeObserver(avisarAlto)
	if (raiz.value) observador.observe(raiz.value)
	try {
		datos.value = await api.auditorias({})
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el tablero de auditoría."
	}
})
onBeforeUnmount(() => observador?.disconnect())
</script>

<template>
	<section ref="raiz" class="bg-superficie p-1" aria-label="Cómo va la auditoría interna">
		<p v-if="error" class="m-0 text-sm text-tinta-suave">{{ error }}</p>
		<USkeleton v-else-if="!datos" class="h-40 rounded-panel" />
		<p v-else-if="!resumen.total" class="m-0 text-sm text-tinta-suave">
			Todavía no hay auditorías: el tablero se llena cuando se programe la primera.
		</p>
		<template v-else>
			<dl class="m-0 grid grid-cols-2 gap-3 sm:grid-cols-4">
				<div class="rounded-control border border-borde p-3">
					<dt class="text-xs font-semibold text-tinta-suave">Auditorías</dt>
					<dd class="m-0 font-display text-2xl font-bold tabular-nums text-tinta">{{ resumen.total }}</dd>
					<dd class="m-0 text-xs text-tinta-tenue">{{ resumen.terminadas }} terminadas</dd>
				</div>
				<div class="rounded-control border border-borde p-3">
					<dt class="text-xs font-semibold text-tinta-suave">Cumplimiento</dt>
					<dd class="m-0 font-display text-2xl font-bold tabular-nums" :style="{ color: colorCumplimiento }">
						{{ resumen.cumplimiento === null ? "—" : pct(resumen.cumplimiento) }}
					</dd>
					<dd class="m-0 text-xs text-tinta-tenue">
						{{ resumen.posibles ? `${cifra(resumen.puntos)} de ${resumen.posibles} puntos` : "aún sin puntos evaluados" }}
					</dd>
				</div>
				<div class="rounded-control border border-borde p-3">
					<dt class="text-xs font-semibold text-tinta-suave">Vencidas</dt>
					<dd class="m-0 font-display text-2xl font-bold tabular-nums" :class="resumen.vencidas ? 'text-peligro' : 'text-tinta'">
						{{ resumen.vencidas }}
					</dd>
					<dd class="m-0 text-xs text-tinta-tenue">pasó su fecha límite</dd>
				</div>
				<div class="rounded-control border border-borde p-3">
					<dt class="text-xs font-semibold text-tinta-suave">Por verificar</dt>
					<dd class="m-0 font-display text-2xl font-bold tabular-nums text-tinta">{{ resumen.porVerificar }}</dd>
					<dd class="m-0 text-xs text-tinta-tenue">{{ resumen.hallazgos }} hallazgos en total</dd>
				</div>
			</dl>

			<div class="mt-4">
				<p class="m-0 text-xs font-semibold text-tinta-suave">Estado del programa</p>
				<div class="mt-1.5 flex h-3 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
					<span v-for="e in resumen.porEstado" :key="e.valor" :class="e.relleno" :style="{ width: `${(100 * e.n) / resumen.total}%` }" />
				</div>
				<ul class="m-0 mt-2 flex list-none flex-wrap gap-x-4 gap-y-1 p-0 text-xs text-tinta-suave">
					<li v-for="e in resumen.porEstado" :key="e.valor" class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-full" :class="e.relleno" aria-hidden="true" />
						{{ e.nombre }} <strong class="tabular-nums text-tinta">{{ e.n }}</strong>
					</li>
				</ul>
			</div>

			<div class="mt-4">
				<p class="m-0 text-xs font-semibold text-tinta-suave">
					{{ evaluadas.length > MAXIMO ? `Las ${MAXIMO} auditorías con menor cumplimiento (de ${evaluadas.length})` : "Cumplimiento por auditoría" }}
					<span v-if="ranking" class="font-normal text-tinta-tenue">
						· líneas: medio ({{ datos.umbrales.medio }} %) y alto ({{ datos.umbrales.alto }} %) · pulsa una para abrirla
					</span>
				</p>
				<Grafico
					v-if="ranking"
					class="mt-1"
					:opciones="ranking"
					:alto="alto"
					descripcion="Cumplimiento de cada auditoría evaluada, de mayor a menor"
					@clic="abrir"
				/>
				<p v-else class="m-0 mt-1 text-sm text-tinta-suave">
					Aparece en cuanto un auditor marque el primer punto de su lista de verificación.
				</p>
			</div>
		</template>
	</section>
</template>

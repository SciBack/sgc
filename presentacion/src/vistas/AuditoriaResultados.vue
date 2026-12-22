<script setup lang="ts">
// Resultados por proceso (1.23.0), como la pantalla de la DPGC en su sistema de auditoría: se elige el tipo de proceso
// y el proceso (y, si se quiere, el periodo) y se ven el cumplimiento de cada auditoría terminada por programa o por
// campus, los indicadores del proceso en cada grupo y el detalle. El cumplimiento del proceso suma puntos (lo calcula
// el servidor): no es un promedio de porcentajes. Cada auditoría lleva su sello Oficial o Preliminar.
import { ArrowDown2, ArrowLeft, ChartBar, CloseCircle, Danger, MinusCircle, Ranking, Refresh, TickCircle } from "reicon-vue"
import { computed, onMounted, ref, shallowRef, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, ErrorApi, type ResultadoAuditoria, type ResultadosProceso } from "../api"
import { fechaCorta, usarAltoEnPortada } from "../auditoria/comun"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import Panel from "../componentes/Panel.vue"
import Tarjeta from "../componentes/Tarjeta.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import { colorDeNivel, nivelDe, rankingCumplimiento } from "../graficos/opciones-auditoria"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const tipo = ref<string | undefined>()
const proceso = ref<string | undefined>()
const periodo = ref<string | undefined>()
const datos = ref<ResultadosProceso | null>(null)
const cargando = ref(false)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)

async function cargar() {
	error.value = null
	cargando.value = true
	try {
		datos.value = await api.resultadosPorProceso(proceso.value, periodo.value)
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudieron cargar los resultados."
	} finally {
		cargando.value = false
	}
}
onMounted(() => {
	colores.value = leerColores()
	cargar()
})
watch([proceso, periodo], cargar)
watch(tipo, () => {
	if (proceso.value && !procesos.value.some((p) => p.value === proceso.value)) proceso.value = undefined
})

const tipos = computed(() => (datos.value?.filtros.tipos ?? []).map((t) => ({ label: t, value: t })))
const procesos = computed(() => (datos.value?.filtros.procesos ?? []).filter((p) => !tipo.value || p.tipo === tipo.value))
const periodos = computed(() => (datos.value?.filtros.periodos ?? []).map((p) => ({ label: p, value: p })))

const d = computed(() => (datos.value?.proceso ? datos.value : null))
const campus = computed(() => d.value?.agrupado_por === "campus")
const grupo = computed(() => (campus.value ? "Campus" : "Programa y sede"))
const evaluadas = computed(() => (d.value?.auditorias ?? []).filter((a) => a.cumplimiento !== null))
const ranking = computed(() => {
	const c = colores.value
	if (!c || !d.value || !evaluadas.value.length) return null
	const filas = evaluadas.value.map((a) => ({ ...a, programa: a.etiqueta, sede_nombre: null }))
	return rankingCumplimiento(filas, d.value.umbrales, c)
})
const altoRanking = computed(() => `${Math.max(10, evaluadas.value.length * 2.6 + 3)}rem`)
const colorCumplimiento = (v: number | null) => (colores.value && d.value ? colorDeNivel(nivelDe(v, d.value.umbrales), colores.value) : undefined)

function abrir(a: ResultadoAuditoria) {
	const destino = `/sgc/auditoria/${encodeURIComponent(a.auditoria)}`
	if (incrustado) window.open(destino, "_blank", "noopener")
	else window.location.href = destino
}
function abrirDesdeGrafico(i: number) {
	const ordenadas = [...evaluadas.value].sort((a, b) => (b.cumplimiento ?? 0) - (a.cumplimiento ?? 0))
	if (ordenadas[i]) abrir(ordenadas[i])
}
function volver() {
	router.push({ name: incrustado ? "auditoria-resumen" : "auditoria-inicio" })
}
const valor = (v: number | null) => (v === null ? "—" : cifra(v))
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-resultados" class="grid gap-4" :class="incrustado ? 'bg-fondo p-1' : ''">
		<div>
			<UButton color="neutral" variant="ghost" size="sm" label="Inicio de auditoría" class="-ml-2" @click="volver">
				<template #leading><ArrowLeft :size="16" aria-hidden="true" /></template>
			</UButton>
			<h1 id="titulo-resultados" class="m-0 text-2xl font-bold text-tinta">Resultados por proceso</h1>
			<p class="m-0 text-sm text-tinta-suave">Elija el tipo de proceso y el proceso para ver los resultados de sus auditorías.</p>
		</div>

		<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
			<Danger :size="20" aria-hidden="true" />
			<span class="flex-1">{{ error }}</span>
			<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<div class="grid gap-3 rounded-panel border border-borde bg-superficie p-4 sm:grid-cols-3">
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Tipo de proceso
				<USelect v-model="tipo" :items="tipos" placeholder="Estratégico, clave, soporte…" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Proceso
				<USelect v-model="proceso" :items="procesos" placeholder="Elija el proceso" :disabled="!datos || !procesos.length">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Periodo
				<div class="flex gap-2">
					<USelect v-model="periodo" :items="periodos" placeholder="Todos" class="flex-1" :disabled="!datos">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
					<UButton v-if="periodo" color="neutral" variant="ghost" label="Todos" @click="periodo = undefined" />
				</div>
			</label>
		</div>

		<div v-if="!datos && !error" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
			<USkeleton class="h-48 w-full" />
		</div>
		<p v-else-if="datos && !proceso" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
			Elija un proceso: aquí verá el cumplimiento, los indicadores y el detalle de cada auditoría.
		</p>
		<div v-else-if="cargando && !d" class="grid gap-3" aria-busy="true">
			<USkeleton class="h-24 w-full" />
		</div>
		<p v-else-if="d && !d.auditorias.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
			Este proceso aún no tiene auditorías finalizadas{{ periodo ? " en el periodo elegido" : "" }}. Cuando un auditor
			finalice una, sus resultados aparecerán aquí.
		</p>

		<template v-else-if="d">
			<div class="flex flex-wrap items-center gap-2">
				<span v-if="d.proceso?.tipo" class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs font-semibold text-tinta-suave">{{ d.proceso.tipo }}</span>
				<span class="font-bold text-tinta">{{ d.proceso?.codigo }} · {{ d.proceso?.nombre }}</span>
			</div>

			<div class="grid gap-3 sm:grid-cols-3">
				<Tarjeta
					etiqueta="Cumplimiento del proceso"
					:valor="d.resumen.cumplimiento === null ? '—' : pct(d.resumen.cumplimiento)"
					:nota="d.resumen.posibles ? `${cifra(d.resumen.puntos)} de ${cifra(d.resumen.posibles)} puntos de todas sus auditorías` : 'Sin registros evaluados'"
					:icono="Ranking"
				/>
				<Tarjeta
					:etiqueta="campus ? 'Campus auditados' : 'Auditorías'"
					:valor="d.resumen.auditorias"
					:nota="`${d.resumen.oficiales} con resultado oficial · ${d.resumen.auditorias - d.resumen.oficiales} preliminar(es)`"
					:icono="ChartBar"
				/>
				<Tarjeta
					etiqueta="Indicadores con la meta cumplida"
					:valor="d.resumen.indicadores_con_dato ? `${d.resumen.indicadores_en_meta} de ${d.resumen.indicadores_con_dato}` : '—'"
					nota="Suma de todas las auditorías"
					:icono="TickCircle"
				/>
			</div>

			<Panel
				id="panel-cumplimiento"
				:titulo="campus ? 'Cumplimiento por campus' : 'Cumplimiento por programa'"
				:nota="`Las líneas marcan el ${d.umbrales.medio} % y el ${d.umbrales.alto} %. Con asterisco, resultado preliminar: puede cambiar hasta que se apruebe el informe.`"
			>
				<Grafico
					v-if="ranking"
					:opciones="ranking"
					:alto="altoRanking"
					:descripcion="`Cumplimiento de cada ${campus ? 'campus' : 'programa'}, de mayor a menor`"
					@clic="abrirDesdeGrafico"
				/>
				<p v-else class="m-0 text-sm text-tinta-suave">Ninguna auditoría tiene registros evaluados todavía.</p>
			</Panel>

			<Panel
				id="panel-indicadores"
				:titulo="campus ? 'Indicadores por campus' : 'Indicadores por programa'"
				nota="Resultado de cada indicador del proceso en cada auditoría, frente a su meta."
			>
				<p v-if="!d.indicadores.length" class="m-0 text-sm text-tinta-suave">Las auditorías de este proceso no tienen indicadores.</p>
				<div v-else class="overflow-x-auto">
					<table class="w-full border-collapse text-sm">
						<thead>
							<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
								<th class="sticky left-0 min-w-64 bg-superficie px-3 py-2 font-semibold">Indicador</th>
								<th class="px-3 py-2 text-right font-semibold">Meta</th>
								<th v-for="a in d.auditorias" :key="a.auditoria" class="min-w-28 px-3 py-2 text-right font-semibold">
									{{ a.etiqueta }}<span v-if="!a.oficial" title="Preliminar">*</span>
								</th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="i in d.indicadores" :key="i.codigo" class="border-b border-borde/60 last:border-0">
								<td class="sticky left-0 bg-superficie px-3 py-2">
									<span class="block text-tinta">{{ i.nombre }}</span>
									<span class="font-mono text-xs text-tinta-tenue">{{ i.codigo }}</span>
								</td>
								<td class="whitespace-nowrap px-3 py-2 text-right tabular-nums text-tinta-suave">{{ valor(i.meta) }}</td>
								<td v-for="a in d.auditorias" :key="a.auditoria" class="whitespace-nowrap px-3 py-2 text-right tabular-nums">
									<template v-if="i.por_auditoria[a.auditoria]?.resultado">
										<span
											class="inline-flex items-center gap-1 font-semibold"
											:class="i.por_auditoria[a.auditoria].resultado === 'Conforme' ? 'text-exito' : 'text-peligro'"
										>
											<TickCircle v-if="i.por_auditoria[a.auditoria].resultado === 'Conforme'" :size="14" aria-hidden="true" />
											<CloseCircle v-else :size="14" aria-hidden="true" />
											{{ valor(i.por_auditoria[a.auditoria].valor) }}
											<span class="sr-only">{{ i.por_auditoria[a.auditoria].resultado === "Conforme" ? "alcanza la meta" : "no alcanza la meta" }}</span>
										</span>
									</template>
									<span v-else class="inline-flex items-center gap-1 text-tinta-tenue">
										<MinusCircle :size="14" aria-hidden="true" />
										{{ i.por_auditoria[a.auditoria] ? "Sin dato" : "—" }}
									</span>
								</td>
							</tr>
						</tbody>
					</table>
				</div>
			</Panel>

			<Panel id="panel-detalle" titulo="Detalle de cada auditoría">
				<div class="overflow-x-auto">
					<table class="w-full min-w-[760px] border-collapse text-sm">
						<thead>
							<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
								<th class="px-3 py-2 font-semibold">{{ grupo }}</th>
								<th class="px-3 py-2 font-semibold">Estado</th>
								<th class="px-3 py-2 font-semibold">Registros</th>
								<th class="px-3 py-2 font-semibold">Indicadores</th>
								<th class="px-3 py-2 font-semibold">Finalizada</th>
								<th class="px-3 py-2" />
							</tr>
						</thead>
						<tbody>
							<tr v-for="a in d.auditorias" :key="a.auditoria" class="border-b border-borde/60 align-top last:border-0">
								<td class="px-3 py-3">
									<span class="block font-medium text-tinta">{{ a.etiqueta }}</span>
									<span class="text-xs text-tinta-tenue">{{ [a.auditoria, a.periodo].filter(Boolean).join(" · ") }}</span>
								</td>
								<td class="px-3 py-3">
									<div class="flex flex-wrap items-center gap-1.5">
										<EstadoAuditoria :estado="a.estado" />
										<span
											class="rounded-full px-2 py-0.5 text-xs font-semibold"
											:class="a.oficial ? 'bg-relleno-exito/15 text-exito' : 'bg-relleno-aviso/15 text-aviso'"
										>{{ a.oficial ? "Oficial" : "Preliminar" }}</span>
									</div>
								</td>
								<td class="px-3 py-3">
									<span class="block font-bold tabular-nums" :style="{ color: colorCumplimiento(a.cumplimiento) }">
										{{ a.cumplimiento === null ? "—" : pct(a.cumplimiento) }}
									</span>
									<span class="text-xs text-tinta-tenue">
										{{ a.conformes }} cumple · {{ a.parciales }} parcial · {{ a.no_conformes }} no cumple<template v-if="a.no_aplica"> · {{ a.no_aplica }} no aplica</template>
									</span>
								</td>
								<td class="px-3 py-3 text-tinta-suave">
									{{ a.indicadores_con_dato ? `${a.indicadores_en_meta} de ${a.indicadores_con_dato} en meta` : "—" }}
								</td>
								<td class="whitespace-nowrap px-3 py-3 text-tinta-suave">{{ fechaCorta(a.fecha_fin) }}</td>
								<td class="px-3 py-3 text-right">
									<UButton size="sm" color="neutral" variant="outline" label="Ver detalle" @click="abrir(a)" />
								</td>
							</tr>
						</tbody>
					</table>
				</div>
			</Panel>
		</template>
	</section>
</template>

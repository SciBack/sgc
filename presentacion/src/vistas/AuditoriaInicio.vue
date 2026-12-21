<script setup lang="ts">
// Inicio de Auditoría por perfil (1.20.0), como el sistema de auditoría de la DPGC: saludo, alertas y un panel
// por perfil (DPGC > Auditor > Responsable de calidad). Solo lee; qué ve cada uno lo deciden sus permisos.
import { ArrowDown2, Clock, Danger, Notification, Refresh, UserTick } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, enDesk, ErrorApi, type FilaBandeja, type Grupo, type InicioAuditoria, type Perfil } from "../api"
import { abrirAuditoria, fechaCorta, irAlDesk, plazoLargo, tonoPlazo, usarAltoEnPortada } from "../auditoria/comun"
import CifraEstado from "../componentes/CifraEstado.vue"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import Panel from "../componentes/Panel.vue"
import ResultadosAuditoria from "../componentes/ResultadosAuditoria.vue"
import SeguimientoAuditoria from "../componentes/SeguimientoAuditoria.vue"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const datos = ref<InicioAuditoria | null>(null)
const error = ref<string | null>(null)
const periodo = ref<string | undefined>()
const programa = ref<string | undefined>()
const modalidad = ref<string | undefined>()
let pedido = 0

async function cargar() {
	const este = ++pedido
	error.value = null
	try {
		const r = await api.inicioAuditoria({ periodo: periodo.value, programa: programa.value, modalidad: modalidad.value })
		if (este === pedido) datos.value = r
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el inicio de auditoría."
	}
}
onMounted(cargar)
watch([periodo, programa, modalidad], cargar)

const PANELES: Record<Perfil, string> = { dpgc: "DPGC", auditor: "Auditor", calidad: "Responsable de calidad" }
const elegido = ref<Perfil | null>(null)
const perfiles = computed(() => datos.value?.usuario.perfiles ?? [])
const activo = computed(() => elegido.value ?? perfiles.value[0] ?? null)

const hoy = computed(() => {
	const t = new Intl.DateTimeFormat("es-PE", { timeZone: "America/Lima", dateStyle: "full" }).format(new Date())
	return t.charAt(0).toUpperCase() + t.slice(1)
})
const primerNombre = computed(() => (datos.value?.usuario.nombre ?? "").split(" ")[0])

/** La verificación y el cierre de la DPGC (1.22.0), en la pestaña del grupo. */
function verificacion(grupo: "pendientes" | "verificadas" | "cerradas") {
	router.push({ name: incrustado ? "auditoria-verificacion-portada" : "auditoria-verificacion", query: { grupo } })
}

function irA(vista: "resultados" | "carga") {
	router.push({ name: incrustado ? `auditoria-${vista}-portada` : `auditoria-${vista}` })
}

function bandeja(grupo: Grupo | "todas", mias = false) {
	const query: Record<string, string> = { grupo }
	if (mias) query.mias = "1"
	if (periodo.value) query.periodo = periodo.value
	router.push({ name: incrustado ? "auditoria-bandeja-portada" : "auditoria-bandeja", query })
}
const abrir = (f: FilaBandeja) => abrirAuditoria(f.auditoria, f.accion, incrustado)
function verAuditoria(nombre: string) {
	abrirAuditoria(nombre, "Ver", incrustado)
}

const d = computed(() => datos.value?.dpgc ?? null)
const n = (e: keyof NonNullable<InicioAuditoria["dpgc"]>["por_estado"]) => d.value?.por_estado[e] ?? 0

const TONO_ALERTA = {
	Vencida: "bg-relleno-peligro/20 text-peligro",
	Devuelta: "bg-relleno-aviso/25 text-aviso",
	"Por vencer": "bg-relleno-aviso/25 text-aviso",
	Finalizada: "bg-info/15 text-info",
} as const
const hayFiltros = computed(() => Boolean(periodo.value || programa.value || modalidad.value))
const opciones = (xs: string[] | undefined) => (xs ?? []).map((x) => ({ value: x, label: x }))
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-inicio" class="grid gap-6" :class="incrustado ? 'bg-fondo p-1' : ''">
		<header>
			<h1 id="titulo-inicio" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta">
				Bienvenido(a){{ primerNombre ? `, ${primerNombre}` : "" }}
			</h1>
			<p class="m-0 mt-1 text-sm text-tinta-suave">{{ hoy }}</p>
		</header>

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

		<template v-else>
			<!-- Alertas -->
			<Panel id="titulo-alertas" titulo="Alertas" nota="plazos, devoluciones y auditorías que esperan verificación · desaparecen al atenderse">
				<template #accion>
					<span
						v-if="datos?.alertas.length"
						class="inline-flex items-center gap-1.5 rounded-full bg-relleno-aviso/25 px-2.5 py-0.5 text-xs font-bold text-aviso"
						:aria-label="`${datos.alertas.length} alertas`"
					>
						<Notification :size="14" aria-hidden="true" />{{ datos.alertas.length }}
					</span>
				</template>
				<USkeleton v-if="!datos" class="h-20" />
				<p v-else-if="!datos.alertas.length" class="m-0 text-sm text-tinta-suave">
					Nada pendiente. Aquí aparecerán los plazos próximos, las devoluciones y lo que espera su verificación.
				</p>
				<ul v-else class="m-0 grid list-none gap-1 p-0">
					<li v-for="a in datos.alertas" :key="`${a.tipo}-${a.auditoria}`">
						<button
							type="button"
							class="fila grid w-full grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-3 rounded-control px-2 py-1.5 text-left"
							@click="verAuditoria(a.auditoria)"
						>
							<span class="justify-self-start rounded-full px-2 py-0.5 text-xs font-semibold" :class="TONO_ALERTA[a.tipo]">{{ a.tipo }}</span>
							<span class="min-w-0 truncate text-sm text-tinta">{{ a.texto }}</span>
						</button>
					</li>
				</ul>
			</Panel>

			<!-- Un panel por perfil; con varios, pestañas -->
			<div v-if="perfiles.length > 1" role="tablist" aria-label="Paneles por perfil" class="flex gap-1 border-b border-borde">
				<button
					v-for="p in perfiles"
					:key="p"
					role="tab"
					type="button"
					:aria-selected="activo === p"
					class="pestana -mb-px border-b-2 px-4 py-2 text-sm font-semibold"
					:class="activo === p ? 'border-accion text-tinta' : 'border-transparent text-tinta-suave'"
					@click="elegido = p"
				>
					{{ PANELES[p] }}
				</button>
			</div>
			<p v-else-if="datos && !perfiles.length" class="m-0 text-sm text-tinta-suave">
				Su cuenta no tiene un perfil de auditoría (DPGC, auditor interno o responsable de calidad).
			</p>

			<!-- Panel de la DPGC -->
			<div v-if="activo === 'dpgc' && d" class="grid gap-4">
				<div class="flex flex-wrap items-end justify-between gap-3">
					<h2 class="m-0 font-display text-xl font-bold tracking-tight text-tinta">Panel de control</h2>
					<div class="flex flex-wrap items-end gap-3" role="search" aria-label="Filtrar el panel">
						<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
							Periodo
							<USelect v-model="periodo" :items="opciones(d.filtros.periodos)" placeholder="Todos" class="w-40">
								<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
							</USelect>
						</label>
						<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
							Programa de estudios
							<USelect v-model="programa" :items="opciones(d.filtros.programas)" placeholder="Todos" class="w-64 max-w-full">
								<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
							</USelect>
						</label>
						<label v-if="d.filtros.modalidades.length" class="grid gap-1 text-xs font-semibold text-tinta-suave">
							Modalidad
							<USelect v-model="modalidad" :items="opciones(d.filtros.modalidades)" placeholder="Todas" class="w-40">
								<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
							</USelect>
						</label>
						<UButton v-if="hayFiltros" color="neutral" variant="ghost" label="Quitar filtros" @click="periodo = programa = modalidad = undefined" />
						<div class="ml-auto flex flex-wrap gap-2">
							<UButton color="neutral" variant="outline" label="Resultados por proceso" @click="irA('resultados')" />
							<UButton color="neutral" variant="outline" label="Carga de auditores" @click="irA('carga')" />
							<UButton label="Verificación y cierre" @click="verificacion('pendientes')" />
						</div>
					</div>
				</div>

				<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
					<CifraEstado etiqueta="Programadas" :valor="n('Planificada')" nota="sin iniciar" borde="border-l-borde-fuerte" @abrir="bandeja('atender')" />
					<CifraEstado
						etiqueta="En ejecución"
						:valor="n('En ejecucion')"
						:nota="d.devueltas ? `incluye ${d.devueltas} devuelta(s) para corrección` : 'el auditor está evaluando'"
						borde="border-l-info"
						@abrir="bandeja('atender')"
					/>
					<CifraEstado etiqueta="Finalizadas" :valor="n('Ejecutada')" nota="esperan verificación" borde="border-l-relleno-aviso" @abrir="verificacion('pendientes')" />
					<CifraEstado
						etiqueta="Verificadas"
						:valor="n('Verificada') + n('Informe emitido')"
						:nota="n('Informe emitido') ? `${n('Informe emitido')} con el informe emitido` : 'falta el informe'"
						borde="border-l-info"
						@abrir="verificacion('verificadas')"
					/>
					<CifraEstado etiqueta="Cerradas" :valor="n('Cerrada')" nota="resultado oficial" borde="border-l-relleno-exito" @abrir="verificacion('cerradas')" />
					<CifraEstado
						etiqueta="Vencidas"
						:valor="d.vencidas"
						nota="pasó su fecha límite"
						:borde="d.vencidas ? 'border-l-relleno-peligro' : 'border-l-borde'"
						:alerta="d.vencidas > 0"
						@abrir="bandeja('atender')"
					/>
				</div>

				<div class="grid gap-4 lg:grid-cols-2">
					<Panel id="titulo-por-vencer" titulo="Auditorías por vencer" :nota="`las que vencen en los próximos ${datos?.dias_aviso} días`">
						<template #accion><Clock :size="18" class="text-tinta-tenue" aria-hidden="true" /></template>
						<p v-if="!d.por_vencer.length" class="m-0 text-sm text-tinta-suave">Ninguna auditoría vence en los próximos días.</p>
						<ul v-else class="m-0 grid list-none gap-1 p-0">
							<li v-for="f in d.por_vencer" :key="f.auditoria">
								<button type="button" class="fila w-full rounded-control px-2 py-1.5 text-left text-sm text-tinta" @click="verAuditoria(f.auditoria)">
									<strong>{{ plazoLargo(f.dias) }}</strong> · {{ f.procedimientos.join(", ") || f.auditoria }} · {{ f.programa }}
									<span class="text-tinta-tenue">({{ fechaCorta(f.fecha_limite) }})</span>
								</button>
							</li>
						</ul>
					</Panel>
					<Panel id="titulo-verificacion" titulo="Verificación por auditor" nota="auditorías finalizadas que la DPGC ya verificó">
						<template #accion><UserTick :size="18" class="text-tinta-tenue" aria-hidden="true" /></template>
						<p v-if="!d.verificacion.length" class="m-0 text-sm text-tinta-suave">
							Aparece cuando los auditores finalicen sus auditorías.
						</p>
						<ul v-else class="m-0 grid list-none gap-3 p-0">
							<li v-for="u in d.verificacion" :key="u.usuario" class="grid gap-1.5">
								<div class="flex justify-between gap-3 text-sm">
									<span class="min-w-0 truncate text-tinta">{{ u.nombre }}</span>
									<strong class="tabular-nums text-tinta">{{ u.verificadas }} / {{ u.finalizadas }}</strong>
								</div>
								<div class="h-2 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
									<span class="block h-full bg-info" :style="{ width: `${(100 * u.verificadas) / u.finalizadas}%` }" />
								</div>
							</li>
						</ul>
					</Panel>
				</div>

				<ResultadosAuditoria :resultados="d.resultados" :umbrales="datos!.umbrales" />
				<SeguimientoAuditoria :seguimiento="d.seguimiento" @ver="irAlDesk(enDesk.hallazgos)" />
			</div>

			<!-- Panel del auditor -->
			<div v-else-if="activo === 'auditor' && datos?.auditor" class="grid gap-4">
				<h2 class="m-0 font-display text-xl font-bold tracking-tight text-tinta">Mi panel</h2>
				<div class="grid grid-cols-2 gap-3 md:grid-cols-4">
					<CifraEstado etiqueta="Asignadas" :valor="datos.auditor.asignadas" nota="en las que está en el equipo" borde="border-l-borde-fuerte" @abrir="bandeja('todas', true)" />
					<CifraEstado etiqueta="En ejecución" :valor="datos.auditor.en_ejecucion" borde="border-l-info" @abrir="bandeja('atender', true)" />
					<CifraEstado
						etiqueta="Devueltas"
						:valor="datos.auditor.devueltas"
						nota="la DPGC pidió corregir"
						:borde="datos.auditor.devueltas ? 'border-l-relleno-aviso' : 'border-l-borde'"
						@abrir="bandeja('atender', true)"
					/>
					<CifraEstado
						etiqueta="Vencidas"
						:valor="datos.auditor.vencidas"
						:borde="datos.auditor.vencidas ? 'border-l-relleno-peligro' : 'border-l-borde'"
						:alerta="datos.auditor.vencidas > 0"
						@abrir="bandeja('atender', true)"
					/>
				</div>
				<Panel id="titulo-plazos" titulo="Próximos plazos" nota="sus auditorías sin terminar, la más urgente primero">
					<template #accion>
						<UButton color="neutral" variant="ghost" size="sm" label="Ver todas" @click="bandeja('todas', true)" />
					</template>
					<p v-if="!datos.auditor.plazos.length" class="m-0 text-sm text-tinta-suave">
						Sin auditorías pendientes. Cuando le asignen una, aparecerá aquí ordenada por plazo.
					</p>
					<ul v-else class="m-0 grid list-none gap-0 p-0">
						<li
							v-for="f in datos.auditor.plazos"
							:key="f.auditoria"
							class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-t border-borde py-2.5 first:border-t-0"
						>
							<div class="min-w-0">
								<p class="m-0 truncate text-sm font-semibold text-tinta">{{ f.procedimientos.join(", ") || f.titulo }}</p>
								<p class="m-0 truncate text-xs text-tinta-tenue">
									{{ f.programa }}<template v-if="f.modalidad"> · {{ f.modalidad }}</template><template v-if="f.sede_nombre"> · {{ f.sede_nombre }}</template><template v-if="f.periodo"> · {{ f.periodo }}</template>
								</p>
							</div>
							<div class="flex flex-wrap items-center justify-end gap-2">
								<span class="rounded-full px-2 py-0.5 text-xs font-semibold" :class="tonoPlazo(f.dias, datos.dias_aviso)">{{ plazoLargo(f.dias) }}</span>
								<EstadoAuditoria :estado="f.estado" :devuelta="f.devuelta" />
								<UButton size="sm" :variant="f.accion === 'Ver' ? 'outline' : 'solid'" :color="f.accion === 'Ver' ? 'neutral' : 'primary'" :label="f.accion" @click="abrir(f)" />
							</div>
						</li>
					</ul>
				</Panel>
			</div>

			<!-- Panel del responsable de calidad -->
			<div v-else-if="activo === 'calidad' && datos?.calidad" class="grid gap-4">
				<h2 class="m-0 font-display text-xl font-bold tracking-tight text-tinta">Panel de mi programa</h2>
				<Panel id="titulo-informes" titulo="Informes publicados" nota="informes de auditoría aprobados de su programa">
					<p v-if="!datos.calidad.informes.length" class="m-0 text-sm text-tinta-suave">
						Aún no hay informes publicados. Cuando la DPGC apruebe el informe de su programa, aparecerá aquí.
					</p>
					<ul v-else class="m-0 grid list-none gap-1 p-0">
						<li v-for="i in datos.calidad.informes" :key="i.informe">
							<button type="button" class="fila w-full rounded-control px-2 py-1.5 text-left text-sm text-tinta" @click="irAlDesk(enDesk.informe(i.informe))">
								<strong>{{ i.titulo }}</strong> · {{ i.estado }} <span class="text-tinta-tenue">({{ fechaCorta(i.fecha) }})</span>
							</button>
						</li>
					</ul>
				</Panel>
				<ResultadosAuditoria :resultados="datos.calidad.resultados" :umbrales="datos.umbrales" />
				<SeguimientoAuditoria :seguimiento="datos.calidad.seguimiento" @ver="irAlDesk(enDesk.hallazgos)" />
			</div>

			<div v-else-if="!datos" class="grid gap-3 sm:grid-cols-3 xl:grid-cols-6" aria-busy="true">
				<USkeleton v-for="i in 6" :key="i" class="h-24 rounded-panel" />
			</div>
		</template>
	</section>
</template>

<style scoped>
.fila,
.pestana {
	transition: background-color var(--duration-fast) var(--ease-out), color var(--duration-fast) var(--ease-out);
}
.fila:hover {
	background: var(--color-superficie-3);
}
.pestana:hover {
	color: var(--color-tinta);
}
</style>

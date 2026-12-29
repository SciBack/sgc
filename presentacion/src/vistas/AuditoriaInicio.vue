<script setup lang="ts">
// Inicio de Auditoría por perfil (1.20.0), como el sistema de auditoría de la DPGC: saludo
// y un panel por perfil (DPGC > Auditor > Responsable de calidad); el de la DPGC es el resumen interactivo (1.24.0). Solo lee; qué ve cada uno lo deciden sus permisos.
import { Danger, Notification, Refresh } from "reicon-vue"
import { computed, onMounted, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, enDesk, ErrorApi, type FilaBandeja, type Grupo, type InicioAuditoria, type Perfil } from "../api"
import { abrirAuditoria, abrirVista, fechaCorta, irAlDesk, plazoLargo, tonoPlazo, usarAltoEnPortada } from "../auditoria/comun"
import CifraEstado from "../componentes/CifraEstado.vue"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import Panel from "../componentes/Panel.vue"
import ResumenAuditoria from "../componentes/ResumenAuditoria.vue"
import ResultadosAuditoria from "../componentes/ResultadosAuditoria.vue"
import SeguimientoAuditoria from "../componentes/SeguimientoAuditoria.vue"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const datos = ref<InicioAuditoria | null>(null)
const error = ref<string | null>(null)
let pedido = 0

async function cargar() {
	const este = ++pedido
	error.value = null
	try {
		const r = await api.inicioAuditoria()
		if (este !== pedido) return
		datos.value = r
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el inicio de auditoría."
	}
}
onMounted(cargar)

const PANELES: Record<Perfil, string> = { dpgc: "DPGC", auditor: "Auditor", calidad: "Responsable de calidad" }
const elegido = ref<Perfil | null>(null)
const perfiles = computed(() => datos.value?.usuario.perfiles ?? [])
const activo = computed(() => elegido.value ?? perfiles.value[0] ?? null)

const hoy = computed(() => {
	const t = new Intl.DateTimeFormat("es-PE", { timeZone: "America/Lima", dateStyle: "full" }).format(new Date())
	return t.charAt(0).toUpperCase() + t.slice(1)
})
const primerNombre = computed(() => (datos.value?.usuario.nombre ?? "").split(" ")[0])

function bandeja(grupo: Grupo | "todas", mias = false) {
	const query: Record<string, string> = { grupo }
	if (mias) query.mias = "1"
	abrirVista(router, "bandeja", query, incrustado)
}
const abrir = (f: FilaBandeja) => abrirAuditoria(f.auditoria, f.accion, incrustado)
function verAuditoria(nombre: string, tipo?: string) {
	if (tipo === "Por confirmar") return abrirVista(router, "informes", { grupo: "aprobar" }, incrustado)
	abrirAuditoria(nombre, "Ver", incrustado)
}

const TONO_ALERTA = {
	"Por confirmar": "bg-relleno-aviso/25 text-aviso",
	Vencida: "bg-relleno-peligro/20 text-peligro",
	Devuelta: "bg-relleno-aviso/25 text-aviso",
	"Por vencer": "bg-relleno-aviso/25 text-aviso",
	Finalizada: "bg-info/15 text-info",
} as const
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-inicio" class="grid gap-6" :class="incrustado ? 'bg-superficie p-1' : ''">
		<header class="grid gap-4">
			<div>
				<h1 id="titulo-inicio" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta">
					Bienvenido(a){{ primerNombre ? `, ${primerNombre}` : "" }}
				</h1>
				<p class="m-0 mt-1 text-sm text-tinta-suave">{{ hoy }}</p>
			</div>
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

			<!-- Alertas: a la DPGC se las resume «Pide atención» -->
			<Panel v-if="activo !== 'dpgc'" id="titulo-alertas" titulo="Alertas" nota="plazos, devoluciones y auditorías que esperan verificación · desaparecen al atenderse">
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
							@click="verAuditoria(a.auditoria, a.tipo)"
						>
							<span class="justify-self-start rounded-full px-2 py-0.5 text-xs font-semibold" :class="TONO_ALERTA[a.tipo]">{{ a.tipo }}</span>
							<span class="min-w-0 truncate text-sm text-tinta">{{ a.texto }}</span>
						</button>
					</li>
				</ul>
			</Panel>

			<!-- Panel de la DPGC: el resumen del módulo (1.24.0) -->
			<ResumenAuditoria v-if="activo === 'dpgc' && datos?.dpgc" :inicio="datos" />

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
				<SeguimientoAuditoria :seguimiento="datos.calidad.seguimiento" @ver="abrirVista(router, 'seguimiento', {}, incrustado)" />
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

<script setup lang="ts">
// El resumen del módulo de Auditoría para la DPGC (1.24.0): el resultado, el avance del programa, lo que pide
// atención y dónde se falla, en una sola pantalla. Los gráficos se filtran entre sí: pulsar una facultad, un campus,
// un estado, un registro o un indicador recalcula todo lo demás; pulsarlo otra vez lo suelta. Lo que aún no tiene su
// informe aprobado se enseña igual, con su sello de preliminar.
import { ArrowDown2, ArrowRight, Clock, CloseCircle, Danger, Flag, NoteText, Paperclip, Refresh, TickCircle, Verify } from "reicon-vue"
import { type Component, computed, onBeforeUnmount, onMounted, ref, shallowRef } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, enDesk, ErrorApi, type AuditoriaFila, type EstadoAuditoria as Estado, type InicioAuditoria, type TableroAuditoria } from "../api"
import { irAlDesk, NOMBRE_ESTADO } from "../auditoria/comun"
import {
	agrupar, dondeSeFalla, type Dimension, distribucion, filtrar, type FiltrosResumen, indicadoresEnMeta, rotulo, total,
} from "../auditoria/resumen"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import { nivelDe } from "../graficos/opciones-auditoria"
import { barrasCumplimiento, barrasDeFallas, barrasDeIndicadores } from "../graficos/opciones-portada-auditoria"
import EstadoAuditoria from "./EstadoAuditoria.vue"
import Panel from "./Panel.vue"
import SeguimientoAuditoria from "./SeguimientoAuditoria.vue"

const props = defineProps<{ inicio: InicioAuditoria }>()
const router = useRouter()
const incrustado = Boolean(useRoute().meta.incrustado)

const datos = ref<TableroAuditoria | null>(null)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)
const ancho = ref(1200)
const medir = () => (ancho.value = window.innerWidth)
async function cargar() {
	error.value = null
	try {
		datos.value = await api.auditorias()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el resumen de auditoría."
	}
}
onMounted(() => {
	colores.value = leerColores()
	medir()
	window.addEventListener("resize", medir)
	cargar()
})
onBeforeUnmount(() => window.removeEventListener("resize", medir))
const estrecho = computed(() => ancho.value < 640)

// ------------------------------------------------------------------------------------------------- filtros cruzados
const f = ref<FiltrosResumen>({})
function alternar<K extends keyof FiltrosResumen>(clave: K, valor: FiltrosResumen[K]) {
	f.value = { ...f.value, [clave]: f.value[clave] === valor ? undefined : valor }
}
const todas = computed(() => datos.value?.auditorias ?? [])
const registros = computed(() => datos.value?.registros ?? [])
const filas = computed(() => filtrar(todas.value, f.value, registros.value))
const nombreProceso = (v?: string) => datos.value?.filtros.procesos.find((p) => p.value === v)?.label ?? v ?? ""
const chips = computed(() => {
	const x = f.value
	const r = registros.value.find((y) => y.codigo === x.registro)
	return (
		[
			["facultad", x.facultad],
			["sede", x.sede && `Campus ${x.sede}`],
			["programa", x.programa],
			["modalidad", x.modalidad],
			["estado", x.estado && NOMBRE_ESTADO[x.estado]],
			["registro", r && `${r.tipo === "Indicador" ? "Fuera de meta" : "Con falla"}: ${rotulo(r)}`],
		] as [keyof FiltrosResumen, string | undefined][]
	).filter(([, texto]) => texto)
})
const periodos = computed(() => [...new Set(todas.value.map((a) => a.periodo).filter(Boolean))].sort().reverse() as string[])
const procesos = computed(() => datos.value?.filtros.procesos ?? [])

// ------------------------------------------------------------------------------------------------- resultado general
const t = computed(() => total(filas.value))
const dist = computed(() => distribucion(filas.value, registros.value))
const nivel = computed(() => (datos.value ? nivelDe(t.value.cumplimiento, datos.value.umbrales) : null))
const PARTES = [
	{ clave: "conformes" as const, nombre: "Conforme", color: "bg-relleno-exito" },
	{ clave: "parciales" as const, nombre: "Parcial", color: "bg-relleno-aviso" },
	{ clave: "observaciones" as const, nombre: "Observación", color: "bg-info" },
	{ clave: "no_conformes" as const, nombre: "No conforme", color: "bg-relleno-peligro" },
]
const totalPuntos = computed(() => PARTES.reduce((s, p) => s + dist.value[p.clave], 0))
const RADIO = 52
const VUELTA = 2 * Math.PI * RADIO
const TONO_NIVEL = { Alto: "text-relleno-exito", Medio: "text-relleno-aviso", Bajo: "text-relleno-peligro" } as const
const sello = computed(() => {
	const { auditorias, oficiales } = t.value
	if (auditorias && oficiales === auditorias) return "Resultado oficial"
	return oficiales ? `${oficiales} de ${auditorias} con informe aprobado` : "Preliminar: ningún informe aprobado"
})

// ------------------------------------------------------------------------------------------------- avance del programa
const PASOS: { estado: Estado; nota: string }[] = [
	{ estado: "Planificada", nota: "sin iniciar" },
	{ estado: "En ejecucion", nota: "el auditor evalúa" },
	{ estado: "Ejecutada", nota: "por verificar" },
	{ estado: "Verificada", nota: "falta el informe" },
	{ estado: "Informe emitido", nota: "por aprobar o cerrar" },
	{ estado: "Cerrada", nota: "resultado oficial" },
]
const TONO_PASO: Record<string, string> = {
	Planificada: "bg-borde-fuerte",
	"En ejecucion": "bg-info",
	Ejecutada: "bg-relleno-aviso",
	Verificada: "bg-info",
	"Informe emitido": "bg-info",
	Cerrada: "bg-relleno-exito",
}
const pasos = computed(() => {
	const base = filtrar(todas.value, f.value, registros.value, "estado")
	return PASOS.map((p) => {
		const n = base.filter((a) => a.estado === p.estado).length
		return { ...p, n, parte: base.length ? (100 * n) / base.length : 0 }
	})
})

// ------------------------------------------------------------------------------------------------- lo que pide atención
interface Aviso { clave: string; n: number; texto: string; accion: string; icono: Component; tono: string; ir: () => void }
const irA = (vista: "verificacion" | "bandeja", query: Record<string, string>) =>
	router.push({ name: `auditoria-${vista}${incrustado ? "-portada" : ""}`, query })
const avisos = computed<Aviso[]>(() => {
	const fs = filas.value
	const n = (ok: (a: AuditoriaFila) => boolean) => fs.filter(ok).length
	const sumar = (k: "sin_hallazgo" | "sin_evidencia") => fs.reduce((s, a) => s + a[k], 0)
	const lista: Aviso[] = [
		{ clave: "vencidas", n: n((a) => a.vencida), texto: "auditorías vencidas sin terminar", accion: "Ver", icono: Danger, tono: "text-peligro", ir: () => irA("bandeja", { grupo: "atender" }) },
		{ clave: "devueltas", n: n((a) => a.devuelta), texto: "devueltas al auditor para corregir", accion: "Ver", icono: Refresh, tono: "text-aviso", ir: () => irA("verificacion", { grupo: "devueltas" }) },
		{ clave: "vencer", n: n((a) => ["Planificada", "En ejecucion"].includes(a.estado) && a.dias !== null && a.dias >= 0 && a.dias <= props.inicio.dias_aviso), texto: `vencen en ${props.inicio.dias_aviso} días o menos`, accion: "Ver", icono: Clock, tono: "text-aviso", ir: () => irA("bandeja", { grupo: "atender" }) },
		{ clave: "verificar", n: n((a) => a.estado === "Ejecutada"), texto: "auditorías esperan su verificación", accion: "Verificar", icono: Verify, tono: "text-aviso", ir: () => irA("verificacion", { grupo: "pendientes" }) },
		{ clave: "informe", n: n((a) => a.estado === "Verificada"), texto: "verificadas sin informe enviado", accion: "Ver", icono: NoteText, tono: "text-info", ir: () => irA("verificacion", { grupo: "verificadas" }) },
		{ clave: "hallazgo", n: sumar("sin_hallazgo"), texto: "no conformes o fuera de meta sin hallazgo", accion: "Hallazgos", icono: Flag, tono: "text-peligro", ir: () => irAlDesk(enDesk.hallazgos) },
		{ clave: "evidencia", n: sumar("sin_evidencia"), texto: "puntos cumplidos sin evidencia", accion: "Ver", icono: Paperclip, tono: "text-tinta-suave", ir: () => irA("bandeja", { grupo: "verificacion" }) },
	]
	return lista.filter((a) => a.n > 0).slice(0, 4)
})

// ------------------------------------------------------------------------------------------------- gráficos
const DIMENSIONES: { valor: Dimension; nombre: string }[] = [
	{ valor: "facultad", nombre: "Facultad" },
	{ valor: "sede", nombre: "Campus" },
	{ valor: "programa", nombre: "Programa" },
	{ valor: "modalidad", nombre: "Modalidad" },
]
// La modalidad es opcional en el programa: sin ninguna, no se ofrece agrupar por ella.
const dimensiones = computed(() => DIMENSIONES.filter((d) => d.valor !== "modalidad" || todas.value.some((a) => a.modalidad)))
const dimension = ref<Dimension>("facultad")
const LIMITE = 10
const grupos = computed(() => agrupar(filtrar(todas.value, f.value, registros.value, dimension.value), dimension.value))
const gruposVistos = computed(() => grupos.value.slice(0, LIMITE))
const fallas = computed(() => dondeSeFalla(filtrar(todas.value, f.value, registros.value, "registro"), registros.value))
const indicadores = computed(() => indicadoresEnMeta(filtrar(todas.value, f.value, registros.value, "registro"), registros.value))
const conColores = <T,>(hay: boolean, hacer: (c: Colores) => T) => (colores.value && hay ? hacer(colores.value) : null)
const gCumplimiento = computed(() =>
	conColores(gruposVistos.value.length > 0, (c) =>
		barrasCumplimiento(gruposVistos.value, datos.value!.umbrales, c, f.value[dimension.value], estrecho.value)),
)
const gFallas = computed(() => conColores(fallas.value.length > 0, (c) => barrasDeFallas(fallas.value, c, f.value.registro, estrecho.value)))
const gIndicadores = computed(() =>
	conColores(indicadores.value.length > 0, (c) => barrasDeIndicadores(indicadores.value, c, f.value.registro, estrecho.value)),
)
// En el móvil los nombres ocupan tres líneas: cada barra necesita más alto.
const alto = (n: number, fila = 2.35, extra = 1.6) => `${Math.max(7, n * (estrecho.value ? 3.6 : fila) + extra)}rem`
// Los dos primeros van lado a lado: la misma altura, la del que tiene más barras.
const altoPar = (n: number) => alto(ancho.value >= 1024 ? Math.max(gruposVistos.value.length, fallas.value.length) : n, 2.35, 2.4)

// ------------------------------------------------------------------------------------------------- auditorías
const VISIBLES = 8
const lista = computed(() =>
	[...filas.value].sort((a, b) => (a.cumplimiento ?? 101) - (b.cumplimiento ?? 101) || a.auditoria.localeCompare(b.auditoria)),
)
function abrir(a: AuditoriaFila) {
	const destino = `/sgc/auditoria/${encodeURIComponent(a.auditoria)}`
	if (incrustado) window.open(destino, "_blank", "noopener")
	else window.location.href = destino
}
const verificacion = computed(() =>
	[...(props.inicio.dpgc?.verificacion ?? [])].sort((a, b) => b.finalizadas - b.verificadas - (a.finalizadas - a.verificadas) || b.finalizadas - a.finalizadas),
)
const campus = (a: AuditoriaFila) => a.sede_nombre?.replace(/^Sede\s+/i, "") ?? ""
</script>

<template>
	<div v-if="error" role="alert" class="flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5">
		<Danger :size="22" class="text-peligro" aria-hidden="true" />
		<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
		<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar" />
	</div>
	<div v-else-if="!datos" class="grid gap-4" aria-busy="true">
		<USkeleton class="h-52 rounded-panel" />
		<USkeleton class="h-28 rounded-panel" />
		<div class="grid gap-4 lg:grid-cols-2"><USkeleton class="h-80 rounded-panel" /><USkeleton class="h-80 rounded-panel" /></div>
	</div>
	<div v-else class="grid gap-4">
		<!-- Filtros: los desplegables y lo que se eligió pulsando los gráficos -->
		<div class="flex flex-wrap items-center gap-2" role="search" aria-label="Filtrar el resumen">
			<USelect v-model="f.proceso" :items="procesos" placeholder="Todos los procesos" aria-label="Proceso" class="w-72 max-w-full">
				<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
			</USelect>
			<USelect v-if="periodos.length" v-model="f.periodo" :items="periodos" placeholder="Todos los periodos" aria-label="Periodo" class="w-44">
				<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
			</USelect>
			<button
				v-for="[clave, texto] in chips"
				:key="clave"
				type="button"
				class="chip inline-flex min-h-8 max-w-full items-center gap-1.5 rounded-full bg-tinta px-3 text-xs font-semibold text-superficie"
				:aria-label="`Quitar el filtro ${texto}`"
				@click="alternar(clave, f[clave])"
			>
				<span class="truncate">{{ texto }}</span><CloseCircle :size="14" aria-hidden="true" />
			</button>
			<UButton v-if="chips.length || f.proceso || f.periodo" color="neutral" variant="ghost" size="sm" label="Ver todo" @click="f = {}" />
			<span v-else class="text-xs text-tinta-tenue">Pulse un estado o una barra para filtrar todo el resumen.</span>
		</div>

		<!-- El resultado -->
		<section aria-labelledby="titulo-resultado" class="heroe grid items-center gap-x-10 gap-y-6 rounded-panel bg-tinta p-6 text-superficie md:grid-cols-[auto_minmax(0,1fr)] lg:grid-cols-[auto_minmax(0,1fr)_minmax(0,1.1fr)]">
			<div class="relative mx-auto size-40">
				<svg viewBox="0 0 120 120" class="size-full -rotate-90" aria-hidden="true">
					<circle cx="60" cy="60" :r="RADIO" fill="none" stroke="currentColor" stroke-width="11" class="opacity-15" />
					<circle
						cx="60" cy="60" :r="RADIO" fill="none" stroke="currentColor" stroke-width="11" stroke-linecap="round"
						:class="nivel ? TONO_NIVEL[nivel] : ''" class="anillo"
						:stroke-dasharray="VUELTA"
						:stroke-dashoffset="VUELTA * (1 - (t.cumplimiento ?? 0) / 100)"
					/>
				</svg>
				<div class="absolute inset-0 grid place-content-center text-center">
					<strong class="font-display text-3xl font-bold tabular-nums leading-none">{{ t.cumplimiento === null ? "—" : pct(t.cumplimiento) }}</strong>
					<span class="mt-1 text-xs opacity-75">cumplimiento</span>
				</div>
			</div>
			<div class="grid gap-4">
				<div>
					<span class="inline-flex rounded-full bg-superficie/15 px-2.5 py-0.5 text-xs font-semibold">{{ sello }}</span>
					<h2 id="titulo-resultado" class="m-0 mt-2 font-display text-2xl font-bold tracking-tight">
						{{ nivel ? `Cumplimiento ${nivel.toLowerCase()}` : "Aún sin resultados" }}
					</h2>
					<p class="m-0 text-sm opacity-75">{{ t.auditorias }} {{ t.auditorias === 1 ? "auditoría" : "auditorías" }}<template v-if="f.proceso"> · {{ nombreProceso(f.proceso) }}</template></p>
				</div>
				<dl class="m-0 flex flex-wrap gap-x-8 gap-y-3">
					<div><dt class="text-xs opacity-75">Puntos de los registros</dt><dd class="m-0 font-display text-xl font-bold tabular-nums">{{ cifra(t.puntos) }} de {{ cifra(t.posibles) }}</dd></div>
					<div><dt class="text-xs opacity-75">Indicadores en meta</dt><dd class="m-0 font-display text-xl font-bold tabular-nums">{{ t.indicadores_en_meta }} de {{ t.indicadores_con_dato }}</dd></div>
				</dl>
			</div>
			<div class="grid gap-3 md:col-span-2 lg:col-span-1">
				<p class="m-0 text-sm font-semibold">Cómo salieron los {{ totalPuntos }} registros evaluados</p>
				<div class="flex h-7 gap-0.5 overflow-hidden rounded-control" aria-hidden="true">
					<span
						v-for="p in PARTES.filter((x) => dist[x.clave])" :key="p.clave" class="parte block h-full" :class="p.color"
						:style="{ width: `${(100 * dist[p.clave]) / totalPuntos}%` }" :title="`${p.nombre}: ${dist[p.clave]}`"
					/>
				</div>
				<ul class="m-0 flex list-none flex-wrap gap-x-5 gap-y-1.5 p-0 text-sm">
					<li v-for="p in PARTES" :key="p.clave" class="inline-flex items-center gap-2">
						<span class="size-2.5 rounded-sm" :class="p.color" aria-hidden="true" /><span class="opacity-80">{{ p.nombre }}</span>
						<strong class="tabular-nums">{{ dist[p.clave] }}</strong>
					</li>
				</ul>
			</div>
		</section>

		<div class="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
			<Panel id="titulo-avance" titulo="Avance del programa" nota="en qué paso está cada auditoría">
				<ol class="m-0 grid list-none grid-cols-2 gap-2 p-0 sm:grid-cols-3">
					<li v-for="p in pasos" :key="p.estado">
						<button
							type="button" class="paso grid h-full w-full content-start gap-1 rounded-control border p-3 text-left"
							:class="f.estado === p.estado ? 'border-tinta bg-superficie-3' : 'border-borde bg-superficie'"
							:aria-pressed="f.estado === p.estado" :disabled="!p.n && f.estado !== p.estado"
							@click="alternar('estado', p.estado)"
						>
							<span class="text-xs font-semibold text-tinta-suave">{{ NOMBRE_ESTADO[p.estado] }}</span>
							<strong class="font-display text-2xl font-bold tabular-nums leading-tight" :class="p.n ? 'text-tinta' : 'text-tinta-tenue'">{{ p.n }}</strong>
							<span class="h-1.5 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
								<span class="parte block h-full rounded-full" :class="TONO_PASO[p.estado]" :style="{ width: `${p.parte}%` }" />
							</span>
							<span class="text-xs text-tinta-tenue">{{ p.nota }}</span>
						</button>
					</li>
				</ol>
			</Panel>
			<Panel id="titulo-atencion" titulo="Pide atención" nota="lo que frena el cierre, lo más urgente primero">
				<p v-if="!avisos.length" class="m-0 flex items-center gap-2 text-sm text-tinta-suave"><TickCircle :size="18" class="text-exito" aria-hidden="true" />Nada pendiente.</p>
				<ul v-else class="m-0 grid list-none gap-1 p-0">
					<li v-for="a in avisos" :key="a.clave">
						<button type="button" class="aviso grid w-full grid-cols-[auto_auto_minmax(0,1fr)_auto] items-center gap-3 rounded-control px-2 py-1.5 text-left" @click="a.ir()">
							<component :is="a.icono" :size="18" :class="a.tono" aria-hidden="true" />
							<strong class="min-w-9 text-right font-display text-lg font-bold tabular-nums text-tinta">{{ a.n }}</strong>
							<span class="text-sm text-tinta-suave">{{ a.texto }}</span>
							<span class="inline-flex items-center gap-1 text-xs font-semibold text-tinta">{{ a.accion }}<ArrowRight :size="14" aria-hidden="true" /></span>
						</button>
					</li>
				</ul>
			</Panel>
		</div>

		<div class="grid gap-4 lg:grid-cols-2">
			<Panel id="titulo-cumplimiento" titulo="Cumplimiento" nota="el más bajo primero; las líneas son los cortes medio y alto">
				<template #accion>
					<div role="group" aria-label="Agrupar por" class="flex rounded-control bg-superficie-3 p-0.5">
						<button
							v-for="d in dimensiones" :key="d.valor" type="button" class="opcion min-h-8 rounded-control px-3 text-xs font-semibold"
							:class="dimension === d.valor ? 'bg-superficie text-tinta shadow-sm' : 'text-tinta-suave'" :aria-pressed="dimension === d.valor"
							@click="dimension = d.valor"
						>{{ d.nombre }}</button>
					</div>
				</template>
				<Grafico
					v-if="gCumplimiento" :opciones="gCumplimiento" :alto="altoPar(gruposVistos.length)"
					:descripcion="`Cumplimiento por ${dimension}: ${gruposVistos.map((g) => `${g.nombre} ${pct(g.cumplimiento ?? 0)}`).join(', ')}`"
					@clic="(i) => gruposVistos[i] && alternar(dimension, gruposVistos[i].nombre)"
				/>
				<p v-else class="m-0 text-sm text-tinta-suave">Aún no hay auditorías evaluadas.</p>
				<p v-if="grupos.length > LIMITE" class="m-0 mt-2 text-xs text-tinta-tenue">Los {{ LIMITE }} más bajos de {{ grupos.length }}. El resto, en «Resultados por proceso».</p>
			</Panel>
			<Panel id="titulo-fallas" titulo="Dónde se falla" nota="en cuántas auditorías no se cumple cada registro">
				<Grafico
					v-if="gFallas" :opciones="gFallas" :alto="altoPar(fallas.length)"
					:descripcion="`Registros con más fallas: ${fallas.map((p) => `${p.nombre}, ${p.no_conformes} no conformes y ${p.observaciones} observaciones`).join('; ')}`"
					@clic="(i) => fallas[i] && alternar('registro', fallas[i].codigo)"
				/>
				<p v-else class="m-0 text-sm text-tinta-suave">Ningún registro con no conformidades ni observaciones.</p>
			</Panel>
			<Panel id="titulo-indicadores" titulo="Indicadores frente a su meta" nota="auditorías que alcanzan la meta, la proporción más baja primero">
				<Grafico
					v-if="gIndicadores" :opciones="gIndicadores" :alto="alto(indicadores.length, 2.2, 0.5)"
					:descripcion="`Auditorías en meta: ${indicadores.map((i) => `${i.nombre} ${i.en_meta} de ${i.con_dato}`).join('; ')}`"
					@clic="(i) => indicadores[i] && alternar('registro', indicadores[i].codigo)"
				/>
				<p v-else class="m-0 text-sm text-tinta-suave">Aún no hay indicadores con dato.</p>
			</Panel>
			<Panel id="titulo-verificacion" titulo="Verificación por auditor" nota="auditorías que finalizó y cuántas ya verificó la DPGC">
				<p v-if="!verificacion.length" class="m-0 text-sm text-tinta-suave">Aparece cuando los auditores finalicen sus auditorías.</p>
				<ul v-else class="m-0 grid list-none gap-3 p-0">
					<li v-for="u in verificacion.slice(0, 9)" :key="u.usuario" class="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_auto] items-center gap-3 text-sm">
						<span class="truncate text-tinta" :title="u.nombre">{{ u.nombre }}</span>
						<span class="flex h-2.5 gap-0.5 overflow-hidden rounded-full" :style="{ width: `${(100 * u.finalizadas) / Math.max(...verificacion.map((x) => x.finalizadas))}%` }" aria-hidden="true">
							<span class="bg-relleno-exito" :style="{ flex: u.verificadas }" /><span class="bg-borde-fuerte" :style="{ flex: u.finalizadas - u.verificadas }" />
						</span>
						<strong class="text-right tabular-nums text-tinta">{{ u.verificadas }} de {{ u.finalizadas }}</strong>
					</li>
				</ul>
			</Panel>
		</div>

		<SeguimientoAuditoria v-if="inicio.dpgc" :seguimiento="inicio.dpgc.seguimiento" @ver="irAlDesk(enDesk.hallazgos)" />

		<Panel id="titulo-lista" :titulo="`Auditorías (${lista.length})`" nota="el cumplimiento más bajo primero; cambia con los filtros">
			<template #accion>
				<UButton color="neutral" variant="outline" size="sm" label="Ver todas" @click="irA('bandeja', { grupo: 'todas' })" />
			</template>
			<div class="overflow-x-auto">
				<table class="w-full min-w-180 border-collapse text-sm">
					<thead class="text-left text-xs text-tinta-suave">
						<tr>
							<th scope="col" class="py-2 pr-4 font-semibold">Programa</th><th scope="col" class="py-2 pr-4 font-semibold">Campus</th>
							<th scope="col" class="py-2 pr-4 font-semibold">Auditor líder</th><th scope="col" class="py-2 pr-4 font-semibold">Estado</th>
							<th scope="col" class="w-56 py-2 pr-4 font-semibold">Cumplimiento</th><th scope="col" class="py-2 pr-4 text-right font-semibold">Indicadores</th><th scope="col"><span class="sr-only">Abrir</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="a in lista.slice(0, VISIBLES)" :key="a.auditoria" class="border-t border-borde">
							<th scope="row" class="max-w-88 py-2 pr-4 text-left font-semibold text-tinta">
								<span class="block truncate" :title="a.programa">{{ a.programa }}</span><span class="text-xs font-normal text-tinta-tenue">{{ a.auditoria }}</span>
							</th>
							<td class="py-2 pr-4 text-tinta-suave">{{ campus(a) || "—" }}</td>
							<td class="py-2 pr-4 text-tinta-suave">{{ a.lider ?? "Sin auditor" }}</td>
							<td class="py-2 pr-4"><EstadoAuditoria :estado="a.estado" :devuelta="a.devuelta" /></td>
							<td class="py-2 pr-4">
								<span v-if="a.cumplimiento === null" class="text-tinta-tenue">sin evaluar</span>
								<span v-else class="flex items-center gap-2">
									<span class="h-2 flex-1 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
										<span class="block h-full rounded-full" :class="{ Alto: 'bg-relleno-exito', Medio: 'bg-relleno-aviso', Bajo: 'bg-relleno-peligro' }[nivelDe(a.cumplimiento, datos.umbrales) ?? 'Alto']" :style="{ width: `${a.cumplimiento}%` }" />
									</span>
									<strong class="w-14 text-right tabular-nums text-tinta">{{ pct(a.cumplimiento) }}</strong>
								</span>
							</td>
							<td class="py-2 pr-4 text-right tabular-nums text-tinta">{{ a.indicadores_con_dato ? `${a.indicadores_en_meta} de ${a.indicadores_con_dato}` : "—" }}</td>
							<td class="py-2 text-right"><UButton color="neutral" variant="outline" size="sm" label="Ver" :aria-label="`Ver ${a.auditoria}`" @click="abrir(a)" /></td>
						</tr>
					</tbody>
				</table>
			</div>
			<p v-if="lista.length > VISIBLES" class="m-0 mt-3 text-xs text-tinta-tenue">Se ven {{ VISIBLES }} de {{ lista.length }}.</p>
			<p v-else-if="!lista.length" class="m-0 py-3 text-sm text-tinta-suave">Ninguna auditoría con estos filtros.</p>
		</Panel>
	</div>
</template>

<style scoped>
.paso, .aviso, .opcion, .chip {
	transition: background-color var(--duration-fast) var(--ease-out), border-color var(--duration-fast) var(--ease-out), transform 160ms var(--ease-out);
}
.paso:not(:disabled), .aviso, .opcion, .chip { cursor: pointer; }
.paso:not(:disabled):active, .aviso:active, .opcion:active, .chip:active { transform: scale(0.98); }
@media (hover: hover) {
	.paso:not(:disabled):hover { border-color: var(--color-borde-fuerte); background: var(--color-superficie-2); }
	.aviso:hover { background: var(--color-superficie-3); }
}
.anillo { transition: stroke-dashoffset 500ms var(--ease-out), color 200ms var(--ease-out); }
.parte { transition: width 300ms var(--ease-out); }
</style>

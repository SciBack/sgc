<script setup lang="ts">
// Programación de las auditorías (1.26.0), como la pantalla de la DPGC en su sistema: lo programado por periodo, con su
// auditor y su plazo; programar una o muchas a la vez, viendo antes qué se crea; y asignar o reasignar, cambiar las
// fechas y anular, con su motivo. Qué se puede hacer con cada fila lo decide el servidor (`acciones`).
import { Add, ArrowDown2, ArrowLeft2, Danger, Refresh, Search } from "reicon-vue"
import { computed, onMounted, reactive, ref, watch } from "vue"
import { useRoute } from "vue-router"
import {
	api,
	type AuditorDisponible,
	ErrorApi,
	type FilaProgramacion,
	type GrupoDeAlcance,
	type OpcionesProgramacion,
	type PedidoProgramacion,
	type Programacion,
	type VistaPrevia,
} from "../api"
import { fechaCorta, NOMBRE_ESTADO, plazoCorto, tonoPlazo, usarAltoEnPortada } from "../auditoria/comun"
import { faltaEnAlcance, pedidoDeAlcance, resumenDeAlcance } from "../auditoria/alcance"
import AlcanceAuditoria from "../componentes/AlcanceAuditoria.vue"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import ListaMarcable from "../componentes/ListaMarcable.vue"
import Paginas from "../componentes/Paginas.vue"
import PanelLateral from "../componentes/PanelLateral.vue"
import { segun, sinTildes } from "../texto"

const ruta = useRoute()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const datos = ref<Programacion | null>(null)
const error = ref<string | null>(null)
const aviso = ref<{ tono: "exito" | "peligro"; texto: string; lista?: string[] } | null>(null)
const ocupado = ref(false)

async function cargar() {
	error.value = null
	try {
		datos.value = await api.programacion()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la programación."
	}
}
onMounted(cargar)

// ---- Lo programado
const periodo = ref<string | undefined>()
const estado = ref<string | undefined>()
const texto = ref("")
const solo = ref<"sin_auditor" | "vencidas" | null>(null)
const pagina = ref(1)
const POR_PAGINA = 20
watch([periodo, estado, texto, solo], () => (pagina.value = 1))

const delPeriodo = computed(() => (datos.value?.auditorias ?? []).filter((f) => !periodo.value || f.periodo === periodo.value))
const sinAuditor = (f: FilaProgramacion) => !f.equipo.length && f.acciones.length > 0
const cuentas = computed(() => ({
	total: delPeriodo.value.filter((f) => f.estado !== "Anulada").length,
	sin_auditor: delPeriodo.value.filter(sinAuditor).length,
	vencidas: delPeriodo.value.filter((f) => f.vencida).length,
}))
const elegidas = computed(() => {
	const palabras = sinTildes(texto.value).split(/\s+/).filter(Boolean)
	return delPeriodo.value.filter((f) => {
		if (estado.value && f.estado !== estado.value) return false
		if (solo.value === "sin_auditor" && !sinAuditor(f)) return false
		if (solo.value === "vencidas" && !f.vencida) return false
		const donde = sinTildes([f.auditoria, f.programa, f.sede_nombre, f.lider, ...f.procedimientos].filter(Boolean).join(" "))
		return palabras.every((p) => donde.includes(p))
	})
})
const paginas = computed(() => Math.max(1, Math.ceil(elegidas.value.length / POR_PAGINA)))
const filas = computed(() => elegidas.value.slice((pagina.value - 1) * POR_PAGINA, pagina.value * POR_PAGINA))
const opcionesPeriodo = computed(() => (datos.value?.periodos ?? []).map((p) => ({ label: p, value: p })))
const opcionesEstado = computed(() =>
	(datos.value?.estados ?? []).map((e) => ({ label: NOMBRE_ESTADO[e.value as keyof typeof NOMBRE_ESTADO] ?? e.label, value: e.value })),
)
const hayFiltros = computed(() => Boolean(periodo.value || estado.value || texto.value || solo.value))
function limpiar() {
	periodo.value = estado.value = undefined
	texto.value = ""
	solo.value = null
}
const abierta = (f: FilaProgramacion) => f.estado === "Planificada" || f.estado === "En ejecucion"

// ---- Panel de una fila
type Panel =
	| { tipo: "auditor"; f: FilaProgramacion; auditor: string; motivo: string; lista: AuditorDisponible[] | null }
	| { tipo: "fechas"; f: FilaProgramacion; inicio: string; limite: string; motivo: string }
	| { tipo: "anular"; f: FilaProgramacion; motivo: string }
	| { tipo: "alcance"; f: FilaProgramacion; motivo: string; grupos: GrupoDeAlcance[] | null }
const panel = ref<Panel | null>(null)
const MINIMO = 10
const falla = ref<string | null>(null)

async function abrirAuditor(f: FilaProgramacion) {
	falla.value = null
	const p = reactive({ tipo: "auditor" as const, f, auditor: "", motivo: "", lista: null as AuditorDisponible[] | null })
	panel.value = p
	try {
		p.lista = await api.auditoresDisponibles(f.auditoria)
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudieron cargar los auditores."
	}
}
async function abrirAlcance(f: FilaProgramacion) {
	falla.value = null
	const p = reactive({ tipo: "alcance" as const, f, motivo: "", grupos: null as GrupoDeAlcance[] | null })
	panel.value = p
	try {
		p.grupos = await api.alcanceDe(f.auditoria)
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo cargar qué se evalúa."
	}
}
function abrir(p: Panel) {
	falla.value = null
	panel.value = p
}
const tituloPanel = computed(() => {
	const p = panel.value
	if (!p) return ""
	if (p.tipo === "auditor") return p.f.equipo.length ? "Reasignar el auditor" : "Asignar el auditor"
	if (p.tipo === "alcance") return "Qué se evalúa"
	return p.tipo === "fechas" ? "Cambiar las fechas" : "Anular la auditoría"
})
const exigeMotivo = computed(() => Boolean(panel.value && panel.value.tipo !== "alcance" && (panel.value.tipo !== "auditor" || panel.value.f.equipo.length)))
const puedeConfirmar = computed(() => {
	const p = panel.value
	if (!p) return false
	if (exigeMotivo.value && p.motivo.trim().length < MINIMO) return false
	if (p.tipo === "auditor") return Boolean(p.auditor)
	if (p.tipo === "alcance") return Boolean(p.grupos) && !faltaEnAlcance(p.grupos ?? [])
	if (p.tipo === "fechas") return Boolean(p.limite) && (!p.inicio || p.limite >= p.inicio)
	return true
})
async function confirmar() {
	const p = panel.value
	if (!p) return
	const n = p.f.auditoria
	ocupado.value = true
	falla.value = null
	try {
		if (p.tipo === "auditor") await api.asignarAuditor(n, p.auditor, p.motivo)
		else if (p.tipo === "fechas") await api.cambiarFechas(n, p.motivo, p.f.estado === "Planificada" ? p.inicio || null : null, p.limite)
		else if (p.tipo === "alcance") await api.cambiarAlcance(n, pedidoDeAlcance(p.grupos ?? [], true))
		else await api.anularAuditoria(n, p.motivo)
		const que = { auditor: "ya tiene a su auditor", fechas: "tiene fechas nuevas", anular: "quedó anulada", alcance: "ya evalúa lo que eligió" }[p.tipo]
		aviso.value = { tono: "exito", texto: `${n} ${que}.` }
		panel.value = null
		await cargar()
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo guardar el cambio."
	} finally {
		ocupado.value = false
	}
}

// ---- Programar
const nuevo = ref<{
	programa: string
	op: OpcionesProgramacion | null
	tipo: string | undefined
	macro: string | undefined
	procedimientos: string[]
	por: "programa" | "sede"
	programas_sede: string[]
	sedes: string[]
	auditores: string[]
	inicio: string
	limite: string
	extraordinaria: boolean
	motivo: string
	vista: VistaPrevia | null
} | null>(null)
// Qué se evalúa de cada procedimiento. Se pide al abrirlo: quien no lo toca programa con la ficha entera.
const alcances = ref<Record<string, GrupoDeAlcance>>({})
const abierto = ref<string | null>(null)
const llave = (codigo: string) => `${nuevo.value?.por}:${codigo}`
async function abrirPuntos(codigo: string) {
	const k = llave(codigo)
	abierto.value = abierto.value === k ? null : k
	if (!abierto.value || alcances.value[k]) return
	falla.value = null
	try {
		alcances.value[k] = await api.alcance(codigo, nuevo.value?.por ?? "programa")
	} catch (e) {
		abierto.value = null
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la ficha."
	}
}
const conLista = computed(() => (nuevo.value?.op?.procedimientos ?? []).filter((p) => p.lista && nuevo.value?.procedimientos.includes(p.value)))
const acotados = computed(() => conLista.value.map((p) => alcances.value[llave(p.value)]).filter((g): g is GrupoDeAlcance => Boolean(g)))
const cambiados = computed(() => acotados.value.filter((g) => Object.keys(pedidoDeAlcance([g])).length))

async function abrirNuevo() {
	alcances.value = {}
	abierto.value = null
	falla.value = null
	aviso.value = null
	const programas = datos.value?.programas ?? []
	const propuesto = programas.find((p) => p.periodo === periodo.value) ?? programas[0]
	nuevo.value = {
		programa: propuesto?.value ?? "",
		op: null,
		tipo: undefined,
		macro: undefined,
		procedimientos: [],
		por: "programa",
		programas_sede: [],
		sedes: [],
		auditores: [],
		inicio: "",
		limite: "",
		extraordinaria: false,
		motivo: "",
		vista: null,
	}
	if (propuesto) await cargarOpciones()
}
async function cargarOpciones() {
	const n = nuevo.value
	if (!n?.programa) return
	n.op = null
	falla.value = null
	const pedido = n.programa
	try {
		const op = await api.opcionesProgramacion(pedido)
		if (nuevo.value?.programa === pedido) nuevo.value.op = op
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudieron cargar las opciones."
	}
}
const opcionesPrograma = computed(() =>
	(datos.value?.programas ?? []).map((p) => ({ label: p.periodo ? `${p.label} · ${p.periodo}` : p.label, value: p.value })),
)
const unicos = (xs: (string | null)[]) => [...new Set(xs.filter(Boolean) as string[])].sort()
const tipos = computed(() => unicos((nuevo.value?.op?.procedimientos ?? []).map((p) => p.tipo)).map((t) => ({ label: t, value: t })))
const macros = computed(() => {
	const n = nuevo.value
	const m = new Map<string, string>()
	for (const p of n?.op?.procedimientos ?? [])
		if (p.macroproceso && (!n?.tipo || p.tipo === n.tipo)) m.set(p.macroproceso, p.macroproceso_nombre ?? p.macroproceso)
	return [...m].map(([value, label]) => ({ value, label: `${value} · ${label}` })).sort((a, b) => a.label.localeCompare(b.label))
})
const marcables = computed(() => {
	const n = nuevo.value
	const op = n?.op
	return {
		procedimientos: (op?.procedimientos ?? [])
			// Lo ya elegido sigue a la vista aunque el filtro cambie: así nadie programa algo que no ve.
			.filter((p) => n?.procedimientos.includes(p.value) || ((!n?.tipo || p.tipo === n.tipo) && (!n?.macro || p.macroproceso === n.macro)))
			.map((p) => ({
				valor: p.value,
				texto: `${p.codigo} · ${p.titulo}`,
				detalle: p.proceso ? `${p.proceso} · ${p.proceso_nombre ?? ""}` : null,
				aviso: p.lista ? null : "Sin ficha publicada ni plantilla: nacerá sin lista de verificación",
			})),
		programas: (op?.programas_sede ?? []).map((p) => ({
			valor: p.value,
			texto: p.sede_nombre ? `${p.label} · ${p.sede_nombre}` : p.label,
			detalle: [p.facultad_nombre, p.modalidad].filter(Boolean).join(" · ") || null,
		})),
		sedes: (op?.sedes ?? []).map((s) => ({ valor: s.value, texto: s.label })),
		auditores: (op?.auditores ?? []).map((a) => ({
			valor: a.usuario,
			texto: a.nombre,
			detalle: [`${a.total} ${segun(a.total, "auditoría", "auditorías")} en el periodo`, a.unidad].filter(Boolean).join(" · "),
			aviso: a.no_puede.some((x) => ambito.value.includes(x)) ? "No puede auditar su propia unidad: esas se darán a otro" : null,
		})),
	}
})
const ambito = computed(() => (nuevo.value?.por === "sede" ? nuevo.value.sedes : (nuevo.value?.programas_sede ?? [])))
const total = computed(() => (nuevo.value?.procedimientos.length ?? 0) * ambito.value.length)
const falta = computed(() => {
	const n = nuevo.value
	if (!n?.op) return "Elija el programa de auditoría."
	if (!n.procedimientos.length) return "Elija al menos un procedimiento."
	if (!ambito.value.length) return n.por === "sede" ? "Elija al menos una sede." : "Elija al menos un programa."
	if (n.op.programa.auditor_obligatorio && !n.auditores.length) return "El programa ya está aprobado: elija el auditor."
	if (!n.inicio || !n.limite) return "Indique la fecha de inicio y la fecha límite."
	if (n.limite < n.inicio) return "La fecha límite no puede ser anterior a la de inicio."
	const sinPuntos = faltaEnAlcance(acotados.value)
	if (sinPuntos) return sinPuntos
	if (n.extraordinaria && n.motivo.trim().length < MINIMO) return "Escriba el motivo de la auditoría extraordinaria."
	return null
})
const pedido = (): PedidoProgramacion => {
	const n = nuevo.value!
	return {
		programa_auditoria: n.programa,
		procedimientos: n.procedimientos,
		programas_sede: n.por === "programa" ? n.programas_sede : [],
		sedes: n.por === "sede" ? n.sedes : [],
		auditores: n.auditores,
		fecha_inicio: n.inicio || null,
		fecha_limite: n.limite || null,
		extraordinaria: n.extraordinaria ? 1 : 0,
		motivo_extraordinaria: n.extraordinaria ? n.motivo.trim() : null,
		alcance: pedidoDeAlcance(acotados.value),
	}
}
async function programar() {
	const n = nuevo.value
	if (!n) return
	ocupado.value = true
	falla.value = null
	try {
		if (!n.vista) {
			n.vista = await api.simularProgramacion(pedido())
			return
		}
		const r = await api.programar(pedido())
		aviso.value = {
			tono: r.creadas.length ? "exito" : "peligro",
			texto: r.creadas.length
				? `Se ${segun(r.creadas.length, "programó 1 auditoría", `programaron ${r.creadas.length} auditorías`)}.`
				: "No se programó ninguna auditoría.",
			lista: r.omitidas.map((o) => `${o.titulo}: ${o.motivo}`),
		}
		nuevo.value = null
		await cargar()
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo programar."
	} finally {
		ocupado.value = false
	}
}
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-programacion" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<div class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 id="titulo-programacion" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Programación</h1>
				<p class="m-0 text-sm text-tinta-suave">Qué se audita, quién lo audita y hasta cuándo.</p>
			</div>
			<UButton v-if="datos?.puede && datos.programas.length" label="Programar auditorías" @click="abrirNuevo">
				<template #leading><Add :size="18" aria-hidden="true" /></template>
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
			<USkeleton class="h-16 w-full" />
			<USkeleton class="h-64 w-full" />
		</div>

		<template v-else>
			<p v-if="datos.puede && !datos.programas.length" class="m-0 rounded-panel border border-borde bg-superficie p-4 text-sm text-tinta-suave">
				Para programar hace falta un programa de auditoría abierto. Se crea en
				<a href="/desk/programa-auditoria" target="_top" class="text-accion underline">Programas de auditoría</a>.
			</p>

			<div class="flex flex-wrap items-end gap-3">
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Buscar
					<span class="flex w-72 items-center gap-2 rounded-control border border-borde bg-superficie px-3 py-1.5">
						<Search :size="16" class="text-tinta-tenue" aria-hidden="true" />
						<input v-model="texto" type="search" placeholder="Programa, procedimiento, auditor…" class="min-w-0 flex-1 border-0 bg-transparent text-sm font-normal text-tinta outline-none" />
					</span>
				</label>
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Periodo
					<USelect v-model="periodo" :items="opcionesPeriodo" placeholder="Todos" class="w-36">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Estado
					<USelect v-model="estado" :items="opcionesEstado" placeholder="Todos" class="w-44">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<div class="flex flex-wrap items-center gap-2 pb-1 text-sm text-tinta-suave">
					<span class="tabular-nums">{{ cuentas.total }} {{ segun(cuentas.total, "programada", "programadas") }}</span>
					<button
						v-for="b in ([['sin_auditor', 'sin auditor'], ['vencidas', 'vencidas']] as const)"
						v-show="cuentas[b[0]] || solo === b[0]"
						:key="b[0]"
						type="button"
						class="rounded-full border px-2.5 py-0.5 text-xs font-semibold tabular-nums transition-colors duration-150"
						:class="solo === b[0] ? 'border-accion bg-accion text-tinta' : 'border-borde text-tinta hover:bg-superficie-3'"
						:aria-pressed="solo === b[0]"
						@click="solo = solo === b[0] ? null : b[0]"
					>
						{{ cuentas[b[0]] }} {{ b[0] === 'vencidas' ? segun(cuentas.vencidas, 'vencida', 'vencidas') : b[1] }}
					</button>
					<UButton v-if="hayFiltros" size="sm" color="neutral" variant="ghost" label="Limpiar" @click="limpiar" />
				</div>
			</div>

			<div
				v-if="aviso"
				role="status"
				class="rounded-panel border p-3 text-sm"
				:class="aviso.tono === 'exito' ? 'border-exito/40 bg-relleno-exito/10 text-exito' : 'border-peligro/40 bg-relleno-peligro/10 text-peligro'"
			>
				{{ aviso.texto }}
				<template v-if="aviso.lista?.length">
					<p class="m-0 mt-2 font-semibold text-tinta">No se crearon {{ aviso.lista.length }}:</p>
					<ul class="m-0 mt-1 grid gap-0.5 pl-5 text-tinta-suave">
						<li v-for="t in aviso.lista.slice(0, 10)" :key="t">{{ t }}</li>
						<li v-if="aviso.lista.length > 10">… y {{ aviso.lista.length - 10 }} más</li>
					</ul>
				</template>
			</div>

			<p v-if="!filas.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
				{{ datos.auditorias.length ? "Ninguna auditoría coincide con los filtros." : "Todavía no hay auditorías programadas." }}
			</p>
			<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
				<table class="w-full min-w-[900px] border-collapse text-sm">
					<thead>
						<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
							<th class="px-4 py-2 font-semibold">Programa y sede</th>
							<th class="px-4 py-2 font-semibold">Procedimiento</th>
							<th class="px-4 py-2 font-semibold">Auditor</th>
							<th class="px-4 py-2 font-semibold">Plazo</th>
							<th class="px-4 py-2 font-semibold">Estado</th>
							<th v-if="datos.puede" class="px-4 py-2"><span class="sr-only">Acciones</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="f in filas" :key="f.auditoria" class="border-b border-borde/60 align-top last:border-0">
							<td class="px-4 py-3">
								<span class="block font-medium text-tinta">{{ f.programa }}</span>
								<span class="text-xs text-tinta-tenue">{{ [f.sede_nombre, f.modalidad, f.periodo].filter(Boolean).join(" · ") }}</span>
								<span v-if="f.extraordinaria" class="ml-1 rounded-full bg-info/15 px-2 py-0.5 text-xs font-semibold text-info" :title="f.motivo_extraordinaria ?? ''">Extraordinaria</span>
							</td>
							<td class="px-4 py-3">
								<span v-for="p in f.procedimientos" :key="p" class="block font-mono text-xs text-tinta">{{ p }}</span>
								<span class="text-xs text-tinta-tenue">{{ f.auditoria }}</span>
							</td>
							<td class="px-4 py-3">
								<span v-if="f.lider" class="block text-tinta-suave">{{ f.lider }}</span>
								<span v-else class="text-aviso">Sin asignar</span>
								<span v-if="f.equipo.length > 1" class="text-xs text-tinta-tenue">y {{ f.equipo.length - 1 }} más</span>
							</td>
							<td class="whitespace-nowrap px-4 py-3">
								<span class="block text-tinta-suave">{{ f.fecha_inicio ? `${fechaCorta(f.fecha_inicio)} → ` : "hasta " }}{{ fechaCorta(f.fecha_limite) }}</span>
								<span v-if="abierta(f)" class="mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-semibold" :class="tonoPlazo(f.dias, datos.dias_aviso)">{{ plazoCorto(f.dias) }}</span>
							</td>
							<td class="px-4 py-3"><EstadoAuditoria :estado="f.estado" :devuelta="f.devuelta" /></td>
							<td v-if="datos.puede" class="px-4 py-3">
								<div class="flex flex-wrap justify-end gap-1">
									<UButton v-if="f.acciones.includes('asignar')" size="sm" label="Asignar" @click="abrirAuditor(f)" />
									<UButton v-if="f.acciones.includes('reasignar')" size="sm" color="neutral" variant="outline" label="Reasignar" @click="abrirAuditor(f)" />
									<UButton v-if="f.acciones.includes('alcance')" size="sm" color="neutral" variant="outline" label="Qué se evalúa" @click="abrirAlcance(f)" />
									<UButton
										v-if="f.acciones.includes('fechas')"
										size="sm"
										color="neutral"
										variant="ghost"
										label="Fechas"
										@click="abrir({ tipo: 'fechas', f, inicio: f.fecha_inicio ?? '', limite: f.fecha_limite ?? '', motivo: '' })"
									/>
									<UButton v-if="f.acciones.includes('anular')" size="sm" color="error" variant="ghost" label="Anular" @click="abrir({ tipo: 'anular', f, motivo: '' })" />
								</div>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<Paginas :pagina="pagina" :paginas="paginas" :total="elegidas.length" :por-pagina="POR_PAGINA" @ir="pagina = $event" />
		</template>

		<!-- Una fila: auditor, fechas o anulación -->
		<PanelLateral v-if="panel" :titulo="tituloPanel" :subtitulo="`${panel.f.auditoria} · ${panel.f.programa}`" :ancho="panel.tipo === 'alcance' ? 'amplio' : 'normal'" :retener="ocupado || panel.tipo === 'alcance'" @cerrar="panel = null">
			<template v-if="panel.tipo === 'auditor'">
				<p v-if="panel.f.equipo.length" class="m-0 text-sm text-tinta-suave">
					Ahora la tiene <strong class="text-tinta">{{ panel.f.lider }}</strong>. Sus listas de verificación pasan al nuevo auditor.
				</p>
				<fieldset class="m-0 grid gap-1 border-0 p-0">
					<legend class="mb-1 text-sm font-semibold">Nuevo auditor</legend>
					<p v-if="!panel.lista && !falla" class="m-0 text-sm text-tinta-tenue">Cargando los auditores…</p>
					<p v-else-if="panel.lista && !panel.lista.length" class="m-0 text-sm text-tinta-suave">No hay otro auditor disponible.</p>
					<div v-else-if="panel.lista" class="grid max-h-80 gap-0.5 overflow-auto rounded-control border border-borde p-1">
						<label
							v-for="a in panel.lista"
							:key="a.usuario"
							class="flex items-start gap-2 rounded-control px-2 py-1.5 text-sm"
							:class="a.impedimento ? 'text-tinta-tenue' : 'cursor-pointer hover:bg-superficie-2'"
						>
							<input v-model="panel.auditor" type="radio" name="auditor" :value="a.usuario" :disabled="Boolean(a.impedimento)" class="mt-1" />
							<span>
								<span class="block">{{ a.nombre }}</span>
								<span class="block text-xs text-tinta-tenue">
									{{ a.total }} {{ segun(a.total, "auditoría", "auditorías") }} en el periodo{{ a.unidad ? ` · ${a.unidad}` : "" }}
								</span>
								<span v-if="a.impedimento" class="block text-xs text-aviso">{{ a.impedimento }}</span>
							</span>
						</label>
					</div>
				</fieldset>
			</template>

			<template v-else-if="panel.tipo === 'fechas'">
				<div class="flex flex-wrap gap-4">
					<label v-if="panel.f.estado === 'Planificada'" class="grid gap-1 text-sm">
						<span class="font-semibold">Fecha de inicio</span>
						<input v-model="panel.inicio" type="date" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Fecha límite</span>
						<input v-model="panel.limite" type="date" :min="panel.inicio || undefined" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</div>
				<p class="m-0 text-sm text-tinta-suave">Una auditoría vencida no se bloquea: ampliar la fecha límite la devuelve a su plazo.</p>
			</template>

			<template v-else-if="panel.tipo === 'alcance'">
				<div v-if="!panel.grupos && !falla" aria-busy="true"><USkeleton class="h-64 w-full" /></div>
				<template v-for="(g, i) in panel.grupos ?? []" :key="g.id">
					<p v-if="(panel.grupos ?? []).length > 1" class="m-0 text-sm font-semibold text-tinta">{{ g.titulo }}</p>
					<AlcanceAuditoria v-model="panel.grupos![i]!" />
				</template>
			</template>

			<p v-else class="m-0 text-sm text-tinta-suave">
				La auditoría deja de contar en el programa y en los resultados. No se borra: queda como anulada, con su motivo.
			</p>

			<label v-if="panel.tipo !== 'alcance'" class="grid gap-1 text-sm">
				<span class="font-semibold">Motivo <span class="font-normal text-tinta-tenue">{{ exigeMotivo ? "(mínimo 10 caracteres)" : "(opcional)" }}</span></span>
				<textarea v-model="panel.motivo" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
			</label>
			<p v-if="falla" role="alert" class="m-0 text-sm text-peligro">{{ falla }}</p>

			<template #pie>
				<UButton color="neutral" variant="ghost" label="Cancelar" @click="panel = null" />
				<UButton
					:color="panel.tipo === 'anular' ? 'error' : 'primary'"
					:label="panel.tipo === 'alcance' ? 'Guardar' : panel.tipo === 'anular' ? 'Anular la auditoría' : panel.tipo === 'fechas' ? 'Guardar las fechas' : panel.f.equipo.length ? 'Reasignar' : 'Asignar'"
					:loading="ocupado"
					:disabled="!puedeConfirmar"
					@click="confirmar"
				/>
			</template>
		</PanelLateral>

		<!-- Programar una o muchas -->
		<PanelLateral
			v-if="nuevo"
			:titulo="nuevo.vista ? 'Revise antes de crear' : 'Programar auditorías'"
			:subtitulo="nuevo.vista ? undefined : 'Se crea una auditoría por cada procedimiento y cada programa o sede que elija.'"
			ancho="amplio"
			:retener="ocupado || total > 0"
			@cerrar="nuevo = null"
		>
			<template v-if="!nuevo.vista">
				<label class="grid gap-1 text-sm">
					<span class="font-semibold">Programa de auditoría</span>
					<USelect v-model="nuevo.programa" :items="opcionesPrograma" @update:model-value="cargarOpciones">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<div v-if="!nuevo.op && !falla" class="grid gap-3" aria-busy="true">
					<USkeleton class="h-40 w-full" />
					<USkeleton class="h-40 w-full" />
				</div>
				<template v-if="nuevo.op">
					<div class="grid gap-2">
						<div class="flex flex-wrap gap-3">
							<USelect v-model="nuevo.tipo" :items="tipos" placeholder="Todos los tipos de proceso" class="w-56" aria-label="Tipo de proceso" @update:model-value="nuevo.macro = undefined">
								<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
							</USelect>
							<USelect v-model="nuevo.macro" :items="macros" placeholder="Todos los macroprocesos" class="w-72" aria-label="Macroproceso">
								<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
							</USelect>
							<UButton v-if="nuevo.tipo || nuevo.macro" size="sm" color="neutral" variant="ghost" label="Ver todos" @click="nuevo.tipo = nuevo.macro = undefined" />
						</div>
						<ListaMarcable v-model="nuevo.procedimientos" titulo="Procedimientos" buscar="Buscar por código o nombre" :opciones="marcables.procedimientos" />
					</div>

					<div v-if="conLista.length" class="grid gap-2">
						<p class="m-0 text-sm font-semibold text-tinta">Qué se evalúa <span class="font-normal text-tinta-tenue">solo en estas auditorías; si no lo cambia, toda la ficha</span></p>
						<div v-for="p in conLista" :key="llave(p.value)" class="rounded-control border border-borde">
							<button type="button" class="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-superficie-2" :aria-expanded="abierto === llave(p.value)" @click="abrirPuntos(p.value)">
								<span class="min-w-0">
									<span class="block truncate text-tinta">{{ p.codigo }} · {{ p.titulo }}</span>
									<span v-if="abierto !== llave(p.value)" class="block text-xs text-tinta-suave">{{ alcances[llave(p.value)] ? resumenDeAlcance(alcances[llave(p.value)]!) : p.lista === "plantilla" ? "Toda la plantilla" : "Toda la ficha" }}</span>
								</span>
								<span class="flex shrink-0 items-center gap-1 text-xs font-semibold text-accion-texto">
									{{ abierto === llave(p.value) ? "Listo" : "Elegir" }}
									<ArrowDown2 :size="16" aria-hidden="true" class="transition-transform duration-150" :class="abierto === llave(p.value) ? 'rotate-180' : ''" />
								</span>
							</button>
							<div v-if="abierto === llave(p.value)" class="border-t border-borde p-3">
								<AlcanceAuditoria v-if="alcances[llave(p.value)]" v-model="alcances[llave(p.value)]!" />
								<USkeleton v-else class="h-40 w-full" />
							</div>
						</div>
					</div>

					<div class="grid gap-2">
						<div class="flex gap-1" role="group" aria-label="Qué se audita">
							<button
								v-for="m in ([['programa', 'Por programa'], ['sede', 'Por sede']] as const)"
								:key="m[0]"
								type="button"
								class="rounded-control border px-3 py-1.5 text-sm font-semibold transition-colors duration-150"
								:class="nuevo.por === m[0] ? 'border-accion bg-accion text-tinta' : 'border-borde text-tinta-suave hover:bg-superficie-3'"
								:aria-pressed="nuevo.por === m[0]"
								@click="nuevo.por = m[0]"
							>
								{{ m[1] }}
							</button>
						</div>
						<ListaMarcable v-if="nuevo.por === 'programa'" v-model="nuevo.programas_sede" titulo="Programas y sedes" buscar="Buscar programa, facultad o sede" :opciones="marcables.programas" />
						<ListaMarcable v-else v-model="nuevo.sedes" titulo="Sedes" buscar="Buscar sede" :opciones="marcables.sedes" />
					</div>

					<ListaMarcable
						v-model="nuevo.auditores"
						titulo="Auditores"
						buscar="Buscar auditor"
						:ayuda="nuevo.op.programa.auditor_obligatorio ? 'Con más de uno, se reparten: siempre al que menos tiene.' : 'Con más de uno, se reparten: siempre al que menos tiene. También puede asignarlos después.'"
						:opciones="marcables.auditores"
					/>

					<div class="flex flex-wrap gap-4">
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Fecha de inicio</span>
							<input v-model="nuevo.inicio" type="date" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Fecha límite</span>
							<input v-model="nuevo.limite" type="date" :min="nuevo.inicio || undefined" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<p v-if="nuevo.op.periodo" class="m-0 self-end pb-2 text-xs text-tinta-tenue">
							Periodo {{ nuevo.op.programa.periodo }}: {{ fechaCorta(nuevo.op.periodo.desde) }} al {{ fechaCorta(nuevo.op.periodo.hasta) }}
						</p>
					</div>

					<div class="grid gap-2">
						<label class="flex items-start gap-2 text-sm text-tinta">
							<input v-model="nuevo.extraordinaria" type="checkbox" class="mt-1" />
							<span>Extraordinaria <span class="block text-xs text-tinta-suave">Fuera del plan: puede repetir algo que ya está programado.</span></span>
						</label>
						<label v-if="nuevo.extraordinaria" class="grid gap-1 text-sm">
							<span class="font-semibold">Motivo <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
							<textarea v-model="nuevo.motivo" rows="2" class="rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
					</div>
				</template>
			</template>

			<template v-else>
				<p class="m-0 text-sm text-tinta">
					{{ segun(nuevo.vista.nuevas, "Se creará 1 auditoría", `Se crearán ${nuevo.vista.nuevas} auditorías`, "No hay ninguna auditoría nueva que crear") }},
					del {{ fechaCorta(nuevo.inicio) }} al {{ fechaCorta(nuevo.limite) }}{{ nuevo.vista.filas.length > nuevo.vista.nuevas ? `. ${nuevo.vista.filas.length - nuevo.vista.nuevas} no se crearán` : "" }}.
				</p>
				<p v-for="g in cambiados" :key="g.id" class="m-0 rounded-control bg-superficie-2 px-3 py-2 text-sm text-tinta">{{ g.titulo }}: {{ resumenDeAlcance(g) }}.</p>
				<p v-for="a in nuevo.vista.avisos" :key="a" class="m-0 rounded-control bg-relleno-aviso/15 px-3 py-2 text-sm text-aviso">{{ a }}</p>
				<p v-if="nuevo.vista.sin_ficha.length" class="m-0 rounded-control bg-relleno-aviso/15 px-3 py-2 text-sm text-aviso">
					Nacerán sin lista de verificación (su ficha no está publicada): {{ nuevo.vista.sin_ficha.join(", ") }}.
				</p>
				<div class="overflow-x-auto rounded-control border border-borde">
					<table class="w-full border-collapse text-sm">
						<thead>
							<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
								<th class="px-3 py-2 font-semibold">Auditoría</th>
								<th class="px-3 py-2 font-semibold">Auditor</th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="f in nuevo.vista.filas" :key="f.titulo + f.ambito" class="border-b border-borde/60 align-top last:border-0">
								<td class="px-3 py-2" :class="f.ya || f.error ? 'text-tinta-tenue' : 'text-tinta'">
									{{ f.titulo }}
									<span v-if="f.ya" class="block text-xs">Ya está programada en {{ f.ya }}: no se repite</span>
									<span v-if="f.error" class="block text-xs text-peligro">{{ f.error }}</span>
								</td>
								<td class="px-3 py-2 text-tinta-suave">{{ f.ya || f.error ? "—" : (f.auditor_nombre ?? "Sin asignar") }}</td>
							</tr>
						</tbody>
					</table>
				</div>
			</template>
			<p v-if="falla" role="alert" class="m-0 text-sm text-peligro">{{ falla }}</p>

			<template #pie>
				<p v-if="!nuevo.vista" class="m-0 mr-auto self-center text-sm text-tinta-suave" aria-live="polite">
					{{ falta ?? `${total} ${segun(total, "auditoría", "auditorías")}` }}
				</p>
				<UButton v-if="nuevo.vista" class="mr-auto" color="neutral" variant="ghost" label="Volver a editar" :disabled="ocupado" @click="nuevo.vista = null">
					<template #leading><ArrowLeft2 :size="16" aria-hidden="true" /></template>
				</UButton>
				<UButton color="neutral" variant="ghost" label="Cancelar" :disabled="ocupado" @click="nuevo = null" />
				<UButton
					:label="nuevo.vista ? segun(nuevo.vista.nuevas, 'Crear 1 auditoría', `Crear ${nuevo.vista.nuevas} auditorías`, 'Nada que crear') : 'Ver qué se crea'"
					:loading="ocupado"
					:disabled="nuevo.vista ? !nuevo.vista.nuevas : Boolean(falta)"
					@click="programar"
				/>
			</template>
		</PanelLateral>
	</section>
</template>

<script setup lang="ts">
// Verificación y cierre (1.22.0), como la pantalla de la DPGC en su sistema de auditoría: tres pasos (verificar,
// aprobar el informe, cerrar), pestañas Pendientes de verificación / Verificadas / Devueltas / Cerradas, una acción
// principal por fila y un panel lateral para verificar (los cinco puntos), devolver (motivo y puntos a corregir),
// revisar el informe y reabrir. Lo que cada fila ofrece lo decide el flujo del servidor (`acciones`).
// 1.28.0: con el informe directo (`directo`) la DPGC revisa, cierra y genera el informe en un solo panel, y el auditor
// lo confirma; si la auditó ella misma, queda oficial en el acto.
import { ArrowDown2, Danger, Lock, Refresh, TickCircle } from "reicon-vue"
import { computed, onMounted, reactive, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { api, type Ejecucion, ErrorApi, type FilaVerificacion, type GrupoVerificacion, type Verificacion } from "../api"
import { abrirVista, consultaDeVista, fechaCorta, usarAltoEnPortada } from "../auditoria/comun"
import EstadoAuditoria from "../componentes/EstadoAuditoria.vue"
import PanelLateral from "../componentes/PanelLateral.vue"

const ruta = useRoute()
const router = useRouter()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const PESTANAS: { valor: GrupoVerificacion; nombre: string }[] = [
	{ valor: "pendientes", nombre: "Pendientes de verificación" },
	{ valor: "verificadas", nombre: "Verificadas" },
	{ valor: "devueltas", nombre: "Devueltas" },
	{ valor: "cerradas", nombre: "Cerradas" },
]
const PASOS_DIRECTO = [
	{ n: 1, titulo: "Revisar y cerrar", texto: "Revise la auditoría finalizada y ciérrela: su informe se genera solo. O devuélvala al auditor." },
	{ n: 2, titulo: "El auditor confirma", texto: "Confirma que son sus evidencias y sus resultados, o deja una observación. Lo que auditó usted no pasa por aquí." },
	{ n: 3, titulo: "Informe oficial", texto: "Con la confirmación, el informe y el resultado de la auditoría quedan oficiales." },
]
const PASOS = [
	{ n: 1, titulo: "Verificar", texto: "Revise cada auditoría finalizada con los cinco puntos, o devuélvala al auditor." },
	{ n: 2, titulo: "Aprobar el informe", texto: "El auditor envía el informe de su auditoría verificada; apruébelo o devuélvalo." },
	{ n: 3, titulo: "Cerrar", texto: "Con el informe aprobado, cierre la auditoría: su resultado pasa a ser oficial." },
]
const PASO_DIRECTO: Record<string, string> = {
	esperando_informe: "Falta cerrarla y generar el informe",
	informe_devuelto: "Informe por corregir",
	aprobar_informe: "El auditor envió su informe",
}
const textoPaso = (f: FilaVerificacion) => {
	if (f.paso === "por_confirmar") return f.por_confirmar ? `Espera la confirmación de ${f.por_confirmar}` : "Espera la confirmación del auditor"
	return (datos.value?.directo && PASO_DIRECTO[f.paso ?? ""]) || PASO[f.paso ?? ""]
}
const PASO: Record<string, string> = {
	esperando_informe: "Esperando el informe del auditor",
	informe_devuelto: "Informe devuelto al auditor",
	aprobar_informe: "Informe por aprobar",
	cerrar: "Informe aprobado · lista para cerrar",
}

const valida = (g: unknown): g is GrupoVerificacion => PESTANAS.some((p) => p.valor === g)
const consulta = consultaDeVista(ruta, "verificacion")
const pestana = ref<GrupoVerificacion>(valida(consulta.grupo) ? consulta.grupo : "pendientes")
const periodo = ref<string | undefined>()
const datos = ref<Verificacion | null>(null)
const error = ref<string | null>(null)
const aviso = ref<{ tono: "exito" | "peligro"; texto: string } | null>(null)
const ocupado = ref(false)

async function cargar() {
	error.value = null
	try {
		datos.value = await api.verificacion()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar la verificación."
	}
}
onMounted(cargar)

const todas = computed(() => (datos.value?.auditorias ?? []).filter((f) => !periodo.value || f.periodo === periodo.value))
const cuenta = (g: GrupoVerificacion) => todas.value.filter((f) => f.grupo === g).length
const filas = computed(() => todas.value.filter((f) => f.grupo === pestana.value))

// ---- Panel lateral
type Panel =
	| { tipo: "verificar"; f: FilaVerificacion; marcados: string[]; comentario: string }
	| { tipo: "devolver"; f: FilaVerificacion; motivo: string; puntos: string[]; plazo: string; ejecucion: Ejecucion | null }
	| { tipo: "informe"; f: FilaVerificacion; observaciones: string; devolviendo: boolean }
	| { tipo: "cerrar"; f: FilaVerificacion }
	| { tipo: "directo"; f: FilaVerificacion; marcados: string[]; comentario: string; hallazgos: boolean }
	| { tipo: "oficial"; f: FilaVerificacion; motivo: string }
	| { tipo: "reabrir"; f: FilaVerificacion; motivo: string }
const panel = ref<Panel | null>(null)
const TITULO: Record<Panel["tipo"], string> = {
	verificar: "Verificar auditoría",
	devolver: "Devolver para corrección",
	informe: "Informe de auditoría",
	cerrar: "Cerrar auditoría",
	directo: "Cerrar y generar el informe",
	oficial: "Hacer oficial sin la confirmación",
	reabrir: "Reapertura excepcional",
}
async function abrirDevolver(f: FilaVerificacion) {
	const p = reactive({ tipo: "devolver" as const, f, motivo: "", puntos: [] as string[], plazo: "", ejecucion: null as Ejecucion | null })
	panel.value = p
	try {
		p.ejecucion = await api.ejecucion(f.auditoria)
	} catch {
		/* sin la lista, se devuelve igual con el motivo */
	}
}
const revisa = (f: FilaVerificacion) => f.estado === "Ejecutada" && !f.propia
const irAInformes = (grupo: string) => abrirVista(router, "informes", { grupo }, incrustado)
const etiquetaPunto = (campo: string) => datos.value?.puntos.find((p) => p.campo === campo)?.etiqueta ?? campo

async function ejecutar<T>(fn: () => Promise<T>, texto: string | ((r: T) => string)) {
	ocupado.value = true
	aviso.value = null
	try {
		const r = await fn()
		aviso.value = { tono: "exito", texto: typeof texto === "string" ? texto : texto(r) }
		panel.value = null
		await cargar()
	} catch (e) {
		aviso.value = { tono: "peligro", texto: e instanceof ErrorApi ? e.message : "No se pudo completar la acción." }
	} finally {
		ocupado.value = false
	}
}
function confirmarPanel() {
	const p = panel.value
	if (!p) return
	const n = p.f.auditoria
	if (p.tipo === "verificar") return ejecutar(() => api.verificar(n, p.marcados, p.comentario), `${n} verificada.`)
	if (p.tipo === "devolver")
		return ejecutar(() => api.devolver(n, p.motivo, p.puntos, p.plazo || null), `${n} devuelta al auditor.`)
	if (p.tipo === "directo")
		return ejecutar(
			() => api.cerrarDirecto(n, p.marcados, p.comentario, p.hallazgos),
			(r) => (r.confirma ? `Informe ${r.informe} generado. ${r.confirma} tiene que confirmarlo.` : `${n} cerrada: el informe ${r.informe} es oficial.`),
		)
	if (p.tipo === "oficial" && p.f.informe) {
		const inf = p.f.informe.nombre
		return ejecutar(() => api.hacerOficial(inf, p.motivo), `Informe ${inf} oficial y ${n} cerrada.`)
	}
	if (p.tipo === "cerrar") return ejecutar(() => api.cerrar(n), `${n} cerrada: su resultado es oficial.`)
	if (p.tipo === "reabrir") return ejecutar(() => api.reabrir(n, p.motivo), `${n} reabierta.`)
	if (p.tipo === "informe" && p.f.informe) {
		const inf = p.f.informe.nombre
		return p.devolviendo
			? ejecutar(() => api.devolverInforme(inf, p.observaciones), `Informe ${inf} devuelto al auditor.`)
			: ejecutar(() => api.aprobarInforme(inf), `Informe ${inf} aprobado.`)
	}
}
const puedeConfirmar = computed(() => {
	const p = panel.value
	if (!p) return false
	if (p.tipo === "verificar") return p.marcados.length === (datos.value?.puntos.length ?? 5)
	if (p.tipo === "directo") return !revisa(p.f) || p.marcados.length === (datos.value?.puntos.length ?? 5)
	if (p.tipo === "devolver" || p.tipo === "oficial") return p.motivo.trim().length >= 10
	if (p.tipo === "reabrir") return p.motivo.trim().length >= 10
	if (p.tipo === "informe") return !p.devolviendo || p.observaciones.trim().length > 0
	return true
})

function revisar(f: FilaVerificacion) {
	const r = `/sgc/auditoria/${encodeURIComponent(f.auditoria)}`
	if (incrustado) window.open(r, "_blank", "noopener")
	else window.location.href = r
}
const opcionesPeriodo = computed(() => (datos.value?.periodos ?? []).map((p) => ({ label: p, value: p })))
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-verificacion" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<div>
			<h1 id="titulo-verificacion" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Verificación y cierre</h1>
			<p class="m-0 text-sm text-tinta-suave">Verifique, devuelva y cierre las auditorías finalizadas.</p>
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
			<USkeleton class="h-40 w-full" />
		</div>

		<template v-else>
			<p v-if="!datos.dpgc" class="m-0 rounded-panel border border-borde bg-superficie p-4 text-sm text-tinta-suave">
				La verificación y el cierre son de la DPGC: aquí ve el estado de sus auditorías{{ datos.directo ? " y los informes que esperan su confirmación" : ", sin acciones" }}.
			</p>

			<ol class="m-0 grid list-none gap-3 p-0 md:grid-cols-3">
				<li v-for="p in datos.directo ? PASOS_DIRECTO : PASOS" :key="p.n" class="rounded-panel border border-borde bg-superficie p-4">
					<div class="mb-1 flex items-center gap-2">
						<span class="grid size-6 shrink-0 place-items-center rounded-full bg-accion text-xs font-bold text-tinta" aria-hidden="true">{{ p.n }}</span>
						<span class="font-bold text-tinta">{{ p.titulo }}</span>
					</div>
					<p class="m-0 text-sm text-tinta-suave">{{ p.texto }}</p>
				</li>
			</ol>

			<div class="flex flex-wrap items-end gap-3">
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Periodo
					<USelect v-model="periodo" :items="opcionesPeriodo" placeholder="Todos" class="w-40">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<UButton v-if="periodo" color="neutral" variant="ghost" label="Todos los periodos" @click="periodo = undefined" />
			</div>

			<div
				v-if="aviso"
				role="status"
				class="rounded-panel border p-3 text-sm"
				:class="aviso.tono === 'exito' ? 'border-exito/40 bg-relleno-exito/10 text-exito' : 'border-peligro/40 bg-relleno-peligro/10 text-peligro'"
			>
				{{ aviso.texto }}
			</div>

			<nav class="flex flex-wrap gap-1 border-b border-borde" aria-label="Grupos de auditorías">
				<button
					v-for="t in PESTANAS"
					:key="t.valor"
					type="button"
					class="-mb-px inline-flex items-center gap-2 border-b-2 px-3 py-2 text-sm font-semibold transition-colors duration-150"
					:class="pestana === t.valor ? 'border-accion text-accion' : 'border-transparent text-tinta-suave hover:text-tinta'"
					:aria-current="pestana === t.valor ? 'page' : undefined"
					@click="pestana = t.valor"
				>
					{{ t.nombre }}
					<span class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs text-tinta-suave">{{ cuenta(t.valor) }}</span>
				</button>
			</nav>

			<p v-if="!filas.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
				No hay auditorías en este grupo{{ periodo ? " para el periodo elegido" : "" }}.
			</p>
			<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
				<table class="w-full min-w-[820px] border-collapse text-sm">
					<thead>
						<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
							<th class="px-4 py-2 font-semibold">Programa y sede</th>
							<th class="px-4 py-2 font-semibold">Procedimiento</th>
							<th class="px-4 py-2 font-semibold">Auditor</th>
							<th class="px-4 py-2 font-semibold">Fecha límite</th>
							<th class="px-4 py-2 font-semibold">Estado</th>
							<th class="px-4 py-2" />
						</tr>
					</thead>
					<tbody>
						<tr v-for="f in filas" :key="f.auditoria" class="border-b border-borde/60 align-top last:border-0">
							<td class="px-4 py-3">
								<span class="block font-medium text-tinta">{{ f.programa }}</span>
								<span class="text-xs text-tinta-tenue">{{ [f.sede_nombre, f.modalidad, f.periodo].filter(Boolean).join(" · ") }}</span>
							</td>
							<td class="px-4 py-3">
								<span v-for="p in f.procedimientos" :key="p" class="block font-mono text-xs text-tinta">{{ p }}</span>
								<span class="text-xs text-tinta-tenue">{{ f.auditoria }}</span>
							</td>
							<td class="px-4 py-3 text-tinta-suave">{{ f.lider ?? "—" }}</td>
							<td class="whitespace-nowrap px-4 py-3 text-tinta-suave">{{ fechaCorta(f.fecha_limite) }}</td>
							<td class="px-4 py-3">
								<EstadoAuditoria :estado="f.estado" :devuelta="f.devuelta" />
								<span v-if="f.paso" class="mt-1 block text-xs text-tinta-suave">{{ textoPaso(f) }}</span>
								<span v-if="f.paso === 'informe_devuelto' && f.informe?.observaciones" class="mt-1 block max-w-56 text-xs text-aviso">{{ f.informe.observaciones }}</span>
								<span v-if="f.grupo === 'devueltas' && f.motivo_devolucion" class="mt-1 block max-w-56 text-xs text-tinta-tenue">{{ f.motivo_devolucion }}</span>
								<span v-if="f.verificado_por && f.grupo !== 'pendientes'" class="mt-1 block text-xs text-tinta-tenue">Verificó: {{ f.verificado_por }}</span>
							</td>
							<td class="px-4 py-3">
								<div class="flex flex-wrap justify-end gap-2">
									<UButton
										v-if="f.acciones.includes('verificar')"
										size="sm"
										label="Verificar"
										@click="panel = { tipo: 'verificar', f, marcados: [], comentario: '' }"
									>
										<template #leading><TickCircle :size="16" aria-hidden="true" /></template>
									</UButton>
									<UButton
										v-if="f.acciones.includes('cerrar_directo') && f.paso !== 'informe_devuelto'"
										size="sm"
										:label="f.paso === 'aprobar_informe' ? 'Pasar al auditor' : 'Cerrar'"
										@click="panel = { tipo: 'directo', f, marcados: [], comentario: '', hallazgos: f.por_hallar > 0 }"
									>
										<template #leading><TickCircle :size="16" aria-hidden="true" /></template>
									</UButton>
									<UButton v-if="f.acciones.includes('cerrar_directo') && f.paso === 'informe_devuelto'" size="sm" label="Corregir el informe" @click="irAInformes('redactar')" />
									<UButton v-if="f.acciones.includes('confirmar')" size="sm" label="Leer y confirmar" @click="irAInformes('aprobar')" />
									<UButton v-if="f.acciones.includes('hacer_oficial')" size="sm" color="neutral" variant="outline" label="Hacer oficial" @click="panel = { tipo: 'oficial', f, motivo: '' }" />
									<UButton v-if="f.acciones.includes('devolver')" size="sm" color="neutral" variant="outline" label="Devolver" @click="abrirDevolver(f)" />
									<UButton
										v-if="f.acciones.includes('aprobar_informe')"
										size="sm"
										label="Revisar informe"
										@click="panel = { tipo: 'informe', f, observaciones: '', devolviendo: false }"
									/>
									<UButton v-if="f.acciones.includes('cerrar')" size="sm" label="Cerrar auditoría" @click="panel = { tipo: 'cerrar', f }">
										<template #leading><Lock :size="16" aria-hidden="true" /></template>
									</UButton>
									<UButton v-if="f.acciones.includes('reabrir')" size="sm" color="warning" variant="ghost" label="Reabrir" @click="panel = { tipo: 'reabrir', f, motivo: '' }" />
									<UButton size="sm" color="neutral" variant="ghost" label="Revisar" @click="revisar(f)" />
								</div>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</template>

		<!-- Panel lateral -->
		<PanelLateral v-if="panel" :titulo="panel.tipo === 'directo' && panel.f.paso === 'aprobar_informe' ? 'Pasar el informe al auditor' : TITULO[panel.tipo]" :subtitulo="`${panel.f.auditoria} · ${panel.f.programa}`" :retener="ocupado" @cerrar="panel = null">
				<template v-if="panel.tipo === 'verificar'">
					<p class="m-0 text-sm text-tinta-suave">Revise todos los puntos. Si alguno no es conforme, devuelva la auditoría.</p>
					<label v-for="p in datos?.puntos ?? []" :key="p.campo" class="flex items-start gap-2 text-sm text-tinta">
						<input v-model="panel.marcados" type="checkbox" :value="p.campo" class="mt-0.5" />
						{{ p.etiqueta }}
					</label>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Comentario (opcional)</span>
						<textarea v-model="panel.comentario" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
					<p class="m-0 text-xs text-tinta-tenue">{{ panel.marcados.length }} de {{ datos?.puntos.length }} puntos revisados</p>
				</template>

				<template v-else-if="panel.tipo === 'directo'">
					<p class="m-0 text-sm text-tinta-suave">
						<template v-if="panel.f.propia">La auditó usted: se cierra sin verificación y su informe queda oficial ahora.</template>
						<template v-else>El informe se genera con las cifras y las notas del auditor, y le llega a {{ panel.f.lider ?? "quien la auditó" }} para que lo confirme.</template>
						<template v-if="panel.f.estado === 'Verificada'"> Si quiere cambiar el texto antes, redáctelo en Informes.</template>
					</p>
					<fieldset v-if="revisa(panel.f)" class="m-0 grid gap-2 border-0 p-0">
						<legend class="mb-1 text-sm font-semibold text-tinta">Revise todos los puntos <span class="font-normal text-tinta-tenue">{{ panel.marcados.length }} de {{ datos?.puntos.length }}</span></legend>
						<label v-for="p in datos?.puntos ?? []" :key="p.campo" class="flex items-start gap-2 text-sm text-tinta">
							<input v-model="panel.marcados" type="checkbox" :value="p.campo" class="mt-0.5" />
							{{ p.etiqueta }}
						</label>
					</fieldset>
					<label v-if="panel.f.por_hallar" class="flex items-start gap-2 rounded-control bg-superficie-2 p-3 text-sm text-tinta">
						<input v-model="panel.hallazgos" type="checkbox" class="mt-0.5" />
						<span>
							Generar {{ panel.f.por_hallar === 1 ? "1 hallazgo" : `${panel.f.por_hallar} hallazgos` }} de lo que no cumple o tiene observación
							<span class="block text-xs text-tinta-suave">Con la auditoría cerrada ya no se podrán generar. Son los que pasan a Seguimiento de acciones.</span>
						</span>
					</label>
					<label v-if="!panel.f.propia" class="grid gap-1 text-sm">
						<span class="font-semibold">Comentario (opcional)</span>
						<textarea v-model="panel.comentario" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</template>

				<template v-else-if="panel.tipo === 'oficial'">
					<p class="m-0 text-sm text-tinta-suave">
						El informe queda oficial y la auditoría, cerrada, sin que {{ panel.f.por_confirmar ?? "el auditor" }} lo confirme. El motivo sale en el informe.
					</p>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Motivo <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
						<textarea v-model="panel.motivo" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</template>

				<template v-else-if="panel.tipo === 'devolver'">
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Motivo <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
						<textarea v-model="panel.motivo" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
					<fieldset class="m-0 grid gap-1 border-0 p-0">
						<legend class="mb-1 text-sm font-semibold">Puntos a corregir <span class="font-normal text-tinta-tenue">(solo estos serán editables; sin marcar, todos)</span></legend>
						<p v-if="!panel.ejecucion" class="m-0 text-sm text-tinta-tenue">Cargando los puntos…</p>
						<div v-else class="grid max-h-72 gap-1 overflow-auto rounded-control border border-borde p-2">
							<label v-for="p in panel.ejecucion.puntos" :key="p.fila" class="flex items-start gap-2 text-sm">
								<input v-model="panel.puntos" type="checkbox" :value="p.fila" class="mt-0.5" />
								<span><span class="font-mono text-xs text-tinta-tenue">{{ p.codigo }}</span> {{ p.nombre }}</span>
							</label>
						</div>
					</fieldset>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Nuevo plazo de corrección <span class="font-normal text-tinta-tenue">(opcional)</span></span>
						<input v-model="panel.plazo" type="date" class="w-48 rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</template>

				<template v-else-if="panel.tipo === 'informe' && panel.f.informe">
					<p class="m-0 text-sm">
						<a :href="`/desk/informe-auditoria/${encodeURIComponent(panel.f.informe.nombre)}`" target="_blank" rel="noopener" class="font-mono text-accion underline">{{ panel.f.informe.nombre }}</a>
						<span class="text-tinta-tenue"> · abrir el informe completo y su PDF</span>
					</p>
					<div class="rounded-control bg-superficie-2 p-3 text-sm whitespace-pre-line text-tinta">{{ panel.f.informe.conclusiones || "Sin conclusiones." }}</div>
					<label class="flex items-center gap-2 text-sm">
						<input v-model="panel.devolviendo" type="checkbox" />
						Devolver el informe al auditor para corregirlo
					</label>
					<label v-if="panel.devolviendo" class="grid gap-1 text-sm">
						<span class="font-semibold">Qué hay que corregir</span>
						<textarea v-model="panel.observaciones" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</template>

				<p v-else-if="panel.tipo === 'cerrar'" class="m-0 text-sm text-tinta-suave">
					Una auditoría cerrada no admite cambios y su resultado pasa a ser oficial (cuenta en los resultados por
					programa, proceso y modalidad).
				</p>

				<template v-else-if="panel.tipo === 'reabrir'">
					<p class="m-0 text-sm text-tinta-suave">La auditoría vuelve a «Finalizada» para revisarla otra vez. Queda en su historial.</p>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Justificación <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
						<textarea v-model="panel.motivo" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</template>

				<template #pie>
					<UButton color="neutral" variant="ghost" label="Cancelar" @click="panel = null" />
					<UButton
						:color="panel.tipo === 'reabrir' ? 'warning' : 'primary'"
						:label="panel.tipo === 'directo' ? (panel.f.propia ? 'Cerrar y hacer oficial' : 'Cerrar y pasar al auditor') : panel.tipo === 'oficial' ? 'Hacer oficial' : panel.tipo === 'verificar' ? 'Marcar conforme' : panel.tipo === 'devolver' ? 'Devolver' : panel.tipo === 'cerrar' ? 'Confirmar cierre' : panel.tipo === 'reabrir' ? 'Reabrir' : panel.tipo === 'informe' && panel.devolviendo ? 'Devolver informe' : 'Aprobar informe'"
						:loading="ocupado"
						:disabled="!puedeConfirmar"
						@click="confirmarPanel"
					/>
				</template>
		</PanelLateral>
	</section>
</template>

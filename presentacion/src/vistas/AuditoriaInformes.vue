<script setup lang="ts">
// Informes de auditoría (1.25.0), como la pantalla «Informes» de la DPGC en su sistema: los individuales, uno por
// auditoría verificada (se redactan, se envían, se aprueban y se distribuyen), y el consolidado de un periodo. Cada fila
// ofrece solo lo que el flujo del servidor deja hacer a quien mira (`acciones`). 1.28.0: con el informe directo
// (`directo`) nadie lo aprueba: quien auditó lo lee aquí y lo confirma, o deja una observación.
import { ArrowDown2, Danger, Download, NoteText, Refresh, Search } from "reicon-vue"
import { computed, onMounted, reactive, ref } from "vue"
import { useRoute } from "vue-router"
import { api, ErrorApi, type FilaInforme, type GrupoInforme, type Informes, type Redaccion, rutaPdf, type TextosInforme } from "../api"
import { consultaDeVista, fechaCorta, irAlDesk, usarAltoEnPortada } from "../auditoria/comun"
import InformeConsolidado from "../componentes/InformeConsolidado.vue"
import PanelLateral from "../componentes/PanelLateral.vue"
import { cifra, pct } from "../graficos/formato"
import { sinTildes } from "../texto"

const ruta = useRoute()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

const GRUPOS: GrupoInforme[] = ["redactar", "aprobar", "aprobados"]
const PESTANAS = computed<{ valor: GrupoInforme; nombre: string; vacio: string }[]>(() => [
	{ valor: "redactar", nombre: "Por redactar", vacio: "No hay informes por redactar. Una auditoría llega aquí cuando la DPGC la verifica." },
	datos.value?.directo
		? { valor: "aprobar", nombre: "Por confirmar", vacio: "No hay informes esperando la confirmación del auditor." }
		: { valor: "aprobar", nombre: "Por aprobar", vacio: "No hay informes esperando aprobación." },
	datos.value?.directo
		? { valor: "aprobados", nombre: "Oficiales", vacio: "Todavía no hay informes oficiales." }
		: { valor: "aprobados", nombre: "Aprobados", vacio: "Todavía no hay informes aprobados." },
])
const consulta = consultaDeVista(ruta, "informes")
const vista = ref<"individual" | "consolidado">(consulta.vista === "consolidado" ? "consolidado" : "individual")
const valida = (g: unknown): g is GrupoInforme => GRUPOS.includes(g as GrupoInforme)
const pestana = ref<GrupoInforme>(valida(consulta.grupo) ? consulta.grupo : "redactar")
const periodo = ref<string | undefined>()
const proceso = ref<string | undefined>()
const texto = ref("")
const datos = ref<Informes | null>(null)
const error = ref<string | null>(null)
const aviso = ref<string | null>(null)
const ocupado = ref(false)

async function cargar() {
	error.value = null
	try {
		datos.value = await api.informes()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudieron cargar los informes."
	}
}
onMounted(async () => {
	await cargar()
	// Quien entra sin decir a qué viene cae en el primer grupo que tenga algo.
	if (!valida(consulta.grupo)) pestana.value = GRUPOS.find((g) => cuenta(g)) ?? "redactar"
})

const elegidas = computed(() => {
	const t = sinTildes(texto.value)
	return (datos.value?.informes ?? []).filter(
		(f) =>
			(!periodo.value || f.periodo === periodo.value) &&
			(!proceso.value || f.proceso === proceso.value) &&
			(!t || sinTildes(`${f.programa} ${f.sede_nombre ?? ""} ${f.auditoria} ${f.lider ?? ""} ${f.informe?.nombre ?? ""}`).includes(t)),
	)
})
const cuenta = (g: GrupoInforme) => elegidas.value.filter((f) => f.grupo === g).length
const filas = computed(() => elegidas.value.filter((f) => f.grupo === pestana.value))
const TONO_NIVEL = { Alto: "text-exito", Medio: "text-aviso", Bajo: "text-peligro" } as const
const estadoInforme = (f: FilaInforme) => {
	if (!f.informe) return "Sin empezar"
	if (f.informe.estado === "Borrador") return !f.informe.observaciones ? "Borrador" : datos.value?.directo ? "Observado por el auditor" : "Devuelto para corregir"
	if (f.informe.estado === "Por confirmar") return "Espera la confirmación del auditor"
	return f.informe.estado === "En revision" ? "En revisión" : f.informe.estado
}

// ---- Panel lateral
type Panel =
	| { tipo: "informe"; f: FilaInforme; r: Redaccion | null; textos: TextosInforme; original: string; propuesto: boolean; devolviendo: boolean; observaciones: string }
	| { tipo: "distribuir"; f: FilaInforme; destinatarios: string }
	| { tipo: "cerrar"; f: FilaInforme }
	| { tipo: "oficial"; f: FilaInforme; motivo: string }
const panel = ref<Panel | null>(null)
const errorPanel = ref<string | null>(null)
const CAMPOS: { clave: keyof TextosInforme; nombre: string; ayuda: string; filas: number }[] = [
	{ clave: "resumen", nombre: "Resumen ejecutivo", ayuda: "Qué se auditó y cómo salió, en pocas líneas.", filas: 4 },
	{ clave: "conclusiones", nombre: "Conclusiones", ayuda: "Qué cumple y qué no.", filas: 8 },
	{ clave: "recomendaciones", nombre: "Recomendaciones", ayuda: "Qué debe hacer el programa o el área.", filas: 8 },
]
const copia = (t: TextosInforme): TextosInforme => ({ resumen: t.resumen, conclusiones: t.conclusiones, recomendaciones: t.recomendaciones })

async function abrir(f: FilaInforme, devolviendo = false) {
	errorPanel.value = null
	const p = reactive({ tipo: "informe" as const, f, r: null as Redaccion | null, textos: { resumen: "", conclusiones: "", recomendaciones: "" }, original: "", propuesto: false, devolviendo, observaciones: "" })
	panel.value = p
	try {
		const r = await api.redaccion(f.auditoria)
		p.r = r
		p.textos = copia(r.informe)
		// Un informe sin nada escrito empieza con la propuesta: nadie debería partir de una hoja en blanco.
		if (r.puede_redactar && !Object.values(p.textos).some((t) => t.trim())) {
			p.textos = copia(r.propuesta)
			p.propuesto = true
		}
		p.original = JSON.stringify(p.textos)
	} catch (e) {
		errorPanel.value = e instanceof ErrorApi ? e.message : "No se pudo abrir el informe."
	}
}
const cambiado = computed(() => panel.value?.tipo === "informe" && Boolean(panel.value.r) && JSON.stringify(panel.value.textos) !== panel.value.original)
const conTexto = computed(() => panel.value?.tipo === "informe" && Boolean(panel.value.textos.conclusiones.trim()))
function usarPropuesta() {
	const p = panel.value
	if (p?.tipo !== "informe" || !p.r) return
	p.textos = copia(p.r.propuesta)
	p.propuesto = true
}

async function ejecutar(fn: () => Promise<unknown>, hecho: string, ir?: GrupoInforme) {
	ocupado.value = true
	aviso.value = null
	errorPanel.value = null
	try {
		await fn()
		panel.value = null
		aviso.value = hecho
		await cargar()
		if (ir) pestana.value = ir
	} catch (e) {
		errorPanel.value = e instanceof ErrorApi ? e.message : "No se pudo completar la acción."
	} finally {
		ocupado.value = false
	}
}
function guardar(enviar: boolean) {
	const p = panel.value
	if (p?.tipo !== "informe") return
	const n = p.f.auditoria
	return enviar
		? ejecutar(
				() => api.enviarInformeCompleto(n, p.textos),
				!datos.value?.directo
					? `Informe de ${n} enviado a la DPGC para su aprobación.`
					: p.f.propia
						? `Informe de ${n} emitido: ya es oficial.`
						: `Informe de ${n} enviado a ${p.f.lider ?? "su auditor"} para que lo confirme.`,
				datos.value?.directo ? (p.f.propia ? "aprobados" : "aprobar") : undefined,
			)
		: ejecutar(() => api.guardarInforme(n, p.textos), `Borrador del informe de ${n} guardado.`)
}
function resolver() {
	const p = panel.value
	const nombre = p?.f.informe?.nombre
	if (!p) return
	if (p.tipo === "cerrar") return ejecutar(() => api.cerrar(p.f.auditoria), `${p.f.auditoria} cerrada.`)
	if (!nombre) return
	if (p.tipo === "distribuir") return ejecutar(() => api.distribuirInforme(nombre, p.destinatarios), `Informe ${nombre} distribuido.`)
	if (p.tipo === "oficial") return ejecutar(() => api.hacerOficial(nombre, p.motivo), `Informe ${nombre} oficial.`, "aprobados")
	if (p.f.acciones.includes("confirmar"))
		return p.devolviendo
			? ejecutar(() => api.observarInforme(nombre, p.observaciones), `Su observación sobre ${nombre} le llegó a la DPGC.`)
			: ejecutar(() => api.confirmarInforme(nombre), `Informe ${nombre} confirmado: ya es oficial.`, "aprobados")
	return p.devolviendo
		? ejecutar(() => api.devolverInforme(nombre, p.observaciones), `Informe ${nombre} devuelto para corregir.`)
		: ejecutar(() => api.aprobarInforme(nombre), `Informe ${nombre} aprobado: su resultado ya es oficial.`, "aprobados")
}
const RESULTADO: Record<string, { nombre: string; tono: string }> = {
	"No conforme": { nombre: "No cumple", tono: "text-peligro" },
	"Conforme parcialmente": { nombre: "Cumple parcialmente", tono: "text-aviso" },
	Observacion: { nombre: "Con observación", tono: "text-info" },
}
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-informes" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<div class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 id="titulo-informes" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Informes de auditoría</h1>
				<p class="m-0 text-sm text-tinta-suave">{{ datos?.directo ? "Con la confirmación de quien auditó, el informe y el resultado quedan oficiales." : "Con el informe aprobado, el resultado de la auditoría pasa a ser oficial." }}</p>
			</div>
			<div class="flex gap-1 rounded-control border border-borde bg-superficie p-1" role="group" aria-label="Tipo de informe">
				<button
					v-for="v in [{ valor: 'individual', nombre: 'Individuales' }, { valor: 'consolidado', nombre: 'Consolidado' }] as const"
					:key="v.valor"
					type="button"
					class="min-h-9 rounded-control px-3 text-sm font-semibold"
					:class="vista === v.valor ? 'bg-tinta text-superficie' : 'text-tinta-suave hover:bg-superficie-3'"
					:aria-pressed="vista === v.valor"
					@click="vista = v.valor"
				>{{ v.nombre }}</button>
			</div>
		</div>

		<InformeConsolidado v-if="vista === 'consolidado'" />

		<template v-else>
			<div v-if="error" role="alert" class="flex items-center gap-3 rounded-panel border border-peligro/40 bg-superficie p-4 text-peligro">
				<Danger :size="20" aria-hidden="true" />
				<span class="flex-1">{{ error }}</span>
				<UButton color="neutral" variant="outline" size="sm" label="Reintentar" @click="cargar">
					<template #leading><Refresh :size="16" aria-hidden="true" /></template>
				</UButton>
			</div>
			<div v-else-if="!datos" class="grid gap-3" aria-busy="true">
				<USkeleton class="h-12 w-full" />
				<USkeleton class="h-48 w-full" />
			</div>

			<template v-else>
				<div class="flex flex-wrap items-end gap-3">
					<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
						Buscar
						<UInput v-model="texto" type="search" placeholder="Programa, auditoría, auditor…" class="w-64">
							<template #leading><Search :size="16" aria-hidden="true" /></template>
						</UInput>
					</label>
					<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
						Periodo
						<USelect v-model="periodo" :items="datos.periodos.map((p) => ({ label: p, value: p }))" placeholder="Todos" class="w-36">
							<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						</USelect>
					</label>
					<label class="grid min-w-0 gap-1 text-xs font-semibold text-tinta-suave">
						Proceso
						<USelect v-model="proceso" :items="datos.procesos" placeholder="Todos" class="w-72 max-w-full">
							<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						</USelect>
					</label>
					<UButton v-if="periodo || proceso || texto" color="neutral" variant="ghost" label="Quitar filtros" @click="((periodo = proceso = undefined), (texto = ''))" />
				</div>

				<div v-if="aviso" role="status" class="rounded-panel border border-exito/40 bg-relleno-exito/10 p-3 text-sm text-exito">{{ aviso }}</div>

				<nav class="flex flex-wrap gap-1 border-b border-borde" aria-label="Grupos de informes">
					<button
						v-for="t in PESTANAS"
						:key="t.valor"
						type="button"
						class="-mb-px inline-flex items-center gap-2 border-b-2 px-3 py-2 text-sm font-semibold transition-colors duration-150"
						:class="pestana === t.valor ? 'border-accion text-accion-texto' : 'border-transparent text-tinta-suave hover:text-tinta'"
						:aria-current="pestana === t.valor ? 'page' : undefined"
						@click="pestana = t.valor"
					>
						{{ t.nombre }}
						<span class="rounded-full bg-superficie-3 px-2 py-0.5 text-xs tabular-nums text-tinta-suave">{{ cuenta(t.valor) }}</span>
					</button>
				</nav>

				<p v-if="!filas.length" class="m-0 rounded-panel border border-borde bg-superficie p-5 text-sm text-tinta-suave">
					{{ periodo || proceso || texto ? "Ningún informe coincide con los filtros." : PESTANAS.find((p) => p.valor === pestana)?.vacio }}
				</p>
				<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
					<table class="w-full min-w-[820px] border-collapse text-sm">
						<thead>
							<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
								<th class="px-4 py-2 font-semibold">Programa y sede</th>
								<th class="px-4 py-2 font-semibold">Auditor</th>
								<th class="px-4 py-2 font-semibold">Resultado</th>
								<th class="px-4 py-2 font-semibold">Informe</th>
								<th class="px-4 py-2"><span class="sr-only">Acciones</span></th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="f in filas" :key="f.auditoria" class="border-b border-borde/60 align-top last:border-0">
								<td class="px-4 py-3">
									<span class="block font-medium text-tinta">{{ f.programa }}</span>
									<span class="text-xs text-tinta-tenue">{{ [f.sede_nombre, f.periodo, f.auditoria].filter(Boolean).join(" · ") }}</span>
								</td>
								<td class="px-4 py-3 text-tinta-suave">{{ f.lider ?? "—" }}</td>
								<td class="px-4 py-3">
									<span class="block font-bold tabular-nums" :class="f.nivel ? TONO_NIVEL[f.nivel] : 'text-tinta-tenue'">{{ f.cumplimiento === null ? "—" : pct(f.cumplimiento) }}</span>
									<span class="text-xs text-tinta-tenue">{{ cifra(f.puntos) }} de {{ cifra(f.posibles) }} puntos<template v-if="f.indicadores_con_dato"> · {{ f.indicadores_en_meta }} de {{ f.indicadores_con_dato }} en meta</template></span>
								</td>
								<td class="px-4 py-3">
									<span class="block text-tinta">{{ estadoInforme(f) }}</span>
									<span v-if="f.informe" class="block text-xs text-tinta-tenue">
										{{ f.informe.nombre }}<template v-if="f.informe.aprobado_por"> · aprobó {{ f.informe.aprobado_por }}, {{ fechaCorta(f.informe.fecha_aprobacion) }}</template><template v-else-if="f.informe.confirmado_por"> · confirmó {{ f.informe.confirmado_por }}, {{ fechaCorta(f.informe.fecha_confirmacion) }}</template><template v-else-if="f.informe.estado === 'Por confirmar'"> · lo tiene {{ f.informe.confirma }} desde el {{ fechaCorta(f.informe.fecha) }}</template><template v-else-if="f.informe.estado === 'Aprobado' || f.informe.estado === 'Distribuido'"> · emitió {{ f.informe.emitido_por }}, {{ fechaCorta(f.informe.fecha) }}</template><template v-else-if="f.informe.estado === 'En revision'"> · envió {{ f.informe.emitido_por }}, {{ fechaCorta(f.informe.fecha) }}</template>
									</span>
									<span v-if="f.informe?.estado === 'Borrador' && f.informe.observaciones" class="mt-1 block max-w-64 text-xs text-aviso">{{ f.informe.observaciones }}</span>
									<span v-if="f.informe?.estado === 'Distribuido'" class="mt-1 block max-w-64 text-xs text-tinta-tenue">A: {{ f.informe.destinatarios }}</span>
									<span v-if="f.informe?.sin_confirmar" class="mt-1 block max-w-64 text-xs text-tinta-tenue">Sin la confirmación del auditor: {{ f.informe.sin_confirmar }}</span>
									<span v-if="f.sin_aprobar" class="mt-1 block max-w-64 text-xs text-tinta-tenue">{{ f.sin_aprobar }}</span>
								</td>
								<td class="px-4 py-3">
									<div class="flex flex-wrap justify-end gap-2">
										<UButton v-if="f.acciones.includes('redactar')" size="sm" :label="f.informe ? 'Seguir' : 'Redactar'" @click="abrir(f)">
											<template #leading><NoteText :size="16" aria-hidden="true" /></template>
										</UButton>
										<UButton v-else-if="f.acciones.includes('aprobar_informe') || f.acciones.includes('devolver_informe')" size="sm" label="Revisar" @click="abrir(f, !f.acciones.includes('aprobar_informe'))" />
										<UButton v-if="f.acciones.includes('confirmar')" size="sm" label="Leer y confirmar" @click="abrir(f)" />
										<UButton v-if="f.acciones.includes('hacer_oficial')" size="sm" color="neutral" variant="outline" label="Hacer oficial" @click="((errorPanel = null), (panel = { tipo: 'oficial', f, motivo: '' }))" />
										<UButton v-if="f.acciones.includes('distribuir')" size="sm" label="Distribuir" @click="((errorPanel = null), (panel = { tipo: 'distribuir', f, destinatarios: f.informe?.destinatarios ?? '' }))" />
										<UButton v-if="f.acciones.includes('cerrar')" size="sm" color="neutral" variant="outline" label="Cerrar auditoría" @click="((errorPanel = null), (panel = { tipo: 'cerrar', f }))" />
										<UButton v-if="f.informe && f.informe.estado !== 'Borrador' && !f.acciones.includes('aprobar_informe') && !f.acciones.includes('devolver_informe') && !f.acciones.includes('confirmar')" size="sm" color="neutral" variant="ghost" label="Leer" @click="abrir(f)" />
										<UButton v-if="f.informe" size="sm" color="neutral" variant="outline" :to="rutaPdf('pdf', { informe: f.informe.nombre })" target="_blank" external label="PDF" :aria-label="`PDF del informe ${f.informe.nombre}`">
											<template #leading><Download :size="16" aria-hidden="true" /></template>
										</UButton>
									</div>
								</td>
							</tr>
						</tbody>
					</table>
				</div>
			</template>
		</template>

		<PanelLateral
			v-if="panel"
			:titulo="panel.tipo === 'distribuir' ? 'Distribuir el informe' : panel.tipo === 'cerrar' ? 'Cerrar la auditoría' : panel.tipo === 'oficial' ? 'Hacer oficial sin la confirmación' : 'Informe de auditoría'"
			:subtitulo="`${panel.f.auditoria} · ${panel.f.programa}${panel.f.sede_nombre ? ` · ${panel.f.sede_nombre}` : ''}`"
			:ancho="panel.tipo === 'informe' ? 'amplio' : 'normal'"
			:retener="cambiado || ocupado"
			@cerrar="panel = null"
		>
			<p v-if="errorPanel" role="alert" class="m-0 rounded-control border border-peligro/40 bg-relleno-peligro/10 p-3 text-sm text-peligro">{{ errorPanel }}</p>

			<template v-if="panel.tipo === 'informe'">
				<div v-if="!panel.r && !errorPanel" class="grid gap-3" aria-busy="true">
					<USkeleton class="h-20 w-full" />
					<USkeleton class="h-40 w-full" />
				</div>
				<template v-if="panel.r">
					<dl class="m-0 grid grid-cols-2 gap-3 rounded-control bg-superficie-2 p-4 sm:grid-cols-4">
						<div><dt class="text-xs text-tinta-suave">Cumplimiento</dt><dd class="m-0 text-xl font-bold tabular-nums" :class="panel.r.nivel ? TONO_NIVEL[panel.r.nivel] : 'text-tinta'">{{ panel.r.auditoria.cumplimiento === null ? "—" : pct(panel.r.auditoria.cumplimiento) }}</dd></div>
						<div><dt class="text-xs text-tinta-suave">Puntos</dt><dd class="m-0 text-xl font-bold tabular-nums text-tinta">{{ cifra(panel.r.auditoria.puntos) }} de {{ cifra(panel.r.auditoria.posibles) }}</dd></div>
						<div><dt class="text-xs text-tinta-suave">Indicadores en meta</dt><dd class="m-0 text-xl font-bold tabular-nums text-tinta">{{ panel.r.auditoria.indicadores_en_meta }} de {{ panel.r.auditoria.indicadores_con_dato }}</dd></div>
						<div><dt class="text-xs text-tinta-suave">Hallazgos</dt><dd class="m-0 text-xl font-bold tabular-nums text-tinta">{{ panel.r.hallazgos.length }}</dd></div>
					</dl>
					<p v-if="panel.r.informe.estado === 'Borrador' && panel.r.informe.observaciones" class="m-0 rounded-control bg-relleno-aviso/15 p-3 text-sm text-aviso">{{ datos?.directo ? "El auditor observó" : "La DPGC pide corregir" }}: {{ panel.r.informe.observaciones }}<span v-if="datos?.directo" class="mt-1 block text-tinta-suave">Aquí corrige el texto. Si hay que cambiar un resultado, reabra la auditoría en Verificación y cierre.</span></p>

					<details v-if="panel.r.atencion.length" class="rounded-control border border-borde">
						<summary class="cursor-pointer px-3 py-2 text-sm font-semibold text-tinta">Lo que anotó el auditor ({{ panel.r.atencion.length }})</summary>
						<ul class="m-0 grid list-none gap-2 border-t border-borde p-3 text-sm">
							<li v-for="a in panel.r.atencion" :key="a.codigo">
								<span class="font-semibold" :class="a.tipo === 'Indicador' ? 'text-peligro' : RESULTADO[a.resultado]?.tono">{{ a.tipo === "Indicador" ? `Fuera de meta${a.valor !== null && a.meta !== null ? ` (${cifra(a.valor)} frente a ${cifra(a.meta)})` : ""}` : RESULTADO[a.resultado]?.nombre }}</span>
								<span class="text-tinta"> · {{ a.nombre }}</span>
								<span v-if="a.nota" class="block whitespace-pre-line text-tinta-suave">{{ a.nota }}</span>
							</li>
						</ul>
					</details>

					<template v-if="panel.r.puede_redactar">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<p class="m-0 text-sm text-tinta-suave">
								{{ panel.propuesto ? "Propuesta hecha con las cifras y las notas del auditor. Revísela antes de enviarla." : "Escriba el informe o parta de la propuesta." }}
							</p>
							<UButton v-if="!panel.propuesto" size="sm" color="neutral" variant="outline" label="Usar la propuesta" @click="usarPropuesta" />
						</div>
						<label v-for="c in CAMPOS" :key="c.clave" class="grid gap-1 text-sm">
							<span class="font-semibold text-tinta">{{ c.nombre }} <span class="font-normal text-tinta-tenue">{{ c.ayuda }}</span></span>
							<textarea v-model="panel.textos[c.clave]" :rows="c.filas" class="rounded-control border border-borde bg-superficie px-3 py-2 leading-relaxed" />
						</label>
					</template>
					<template v-else>
						<div v-for="c in CAMPOS" :key="c.clave">
							<p class="m-0 mb-1 text-sm font-semibold text-tinta">{{ c.nombre }}</p>
							<p class="m-0 whitespace-pre-line text-sm leading-relaxed text-tinta">{{ panel.textos[c.clave] || "—" }}</p>
						</div>
						<template v-if="panel.f.acciones.includes('confirmar')">
							<p class="m-0 rounded-control bg-superficie-2 p-3 text-sm text-tinta">Confirme que son sus evidencias y sus resultados. Con su confirmación el informe queda oficial y la auditoría se cierra.</p>
							<label class="flex items-center gap-2 text-sm text-tinta">
								<input v-model="panel.devolviendo" type="checkbox" /> No estoy de acuerdo con algo
							</label>
						</template>
						<label v-if="panel.f.acciones.includes('aprobar_informe') && panel.f.acciones.includes('devolver_informe')" class="flex items-center gap-2 text-sm text-tinta">
							<input v-model="panel.devolviendo" type="checkbox" /> Devolverlo para corregir
						</label>
						<label v-if="panel.devolviendo" class="grid gap-1 text-sm">
							<span class="font-semibold text-tinta">{{ panel.f.acciones.includes("observar") ? "Qué no está bien" : "Qué hay que corregir" }}</span>
							<textarea v-model="panel.observaciones" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<p v-if="panel.f.sin_aprobar" class="m-0 text-sm text-tinta-suave">{{ panel.f.sin_aprobar }}</p>
					</template>
				</template>
			</template>

			<label v-else-if="panel.tipo === 'distribuir'" class="grid gap-1 text-sm">
				<span class="font-semibold text-tinta">A quién se entrega</span>
				<textarea v-model="panel.destinatarios" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
				<span class="text-xs text-tinta-tenue">Queda registrado con la fecha y quién lo distribuyó. El sistema no lo envía a estas personas: descargue el PDF.</span>
			</label>
			<label v-else-if="panel.tipo === 'oficial'" class="grid gap-1 text-sm">
				<span class="font-semibold text-tinta">Por qué no lo confirma {{ panel.f.informe?.confirma ?? "el auditor" }} <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
				<textarea v-model="panel.motivo" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
				<span class="text-xs text-tinta-tenue">El motivo sale en el informe. La auditoría queda cerrada.</span>
			</label>
			<p v-else class="m-0 text-sm text-tinta-suave">Una auditoría cerrada no admite cambios. Su resultado ya es oficial.</p>

			<template #pie>
				<UButton v-if="panel.f.informe && panel.tipo === 'informe'" class="mr-auto" color="neutral" variant="ghost" label="Abrir en el Desk" @click="irAlDesk(`/desk/informe-auditoria/${encodeURIComponent(panel.f.informe.nombre)}`)" />
				<UButton color="neutral" variant="ghost" :label="cambiado ? 'Cerrar sin guardar' : 'Cerrar'" :disabled="ocupado" @click="panel = null" />
				<template v-if="panel.tipo === 'informe' && panel.r?.puede_redactar">
					<UButton color="neutral" variant="outline" label="Guardar borrador" :loading="ocupado" @click="guardar(false)" />
					<UButton :label="!datos?.directo ? 'Enviar a la DPGC' : panel.f.propia ? 'Emitir el informe' : 'Enviar al auditor'" :disabled="!conTexto" :loading="ocupado" @click="guardar(true)" />
				</template>
				<UButton v-else-if="panel.tipo === 'informe' && panel.r && panel.f.acciones.includes('confirmar')" :label="panel.devolviendo ? 'Enviar la observación' : 'Confirmar el informe'" :disabled="panel.devolviendo && !panel.observaciones.trim()" :loading="ocupado" @click="resolver" />
				<UButton v-else-if="panel.tipo === 'informe' && panel.r && panel.devolviendo" label="Devolver" color="warning" :disabled="!panel.observaciones.trim()" :loading="ocupado" @click="resolver" />
				<UButton v-else-if="panel.tipo === 'informe' && panel.r && panel.f.acciones.includes('aprobar_informe')" label="Aprobar el informe" :loading="ocupado" @click="resolver" />
				<UButton v-else-if="panel.tipo === 'distribuir'" label="Registrar la distribución" :disabled="!panel.destinatarios.trim()" :loading="ocupado" @click="resolver" />
				<UButton v-else-if="panel.tipo === 'oficial'" label="Hacer oficial" :disabled="panel.motivo.trim().length < 10" :loading="ocupado" @click="resolver" />
				<UButton v-else-if="panel.tipo === 'cerrar'" label="Confirmar cierre" :loading="ocupado" @click="resolver" />
			</template>
		</PanelLateral>
	</section>
</template>

<script setup lang="ts">
// Seguimiento de acciones (1.26.0), como la pantalla de la DPGC en su sistema: cada hallazgo de una auditoría con el
// informe aprobado recorre hallazgo → acción → evidencias → revisión. El responsable de calidad registra la acción,
// adjunta y presenta; la dirección de calidad la da por atendida o la observa. El servidor dice qué puede hacer cada uno.
import { ArrowDown2, Danger, Link, Paperclip2, Refresh, Search, TickCircle } from "reicon-vue"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute } from "vue-router"
import {
	api,
	type DetalleSeguimiento,
	enDesk,
	ErrorApi,
	type EstadoSeguimiento,
	type GrupoSeguimiento,
	type ItemSeguimiento,
	type SeguimientoAcciones,
} from "../api"
import { consultaDeVista, fechaCorta, nombreTipoHallazgo, plazoCorto, usarAltoEnPortada } from "../auditoria/comun"
import CifraEstado from "../componentes/CifraEstado.vue"
import Paginas from "../componentes/Paginas.vue"
import PanelLateral from "../componentes/PanelLateral.vue"
import { segun, sinTildes } from "../texto"

const ruta = useRoute()
const incrustado = Boolean(ruta.meta.incrustado)
const raiz = ref<HTMLElement | null>(null)
usarAltoEnPortada(raiz, incrustado)

type Pestana = GrupoSeguimiento | "todos"
const PESTANAS: { valor: Pestana; nombre: string }[] = [
	{ valor: "todos", nombre: "Todos" },
	{ valor: "atencion", nombre: "Requieren atención" },
	{ valor: "revision", nombre: "En revisión" },
	{ valor: "vencidos", nombre: "Vencidos" },
	{ valor: "atendidos", nombre: "Atendidos" },
]
const ESTADO: Record<EstadoSeguimiento, { nombre: string; tono: string }> = {
	por_atender: { nombre: "Por atender", tono: "bg-superficie-3 text-tinta-suave" },
	en_proceso: { nombre: "En proceso", tono: "bg-info/15 text-info" },
	presentada: { nombre: "En revisión", tono: "bg-relleno-aviso/25 text-aviso" },
	observada: { nombre: "Observada", tono: "bg-relleno-aviso/25 text-aviso" },
	atendida: { nombre: "Atendida", tono: "bg-relleno-exito/25 text-exito" },
	vencida: { nombre: "Vencida", tono: "bg-relleno-peligro/20 text-peligro" },
}
const consulta = consultaDeVista(ruta, "seguimiento")
const pestana = ref<Pestana>(PESTANAS.some((p) => p.valor === consulta.grupo) ? (consulta.grupo as Pestana) : "todos")
const periodo = ref<string | undefined>()
const texto = ref("")
const pagina = ref(1)
const POR_PAGINA = 20
watch([pestana, periodo, texto], () => (pagina.value = 1))
const datos = ref<SeguimientoAcciones | null>(null)
const error = ref<string | null>(null)
const aviso = ref<string | null>(null)

async function cargar() {
	error.value = null
	try {
		datos.value = await api.seguimiento()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el seguimiento."
	}
}
onMounted(cargar)

const buscados = computed(() => {
	const palabras = sinTildes(texto.value).split(/\s+/).filter(Boolean)
	return (datos.value?.items ?? []).filter((i) => {
		if (periodo.value && i.periodo !== periodo.value) return false
		const donde = sinTildes([i.programa, i.sede_nombre, i.descripcion, i.auditoria, i.registro, i.accion?.responsable_nombre].filter(Boolean).join(" "))
		return palabras.every((p) => donde.includes(p))
	})
})
const cuenta = (g: Pestana) => (g === "todos" ? buscados.value.length : buscados.value.filter((i) => i.grupo === g).length)
const elegidos = computed(() => buscados.value.filter((i) => pestana.value === "todos" || i.grupo === pestana.value))
const paginas = computed(() => Math.max(1, Math.ceil(elegidos.value.length / POR_PAGINA)))
const filas = computed(() => elegidos.value.slice((pagina.value - 1) * POR_PAGINA, pagina.value * POR_PAGINA))
const opcionesPeriodo = computed(() => (datos.value?.periodos ?? []).map((p) => ({ label: p, value: p })))
const verbo = (i: ItemSeguimiento) => (i.puede.includes("revisar") ? "Revisar" : i.puede.includes("atender") ? "Atender" : "Ver")

// ---- Un ítem
const d = ref<DetalleSeguimiento | null>(null)
const elegido = ref<ItemSeguimiento | null>(null)
const ocupado = ref<string | null>(null)
const falla = ref<string | null>(null)
const descripcion = ref("")
const fecha = ref("")
const responsable = ref<string | undefined>()
const archivo = ref<File | null>(null)
const enlace = ref("")
const titulo = ref("")
const reemplaza = ref<string | undefined>()
const observacion = ref("")
const campoArchivo = ref<HTMLInputElement | null>(null)
const MINIMO = 10

function mostrar(x: DetalleSeguimiento) {
	d.value = x
	descripcion.value = x.accion?.descripcion ?? ""
	fecha.value = x.accion?.fecha ?? x.vence ?? ""
	responsable.value = x.accion?.responsable ?? undefined
}
async function abrir(i: ItemSeguimiento) {
	elegido.value = i
	d.value = null
	falla.value = aviso.value = null
	observacion.value = ""
	limpiarEvidencia()
	try {
		mostrar(await api.itemSeguimiento(i.hallazgo))
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo abrir el hallazgo."
	}
}
function cerrar() {
	elegido.value = null
	d.value = null
}
function limpiarEvidencia() {
	archivo.value = null
	enlace.value = titulo.value = ""
	reemplaza.value = undefined
	if (campoArchivo.value) campoArchivo.value.value = ""
}
const puede = (que: "atender" | "revisar") => Boolean(d.value?.puede.includes(que))
const cambiada = computed(() => {
	const a = d.value?.accion
	return (
		descripcion.value.trim() !== (a?.descripcion ?? "") ||
		fecha.value !== (a?.fecha ?? d.value?.vence ?? "") ||
		(responsable.value ?? null) !== (a?.responsable ?? null)
	)
})
const conEvidencia = computed(() => Boolean(archivo.value || enlace.value.trim()))
const vigentes = computed(() => d.value?.evidencias_lista.filter((e) => e.vigente) ?? [])
const faltaPresentar = computed(() => {
	if (!d.value?.accion) return "Guarde primero la acción de mejora."
	if (cambiada.value) return "Guarde los cambios de la acción."
	if (conEvidencia.value) return "Adjunte la evidencia que eligió."
	return vigentes.value.length ? null : "Adjunte al menos una evidencia."
})
async function hacer(que: string, fn: () => Promise<DetalleSeguimiento>, dicho: string, cierra = false) {
	ocupado.value = que
	falla.value = null
	try {
		mostrar(await fn())
		aviso.value = dicho
		if (cierra) cerrar()
		await cargar()
	} catch (e) {
		falla.value = e instanceof ErrorApi ? e.message : "No se pudo guardar el cambio."
	} finally {
		ocupado.value = null
	}
}
const h = () => elegido.value!.hallazgo
const guardar = () =>
	hacer("guardar", () => api.guardarAccion(h(), descripcion.value.trim(), fecha.value || null, responsable.value ?? null), "Acción guardada.")
const adjuntar = () =>
	hacer(
		"adjuntar",
		async () => {
			const r = await api.adjuntarEvidencia(h(), d.value!.accion!.nombre, {
				titulo: titulo.value.trim() || archivo.value?.name || "",
				archivo: archivo.value,
				enlace: enlace.value.trim(),
				reemplaza: reemplaza.value ?? null,
			})
			limpiarEvidencia()
			return r
		},
		"Evidencia adjuntada.",
	)
const presentar = () => hacer("presentar", () => api.presentarAccion(h()), "Acción presentada: la dirección de calidad la revisará.", true)
const revisar = (r: "atendida" | "observada") =>
	hacer(
		r,
		() => api.revisarAccion(h(), r, observacion.value.trim()),
		r === "atendida" ? "Acción atendida." : "Acción observada: vuelve a su responsable.",
		true,
	)

const pasos = computed(() => {
	const x = d.value
	if (!x) return []
	const revision = x.estado === "atendida" ? "Atendida" : x.accion?.observacion ? "Observada" : x.estado === "presentada" ? "En curso" : "Pendiente"
	return [
		{ nombre: "Hallazgo", nota: nombreTipoHallazgo(x.tipo), hecho: true },
		{ nombre: "Acción de mejora", nota: x.accion ? "Registrada" : "Por registrar", hecho: Boolean(x.accion) },
		{ nombre: "Evidencias", nota: vigentes.value.length ? `${vigentes.value.length} ${segun(vigentes.value.length, "vigente", "vigentes")}` : "Ninguna", hecho: vigentes.value.length > 0 },
		{ nombre: "Revisión", nota: revision, hecho: x.estado === "atendida" },
	]
})
const personas = computed(() => {
	const lista = (datos.value?.personas ?? []).map((p) => ({ label: p.nombre, value: p.usuario }))
	const a = d.value?.accion
	if (a?.responsable && !lista.some((p) => p.value === a.responsable)) lista.unshift({ label: a.responsable_nombre ?? a.responsable, value: a.responsable })
	return lista
})
</script>

<template>
	<section ref="raiz" aria-labelledby="titulo-seguimiento" class="grid gap-4" :class="incrustado ? 'bg-superficie p-1' : ''">
		<div>
			<h1 id="titulo-seguimiento" class="m-0 text-2xl font-bold text-tinta" :class="incrustado ? 'sr-only' : ''">Seguimiento de acciones</h1>
			<p class="m-0 text-sm text-tinta-suave">
				{{ datos?.revisa ? "Revise las acciones de mejora que presentan los responsables de calidad." : "Registre la acción de mejora de cada hallazgo, adjunte sus evidencias y preséntela." }}
			</p>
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
			<USkeleton class="h-52 w-full" />
		</div>

		<template v-else>
			<div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
				<CifraEstado etiqueta="Requieren atención" :valor="cuenta('atencion')" borde="border-l-relleno-aviso" @abrir="pestana = 'atencion'" />
				<CifraEstado etiqueta="En revisión" :valor="cuenta('revision')" borde="border-l-info" @abrir="pestana = 'revision'" />
				<CifraEstado etiqueta="Vencidos" :valor="cuenta('vencidos')" :alerta="cuenta('vencidos') > 0" borde="border-l-relleno-peligro" @abrir="pestana = 'vencidos'" />
				<CifraEstado etiqueta="Atendidos" :valor="cuenta('atendidos')" borde="border-l-relleno-exito" @abrir="pestana = 'atendidos'" />
			</div>

			<p v-if="aviso" role="status" class="m-0 rounded-panel border border-exito/40 bg-relleno-exito/10 p-3 text-sm text-exito">{{ aviso }}</p>

			<div v-if="datos.esperan_informe || (datos.revisa && datos.sin_hallazgo)" class="grid gap-1 rounded-panel border border-borde bg-superficie-2 p-3 text-sm text-tinta-suave">
				<p v-if="datos.esperan_informe" class="m-0">
					{{ datos.esperan_informe }} {{ segun(datos.esperan_informe, "hallazgo espera", "hallazgos esperan") }} que se apruebe el informe de su auditoría para entrar aquí.
				</p>
				<p v-if="datos.revisa && datos.sin_hallazgo" class="m-0">
					{{ datos.sin_hallazgo }} {{ segun(datos.sin_hallazgo, "punto no conforme o fuera de meta no tiene", "puntos no conformes o fuera de meta no tienen") }} hallazgo registrado, y sin él no entran al seguimiento.
					<a :href="enDesk.hallazgos" target="_top" class="text-accion underline">Hallazgos</a>
				</p>
			</div>

			<div class="flex flex-wrap items-end gap-3">
				<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Buscar
					<span class="flex w-72 items-center gap-2 rounded-control border border-borde bg-superficie px-3 py-1.5">
						<Search :size="16" class="text-tinta-tenue" aria-hidden="true" />
						<input v-model="texto" type="search" placeholder="Programa, hallazgo, responsable…" class="min-w-0 flex-1 border-0 bg-transparent text-sm font-normal text-tinta outline-none" />
					</span>
				</label>
				<label v-if="opcionesPeriodo.length" class="grid gap-1 text-xs font-semibold text-tinta-suave">
					Periodo
					<USelect v-model="periodo" :items="opcionesPeriodo" placeholder="Todos" class="w-36">
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
					</USelect>
				</label>
				<UButton v-if="periodo || texto" color="neutral" variant="ghost" label="Limpiar" @click="((periodo = undefined), (texto = ''))" />
			</div>

			<nav class="flex flex-wrap gap-1 border-b border-borde" aria-label="Estado del seguimiento">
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
				{{ datos.items.length ? "No hay hallazgos en este grupo." : "Todavía no hay hallazgos en seguimiento. Entran solos cuando se aprueba el informe de su auditoría." }}
			</p>
			<div v-else class="overflow-x-auto rounded-panel border border-borde bg-superficie">
				<table class="w-full min-w-[860px] border-collapse text-sm">
					<thead>
						<tr class="border-b border-borde text-left text-xs text-tinta-tenue">
							<th class="px-4 py-2 font-semibold">Programa y sede</th>
							<th class="px-4 py-2 font-semibold">Hallazgo</th>
							<th class="px-4 py-2 font-semibold">Responsable</th>
							<th class="px-4 py-2 font-semibold">Vence</th>
							<th class="px-4 py-2 font-semibold">Estado</th>
							<th class="px-4 py-2"><span class="sr-only">Acción</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="i in filas" :key="i.hallazgo" class="border-b border-borde/60 align-top last:border-0">
							<td class="px-4 py-3">
								<span class="block font-medium text-tinta">{{ i.programa }}</span>
								<span class="text-xs text-tinta-tenue">{{ [i.sede_nombre, i.modalidad, i.auditoria].filter(Boolean).join(" · ") }}</span>
							</td>
							<td class="max-w-96 px-4 py-3">
								<span class="line-clamp-2 text-tinta">{{ i.descripcion }}</span>
								<span class="text-xs text-tinta-tenue">{{ [nombreTipoHallazgo(i.tipo), i.registro].filter(Boolean).join(" · ") }}</span>
							</td>
							<td class="px-4 py-3 text-tinta-suave">{{ i.accion?.responsable_nombre ?? "—" }}</td>
							<td class="whitespace-nowrap px-4 py-3">
								<span class="block text-tinta-suave">{{ fechaCorta(i.vence) }}</span>
								<span v-if="i.grupo === 'atencion' || i.grupo === 'vencidos'" class="text-xs" :class="(i.dias ?? 0) < 0 ? 'text-peligro' : (i.dias ?? 99) <= 3 ? 'text-aviso' : 'text-tinta-tenue'">{{ plazoCorto(i.dias) }}</span>
							</td>
							<td class="px-4 py-3">
								<span class="inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold" :class="ESTADO[i.estado].tono">{{ ESTADO[i.estado].nombre }}</span>
								<span v-if="i.fuera_de_plazo" class="mt-1 block text-xs text-tinta-tenue">Presentada fuera de plazo</span>
							</td>
							<td class="px-4 py-3 text-right">
								<UButton size="sm" :color="verbo(i) === 'Ver' ? 'neutral' : 'primary'" :variant="verbo(i) === 'Ver' ? 'outline' : 'solid'" :label="verbo(i)" @click="abrir(i)" />
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<Paginas :pagina="pagina" :paginas="paginas" :total="elegidos.length" :por-pagina="POR_PAGINA" @ir="pagina = $event" />
		</template>

		<PanelLateral
			v-if="elegido"
			:titulo="[elegido.programa, elegido.sede_nombre].filter(Boolean).join(' · ')"
			:subtitulo="[elegido.hallazgo, elegido.auditoria, elegido.vence ? `vence el ${fechaCorta(elegido.vence)}` : null].filter(Boolean).join(' · ')"
			ancho="amplio"
			:retener="Boolean(ocupado) || (puede('atender') && (cambiada || conEvidencia)) || Boolean(observacion)"
			@cerrar="cerrar"
		>
			<div v-if="!d && !falla" class="grid gap-3" aria-busy="true">
				<USkeleton class="h-16 w-full" />
				<USkeleton class="h-40 w-full" />
			</div>
			<template v-if="d">
				<ol class="m-0 grid list-none grid-cols-2 gap-2 p-0 sm:grid-cols-4" aria-label="Del hallazgo a la revisión">
					<li v-for="p in pasos" :key="p.nombre" class="border-t-4 pt-2" :class="p.hecho ? 'border-relleno-exito' : 'border-borde'">
						<span class="flex items-center gap-1 text-sm font-semibold text-tinta">
							<TickCircle v-if="p.hecho" :size="16" class="text-exito" aria-hidden="true" />{{ p.nombre }}
						</span>
						<span class="text-xs text-tinta-suave">{{ p.nota }}</span>
					</li>
				</ol>

				<div class="grid gap-1 rounded-control bg-superficie-2 p-3 text-sm">
					<span class="text-xs font-semibold text-tinta-suave">{{ [nombreTipoHallazgo(d.tipo), d.registro].filter(Boolean).join(" · ") }}</span>
					<span class="whitespace-pre-line text-tinta">{{ d.descripcion }}</span>
					<a v-if="d.no_conformidad" :href="enDesk.noConformidad(d.no_conformidad)" target="_blank" rel="noopener" class="text-accion underline">
						Se trata también como no conformidad {{ d.no_conformidad }}
					</a>
				</div>

				<div v-if="d.accion?.observacion" class="rounded-control border border-aviso/40 bg-relleno-aviso/10 p-3 text-sm">
					<p class="m-0 font-semibold text-aviso">Qué falta</p>
					<p class="m-0 whitespace-pre-line text-tinta">{{ d.accion.observacion }}</p>
				</div>

				<!-- Acción -->
				<section class="grid gap-3" aria-labelledby="t-accion">
					<h2 id="t-accion" class="m-0 text-base font-bold text-tinta">Acción de mejora</h2>
					<template v-if="puede('atender')">
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Qué se hará <span class="font-normal text-tinta-tenue">(mínimo 10 caracteres)</span></span>
							<textarea v-model="descripcion" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<div class="flex flex-wrap gap-4">
							<label class="grid gap-1 text-sm">
								<span class="font-semibold">Fecha de compromiso</span>
								<input v-model="fecha" type="date" :disabled="Boolean(d.accion) && !datos?.revisa" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2 disabled:text-tinta-tenue" />
								<span v-if="d.accion && !datos?.revisa" class="text-xs text-tinta-tenue">La amplía la dirección de calidad</span>
							</label>
							<label class="grid min-w-56 flex-1 gap-1 text-sm">
								<span class="font-semibold">Responsable</span>
								<USelect v-model="responsable" :items="personas" placeholder="Yo">
									<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
								</USelect>
							</label>
						</div>
						<div>
							<UButton color="neutral" variant="outline" :label="d.accion ? 'Guardar cambios' : 'Guardar la acción'" :loading="ocupado === 'guardar'" :disabled="Boolean(ocupado) || descripcion.trim().length < MINIMO || !cambiada" @click="guardar" />
						</div>
					</template>
					<template v-else-if="d.accion">
						<p class="m-0 whitespace-pre-line text-sm text-tinta">{{ d.accion.descripcion }}</p>
						<p class="m-0 text-xs text-tinta-suave">
							{{ d.accion.responsable_nombre ?? "Sin responsable" }} · compromiso: {{ fechaCorta(d.accion.fecha) }}{{ d.accion.fecha_presentacion ? ` · presentada: ${fechaCorta(d.accion.fecha_presentacion)}` : "" }}
						</p>
					</template>
					<p v-else class="m-0 text-sm text-tinta-suave">El responsable de calidad del programa aún no ha registrado la acción.</p>
				</section>

				<!-- Evidencias -->
				<section v-if="d.accion" class="grid gap-3" aria-labelledby="t-evidencias">
					<h2 id="t-evidencias" class="m-0 text-base font-bold text-tinta">Evidencias</h2>
					<p v-if="!d.evidencias_lista.length" class="m-0 text-sm text-tinta-suave">Todavía no hay evidencias.</p>
					<ul v-else class="m-0 grid list-none gap-2 p-0">
						<li v-for="e in d.evidencias_lista" :key="e.nombre" class="flex items-start gap-2 text-sm">
							<Paperclip2 :size="16" class="mt-0.5 shrink-0 text-tinta-tenue" aria-hidden="true" />
							<span class="min-w-0">
								<a v-if="e.url" :href="e.url" target="_blank" rel="noopener" class="break-words text-accion underline">{{ e.titulo }}</a>
								<span v-else>{{ e.titulo }}</span>
								<span class="block text-xs text-tinta-tenue">{{ fechaCorta(e.fecha) }} · {{ e.por }}{{ e.vigente ? "" : " · reemplazada" }}</span>
							</span>
						</li>
					</ul>
					<div v-if="puede('atender')" class="grid gap-3 rounded-control border border-dashed border-borde p-3">
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">Archivo</span>
							<input ref="campoArchivo" type="file" accept=".pdf,.png,.jpg,.jpeg,.docx,.xlsx" class="text-sm" :disabled="Boolean(enlace.trim())" @change="archivo = ($event.target as HTMLInputElement).files?.[0] ?? null" />
						</label>
						<label class="grid gap-1 text-sm">
							<span class="font-semibold">o enlace</span>
							<span class="flex items-center gap-2 rounded-control border border-borde bg-superficie px-3 py-2">
								<Link :size="16" class="text-tinta-tenue" aria-hidden="true" />
								<input v-model="enlace" type="url" placeholder="https://…" :disabled="Boolean(archivo)" class="min-w-0 flex-1 border-0 bg-transparent outline-none" />
							</span>
						</label>
						<div v-if="conEvidencia" class="flex flex-wrap gap-4">
							<label class="grid min-w-56 flex-1 gap-1 text-sm">
								<span class="font-semibold">Título <span class="font-normal text-tinta-tenue">(opcional)</span></span>
								<input v-model="titulo" type="text" class="rounded-control border border-borde bg-superficie px-3 py-2" />
							</label>
							<label v-if="vigentes.length" class="grid min-w-56 flex-1 gap-1 text-sm">
								<span class="font-semibold">Reemplaza a <span class="font-normal text-tinta-tenue">(opcional)</span></span>
								<USelect v-model="reemplaza" :items="vigentes.map((e) => ({ label: e.titulo, value: e.nombre }))" placeholder="Ninguna: se añade">
									<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
								</USelect>
							</label>
						</div>
						<div>
							<UButton color="neutral" variant="outline" label="Adjuntar" :loading="ocupado === 'adjuntar'" :disabled="Boolean(ocupado) || !conEvidencia" @click="adjuntar" />
						</div>
					</div>
				</section>

				<!-- Revisión -->
				<section v-if="d.historial.length || puede('revisar') || d.sin_revisar" class="grid gap-3" aria-labelledby="t-revision">
					<h2 id="t-revision" class="m-0 text-base font-bold text-tinta">Revisión</h2>
					<ul v-if="d.historial.length" class="m-0 grid list-none gap-2 p-0">
						<li v-for="(c, n) in d.historial" :key="n" class="border-l-2 border-borde pl-3 text-sm">
							<span class="text-tinta">{{ c.texto }}</span>
							<span class="block text-xs text-tinta-tenue">{{ fechaCorta(c.fecha) }} · {{ c.por }}</span>
						</li>
					</ul>
					<p v-if="d.sin_revisar" class="m-0 text-sm text-tinta-suave">{{ d.sin_revisar }}</p>
					<label v-if="puede('revisar')" class="grid gap-1 text-sm">
						<span class="font-semibold">Observación <span class="font-normal text-tinta-tenue">(obligatoria para observarla)</span></span>
						<textarea v-model="observacion" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</section>
				<p v-if="d.otras_acciones" class="m-0 text-xs text-tinta-suave">
					Este hallazgo tiene {{ d.otras_acciones }} {{ segun(d.otras_acciones, "acción más", "acciones más") }} en Mejora continua.
				</p>
			</template>
			<p v-if="falla" role="alert" class="m-0 text-sm text-peligro">{{ falla }}</p>

			<template #pie>
				<p v-if="puede('atender')" class="m-0 mr-auto self-center text-sm text-tinta-suave" aria-live="polite">{{ faltaPresentar }}</p>
				<UButton color="neutral" variant="ghost" label="Cerrar" :disabled="Boolean(ocupado)" @click="cerrar" />
				<UButton v-if="puede('atender')" label="Presentar" :loading="ocupado === 'presentar'" :disabled="Boolean(ocupado || faltaPresentar)" @click="presentar" />
				<template v-if="puede('revisar')">
					<UButton color="warning" variant="outline" label="Observar" :loading="ocupado === 'observada'" :disabled="Boolean(ocupado) || observacion.trim().length < MINIMO" @click="revisar('observada')" />
					<UButton label="Dar por atendida" :loading="ocupado === 'atendida'" :disabled="Boolean(ocupado)" @click="revisar('atendida')" />
				</template>
			</template>
		</PanelLateral>
	</section>
</template>

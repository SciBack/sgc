<script setup lang="ts">
// Una evidencia esperada, entera: avance, archivos y enlaces, brecha, acción de mejora, responsable y plazo.
import { ArrowDown2, DocumentText, Link, Trash } from "reicon-vue"
import { computed, ref, watch } from "vue"
import type { AnotacionEvidencia, CriterioMatriz, FilaEvidencia } from "../api"
import { fechaCorta } from "../auditoria/comun"
import PanelLateral from "../componentes/PanelLateral.vue"
import { ESTADO } from "./comun"

const props = defineProps<{
	criterio: CriterioMatriz
	fila: FilaEvidencia
	editable: boolean
	aportable: boolean
	personas: { usuario: string; nombre: string }[]
	limiteMb: number
	ocupado: boolean
	error: string | null
	haySiguiente: boolean
	/** Avance escrito en la fila que aún falta completar aquí (un 0 % exige su brecha). */
	avanceInicial?: number
}>()
const emit = defineEmits<{
	cerrar: []
	guardar: [valores: AnotacionEvidencia, seguir: boolean]
	archivos: [archivos: File[]]
	enlace: [enlace: string, titulo: string]
	quitar: [evidencia: string]
}>()

const avance = ref("")
const noAplica = ref(false)
const observacion = ref("")
const accion = ref("")
const responsable = ref<string | undefined>()
const plazo = ref("")
const enlace = ref("")
const tituloEnlace = ref("")
const campo = ref<HTMLInputElement | null>(null)

watch(
	() => props.fila.fila,
	() => {
		const f = props.fila
		avance.value = String(props.avanceInicial ?? f.avance ?? "")
		noAplica.value = f.no_aplica
		observacion.value = f.observacion
		accion.value = f.accion_mejora
		responsable.value = f.responsable ?? undefined
		plazo.value = f.plazo ?? ""
		enlace.value = tituloEnlace.value = ""
	},
	{ immediate: true },
)
// Al sumar un enlace se vacía su formulario; lo demás que se esté escribiendo se conserva.
watch(
	() => props.fila.archivos.length,
	() => (enlace.value = tituloEnlace.value = ""),
)

const cambios = computed<AnotacionEvidencia>(() => {
	const f = props.fila
	const c: AnotacionEvidencia = {}
	const nuevo = String(avance.value).trim() === "" ? null : Number(avance.value)
	if (!noAplica.value && nuevo !== f.avance) c.avance = nuevo ?? 0
	if (noAplica.value !== f.no_aplica) c.no_aplica = noAplica.value ? 1 : 0
	if (observacion.value.trim() !== f.observacion) c.observacion = observacion.value.trim()
	if (accion.value.trim() !== f.accion_mejora) c.accion_mejora = accion.value.trim()
	if ((responsable.value ?? null) !== f.responsable) c.responsable = responsable.value ?? null
	if ((plazo.value || null) !== f.plazo) c.plazo = plazo.value || null
	return c
})
const cambiada = computed(() => Object.keys(cambios.value).length > 0)
const fueraDeRango = computed(() => {
	const n = Number(avance.value)
	return Number.isNaN(n) || n < 0 || n > 100
})
// Regla del servidor: un 0 % sin brecha escrita es «sin valorar».
const ceroSinBrecha = computed(
	() => !noAplica.value && String(avance.value).trim() !== "" && Number(avance.value) === 0 && !observacion.value.trim(),
)
const opciones = computed(() => {
	const lista = props.personas.map((p) => ({ label: p.nombre, value: p.usuario }))
	const f = props.fila
	if (f.responsable && !lista.some((p) => p.value === f.responsable)) lista.unshift({ label: f.responsable_nombre ?? f.responsable, value: f.responsable })
	return lista
})
function elegir(e: Event) {
	const entrada = e.target as HTMLInputElement
	emit("archivos", [...(entrada.files ?? [])])
	entrada.value = ""
}
</script>

<template>
	<PanelLateral
		:titulo="`${fila.codigo} · Criterio ${criterio.codigo}`"
		:subtitulo="criterio.denominacion"
		:retener="ocupado || cambiada || Boolean(enlace.trim())"
		@cerrar="emit('cerrar')"
	>
		<p class="m-0 rounded-control bg-superficie-2 p-3 text-sm text-tinta">{{ fila.descripcion }}</p>

		<section class="grid gap-2" aria-labelledby="t-avance">
			<h2 id="t-avance" class="m-0 text-base font-bold text-tinta">Avance</h2>
			<template v-if="editable">
				<div class="flex flex-wrap items-center gap-2">
					<label class="flex items-center gap-1 text-sm text-tinta-suave">
						<span class="sr-only">Avance en porcentaje</span>
						<input
							v-model="avance"
							type="number"
							min="0"
							max="100"
							inputmode="decimal"
							:disabled="noAplica"
							class="w-20 rounded-control border border-borde bg-superficie px-3 py-2 text-right [font-family:inherit] tabular-nums disabled:text-tinta-tenue"
						/>
						%
					</label>
					<UButton
						v-for="n in [0, 25, 50, 75, 100]"
						:key="n"
						size="sm"
						color="neutral"
						:variant="Number(avance) === n && String(avance) !== '' ? 'solid' : 'outline'"
						:label="String(n)"
						:disabled="noAplica"
						@click="avance = String(n)"
					/>
				</div>
				<label class="flex items-center gap-2 text-sm text-tinta">
					<input v-model="noAplica" type="checkbox" class="size-4 accent-accion" />
					No aplica a este programa
				</label>
				<p v-if="fueraDeRango" class="m-0 text-sm text-peligro">El avance va de 0 a 100.</p>
				<p v-else-if="ceroSinBrecha" class="m-0 text-sm text-aviso">Para dejar 0 %, escriba abajo la brecha. Sin ella cuenta como «sin valorar».</p>
			</template>
			<p v-else class="m-0 text-sm text-tinta">{{ fila.avance === null ? "" : `${fila.avance} % · ` }}{{ ESTADO[fila.valoracion].nombre }}</p>
		</section>

		<section class="grid gap-2" aria-labelledby="t-archivos">
			<h2 id="t-archivos" class="m-0 text-base font-bold text-tinta">Archivos y enlaces</h2>
			<p v-if="!fila.archivos.length" class="m-0 text-sm text-tinta-suave">Todavía no hay ninguno.</p>
			<ul v-else class="m-0 grid list-none gap-2 p-0">
				<li v-for="a in fila.archivos" :key="a.evidencia" class="flex items-start gap-2 text-sm">
					<component :is="a.es_enlace ? Link : DocumentText" :size="16" class="mt-0.5 shrink-0 text-tinta-tenue" aria-hidden="true" />
					<span class="min-w-0 flex-1">
						<a :href="a.url ?? undefined" target="_blank" rel="noopener" class="break-words text-accion underline">{{ a.titulo }}</a>
						<span class="block text-xs text-tinta-tenue">{{ [fechaCorta(a.fecha), a.por].filter(Boolean).join(" · ") }}</span>
					</span>
					<UButton v-if="editable" size="xs" color="neutral" variant="ghost" :disabled="ocupado" :aria-label="`Quitar ${a.titulo}`" title="Quitar de esta evidencia" @click="emit('quitar', a.evidencia)">
						<template #leading><Trash :size="16" aria-hidden="true" /></template>
					</UButton>
				</li>
			</ul>
			<div v-if="aportable" class="grid gap-3 rounded-control border border-dashed border-borde p-3">
				<div class="flex flex-wrap items-center gap-3">
					<input ref="campo" type="file" multiple class="hidden" @change="elegir" />
					<UButton color="neutral" variant="outline" label="Elegir archivos" :disabled="ocupado" @click="campo?.click()" />
					<span class="text-xs text-tinta-tenue">Hasta {{ limiteMb }} MB cada uno</span>
				</div>
				<div class="grid gap-2">
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">o un enlace <span class="font-normal text-tinta-tenue">(OneDrive, página web…)</span></span>
						<input v-model="enlace" type="url" placeholder="https://…" class="rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
					<div v-if="enlace.trim()" class="flex flex-wrap items-end gap-2">
						<label class="grid min-w-48 flex-1 gap-1 text-sm">
							<span class="font-semibold">Nombre <span class="font-normal text-tinta-tenue">(opcional)</span></span>
							<input v-model="tituloEnlace" type="text" maxlength="140" class="rounded-control border border-borde bg-superficie px-3 py-2" />
						</label>
						<UButton color="neutral" variant="outline" label="Añadir enlace" :disabled="ocupado" @click="emit('enlace', enlace.trim(), tituloEnlace.trim())" />
					</div>
				</div>
			</div>
		</section>

		<section class="grid gap-3" aria-labelledby="t-brecha">
			<h2 id="t-brecha" class="m-0 text-base font-bold text-tinta">Brecha y mejora</h2>
			<template v-if="editable">
				<label class="grid gap-1 text-sm">
					<span class="font-semibold">Observación o brecha <span class="font-normal text-tinta-tenue">(qué falta)</span></span>
					<textarea v-model="observacion" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
				</label>
				<label class="grid gap-1 text-sm">
					<span class="font-semibold">Acción de mejora propuesta <span class="font-normal text-tinta-tenue">(qué se hará)</span></span>
					<textarea v-model="accion" rows="3" class="rounded-control border border-borde bg-superficie px-3 py-2" />
				</label>
				<div class="flex flex-wrap gap-4">
					<label class="grid min-w-56 flex-1 gap-1 text-sm">
						<span class="font-semibold">Responsable</span>
						<USelect v-model="responsable" :items="opciones" placeholder="Sin asignar">
							<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						</USelect>
					</label>
					<label class="grid gap-1 text-sm">
						<span class="font-semibold">Plazo</span>
						<input v-model="plazo" type="date" class="w-44 rounded-control border border-borde bg-superficie px-3 py-2" />
					</label>
				</div>
			</template>
			<dl v-else class="m-0 grid gap-2 text-sm">
				<div><dt class="font-semibold">Observación o brecha</dt><dd class="m-0 whitespace-pre-line text-tinta-suave">{{ fila.observacion || "—" }}</dd></div>
				<div><dt class="font-semibold">Acción de mejora propuesta</dt><dd class="m-0 whitespace-pre-line text-tinta-suave">{{ fila.accion_mejora || "—" }}</dd></div>
				<div><dt class="font-semibold">Responsable y plazo</dt><dd class="m-0 text-tinta-suave">{{ fila.responsable_nombre ?? "—" }} · {{ fechaCorta(fila.plazo) }}</dd></div>
			</dl>
		</section>
		<p v-if="error" role="alert" class="m-0 text-sm text-peligro">{{ error }}</p>

		<template #pie>
			<UButton color="neutral" variant="ghost" :label="cambiada ? 'Descartar' : 'Cerrar'" :disabled="ocupado" @click="emit('cerrar')" />
			<template v-if="editable">
				<UButton color="neutral" variant="outline" label="Guardar" :loading="ocupado" :disabled="ocupado || !cambiada || fueraDeRango" @click="emit('guardar', cambios, false)" />
				<UButton v-if="haySiguiente" :label="cambiada ? 'Guardar y siguiente' : 'Siguiente'" :disabled="ocupado || fueraDeRango" @click="emit('guardar', cambios, true)" />
			</template>
		</template>
	</PanelLateral>
</template>

<script setup lang="ts">
// Subir una carpeta entera: se ve a qué criterio y evidencia va cada archivo, se corrige y recién entonces se sube.
import { ArrowDown2, FolderUp } from "reicon-vue"
import { computed, ref } from "vue"
import { api, type CambioMatriz, ErrorApi, type MatrizEvidencias } from "../api"
import PanelLateral from "../componentes/PanelLateral.vue"
import { segun } from "../texto"
import { type Descarte, proponer } from "./carpeta"

const props = defineProps<{ matriz: MatrizEvidencias; sede: string | null; sedes: string[]; programa: string }>()
const emit = defineEmits<{ cerrar: []; cambio: [cambio: CambioMatriz] }>()

interface Fila {
	archivo: File
	ruta: string
	destino: string // «valoración|fila», vacío = sin destino
	subir: boolean
	descarte: Descarte | null
	estado: "listo" | "subiendo" | "subido" | "error"
	error: string
}
const filas = ref<Fila[]>([])
const basura = ref(0)
const subiendo = ref(false)
const parar = ref(false)
const campo = ref<HTMLInputElement | null>(null)

const opciones = computed(() =>
	props.matriz.criterios.flatMap((c) =>
		c.evidencias.map((e) => ({ label: `${c.codigo} · ${e.codigo} · ${e.descripcion}`, value: `${c.valoracion}|${e.fila}` })),
	),
)
function elegir(e: Event) {
	const entrada = e.target as HTMLInputElement
	const todas = [...(entrada.files ?? [])].map((archivo): Fila => {
		const ruta = archivo.webkitRelativePath || archivo.name
		const { destino, descarte } = proponer({ ruta, bytes: archivo.size }, props.matriz, props.sede, props.sedes)
		const valor = destino ? `${destino.valoracion}|${destino.fila}` : ""
		return { archivo, ruta, destino: valor, subir: Boolean(valor) && !descarte, descarte, estado: "listo", error: "" }
	})
	basura.value = todas.filter((f) => f.descarte === "basura").length
	filas.value = todas
		.filter((f) => f.descarte !== "basura")
		.sort((a, b) => a.ruta.localeCompare(b.ruta, "es", { numeric: true }))
	entrada.value = ""
}
const elegidas = computed(() => filas.value.filter((f) => f.subir && f.destino && f.estado !== "subido"))
const subidas = computed(() => filas.value.filter((f) => f.estado === "subido").length)
const sinDestino = computed(() => filas.value.filter((f) => !f.destino && f.descarte !== "grande").length)
const otraSede = computed(() => filas.value.filter((f) => f.descarte === "otra_sede").length)

function destinar(f: Fila, valor: string) {
	f.destino = valor
	f.subir = Boolean(valor) && f.descarte !== "grande"
}
async function subir() {
	subiendo.value = true
	parar.value = false
	// De uno en uno: dos archivos del mismo criterio escriben el mismo registro.
	for (const f of [...elegidas.value]) {
		if (parar.value) break
		f.estado = "subiendo"
		f.error = ""
		const [valoracion = "", fila = ""] = f.destino.split("|")
		try {
			emit("cambio", await api.aportarArchivo(valoracion, fila, f.archivo))
			f.estado = "subido"
		} catch (e) {
			f.estado = "error"
			f.error = e instanceof ErrorApi ? e.message : "No se pudo subir."
		}
	}
	subiendo.value = false
}
const nombre = (ruta: string) => ruta.split("/").at(-1)
const carpeta = (ruta: string) => ruta.split("/").slice(0, -1).join(" › ")
</script>

<template>
	<PanelLateral titulo="Subir una carpeta" :subtitulo="programa" ancho="amplio" :retener="subiendo || elegidas.length > 0" @cerrar="emit('cerrar')">
		<input ref="campo" type="file" webkitdirectory multiple class="hidden" @change="elegir" />
		<div v-if="!filas.length" class="grid gap-3 text-sm text-tinta">
			<p class="m-0">
				Elija la carpeta donde tiene ordenadas sus evidencias. El sistema lee el nombre de cada carpeta y propone a qué criterio y evidencia
				va cada archivo. Usted lo revisa antes de subir nada.
			</p>
			<div class="rounded-control bg-superficie-2 p-3">
				<p class="m-0 font-semibold">Nombres que reconoce</p>
				<ul class="m-0 mt-1 pl-5 text-tinta-suave">
					<li>ESTANDAR 1 › <strong>C1.2. EV2.</strong> Hoja de vida</li>
					<li><strong>E4</strong> › <strong>EV20</strong></li>
					<li><strong>Criterio 2.7</strong></li>
				</ul>
			</div>
			<p v-if="basura" class="m-0 text-tinta-suave">La carpeta elegida no tiene documentos.</p>
			<div>
				<UButton label="Elegir carpeta" @click="campo?.click()">
					<template #leading><FolderUp :size="18" aria-hidden="true" /></template>
				</UButton>
			</div>
		</div>
		<template v-else>
			<p class="m-0 text-sm text-tinta" aria-live="polite">
				{{ filas.length }} {{ segun(filas.length, "archivo", "archivos") }}: {{ filas.length - sinDestino }} con su evidencia reconocida<template v-if="sinDestino">
					y {{ sinDestino }} por indicar</template
				>.
				<template v-if="otraSede"> {{ otraSede }} {{ segun(otraSede, "parece", "parecen") }} de otra sede y {{ segun(otraSede, "queda", "quedan") }} sin marcar.</template>
			</p>
			<ul class="m-0 grid list-none gap-0 p-0">
				<li v-for="f in filas" :key="f.ruta" class="grid gap-2 border-b border-borde/60 py-3 text-sm sm:grid-cols-[auto_1fr_minmax(0,19rem)] sm:items-start">
					<input v-model="f.subir" type="checkbox" class="mt-1 size-4 accent-accion" :aria-label="`Subir ${nombre(f.ruta)}`" :disabled="!f.destino || f.descarte === 'grande' || subiendo || f.estado === 'subido'" />
					<span class="min-w-0">
						<span class="block break-words font-medium text-tinta">{{ nombre(f.ruta) }}</span>
						<span class="block break-words text-xs text-tinta-tenue">{{ carpeta(f.ruta) }}</span>
						<span v-if="f.estado === 'subido'" class="text-xs font-semibold text-exito">Subido</span>
						<span v-else-if="f.estado === 'subiendo'" class="text-xs font-semibold text-info">Subiendo…</span>
						<span v-else-if="f.estado === 'error'" class="text-xs font-semibold text-peligro">{{ f.error }}</span>
						<span v-else-if="f.descarte === 'grande'" class="text-xs font-semibold text-peligro">Supera {{ matriz.limite_mb }} MB: súbalo como enlace</span>
						<span v-else-if="f.descarte === 'otra_sede'" class="text-xs font-semibold text-aviso">Parece de otra sede</span>
						<span v-else-if="!f.destino" class="text-xs font-semibold text-aviso">Indique a qué evidencia va</span>
					</span>
					<USelectMenu
						:model-value="f.destino || undefined"
						:items="opciones"
						value-key="value"
						placeholder="Elegir evidencia"
						:search-input="{ placeholder: 'Buscar criterio o evidencia' }"
						:disabled="subiendo || f.estado === 'subido' || f.descarte === 'grande'"
						class="w-full"
						:aria-label="`Evidencia de ${nombre(f.ruta)}`"
						@update:model-value="destinar(f, String($event ?? ''))"
					>
						<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
						<template #empty>Sin coincidencias</template>
					</USelectMenu>
				</li>
			</ul>
		</template>

		<template #pie>
			<p v-if="filas.length" class="m-0 mr-auto self-center text-sm text-tinta-suave" aria-live="polite">
				{{ subidas ? `${subidas} ${segun(subidas, "subido", "subidos")}. ` : "" }}{{ elegidas.length ? `${elegidas.length} por subir` : subidas ? "Ahora indique el avance de cada evidencia." : "" }}
			</p>
			<UButton v-if="subiendo" color="neutral" variant="ghost" label="Detener" @click="parar = true" />
			<UButton v-else color="neutral" variant="ghost" label="Cerrar" @click="emit('cerrar')" />
			<UButton v-if="filas.length && !subiendo" color="neutral" variant="outline" label="Otra carpeta" @click="campo?.click()" />
			<UButton v-if="filas.length" :label="`Subir ${elegidas.length || ''}`" :loading="subiendo" :disabled="subiendo || !elegidas.length" @click="subir" />
		</template>
	</PanelLateral>
</template>

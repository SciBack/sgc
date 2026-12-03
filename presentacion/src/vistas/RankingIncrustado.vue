<script setup lang="ts">
// El ranking de programas, solo, para incrustarlo en la portada del área de Acreditación del Desk (un Custom
// HTML Block con un iframe a /sgc/acreditacion/ranking). La DPGC quiere ver «rapidito», al entrar al área, qué
// programas están listos (reunión del 3-dic-2026). Misma API y mismos permisos que el tablero.
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from "vue"
import { api, ErrorApi, type Tablero } from "../api"
import EstadoFase from "../componentes/EstadoFase.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import Grafico from "../graficos/Grafico.vue"
import * as g from "../graficos/opciones"

const datos = ref<Tablero | null>(null)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)
const raiz = ref<HTMLElement | null>(null)

const iniciadas = computed(() => datos.value?.programas.filter((p) => p.iniciada) ?? [])
const porAvance = computed(() => [...iniciadas.value].sort((a, b) => b.avance - a.avance))
// Compacto según el sitio que le da la portada, no según la ventana: el iframe puede ser estrecho en pantalla ancha.
const compacto = ref(false)
const ranking = computed(() =>
	datos.value && colores.value
		? g.rankingProgramas(iniciadas.value, datos.value.umbrales, colores.value, undefined, compacto.value)
		: null,
)
const alto = computed(() => `${Math.max(9, iniciadas.value.length * 2.2 + 3)}rem`)

// Cada programa abre su vista en el tablero, en otra pestaña: dentro del Desk no hay sitio para ella.
function abrir(indice: number) {
	const p = porAvance.value[indice]
	if (p) window.open(`/sgc/acreditacion/${encodeURIComponent(p.autoevaluacion)}`, "_blank", "noopener")
}

// La portada ajusta el alto del iframe a lo que ocupa el ranking (mismo origen; el bloque escucha este mensaje).
let observador: ResizeObserver | null = null
function avisarAlto() {
	if (raiz.value) compacto.value = raiz.value.clientWidth < 560
	if (window.parent !== window && raiz.value) {
		window.parent.postMessage({ sgcAltura: raiz.value.scrollHeight }, window.location.origin)
	}
}

onMounted(async () => {
	colores.value = leerColores()
	observador = new ResizeObserver(avisarAlto)
	if (raiz.value) observador.observe(raiz.value)
	try {
		datos.value = await api.tablero()
	} catch (e) {
		error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el ranking."
	}
})
onBeforeUnmount(() => observador?.disconnect())
</script>

<template>
	<section ref="raiz" class="bg-superficie p-1" aria-label="Avance por programa">
		<div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
			<div class="flex flex-wrap gap-3">
				<EstadoFase fase="Lista para presentarse" />
				<EstadoFase fase="Brecha básica superada" />
				<EstadoFase fase="Cerrando brechas" />
			</div>
			<p v-if="datos" class="m-0 text-xs text-tinta-tenue">
				líneas: brecha básica ({{ datos.umbrales.brecha_basica ?? 50 }} %) y evaluación externa ({{ datos.umbral }} %) ·
				pulsa un programa para abrirlo
			</p>
		</div>
		<p v-if="error" class="m-0 mt-3 text-sm text-tinta-suave">{{ error }}</p>
		<p v-else-if="datos && !iniciadas.length" class="m-0 mt-3 text-sm text-tinta-suave">
			Todavía no hay autoevaluaciones en curso: el ranking aparece cuando un programa inicia la suya.
		</p>
		<Grafico
			v-else-if="ranking"
			class="mt-2"
			:opciones="ranking"
			:alto="alto"
			descripcion="Avance de cada programa en curso, de mayor a menor, coloreado por su fase"
			@clic="abrir"
		/>
		<USkeleton v-else class="mt-2 h-40 rounded-panel" />
	</section>
</template>

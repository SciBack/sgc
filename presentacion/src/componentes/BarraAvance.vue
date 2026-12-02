<script setup lang="ts">
// Barra de avance con la línea del umbral de la evaluación externa: la «barrita que se va acercando».
// Se dibuja con HTML (sin librería de gráficos): es una sola medida por fila.
import { computed } from "vue"
import type { Valoracion } from "../api"

const props = defineProps<{ avance: number; valoracion: Valoracion; umbral: number; etiqueta: string }>()
const relleno = computed(
	() =>
		({
			Logrado: "bg-relleno-exito",
			"En proceso": "bg-relleno-aviso",
			"No logrado": "bg-relleno-peligro",
			"Sin empezar": "bg-tinta-tenue",
		})[props.valoracion],
)
const escala = computed(() => Math.min(Math.max(props.avance, 0), 100) / 100)
</script>

<template>
	<div
		role="meter"
		:aria-label="etiqueta"
		aria-valuemin="0"
		aria-valuemax="100"
		:aria-valuenow="avance"
		:aria-valuetext="`${avance} %, ${valoracion}`"
		class="relative h-2.5 w-full overflow-hidden rounded-full bg-superficie-3"
	>
		<div
			class="barra h-full w-full origin-left rounded-full"
			:class="relleno"
			:style="{ transform: `scaleX(${escala})` }"
		/>
		<div
			class="absolute inset-y-0 w-0.5 bg-tinta"
			:style="{ left: `${umbral}%` }"
			:title="`Evaluación externa: ${umbral} %`"
			aria-hidden="true"
		/>
	</div>
</template>

<style scoped>
.barra {
	transition: transform var(--duration-slow) var(--ease-out);
}
</style>

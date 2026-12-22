<script setup lang="ts">
// El panel lateral de las pantallas de auditoría (1.25.0). Dentro de la portada del Desk la vista va en un marco tan
// alto como su contenido: ahí «toda la ventana» sería todo el marco y los botones quedarían fuera de la vista. Por eso
// el panel se coloca sobre la parte del marco que se está viendo, y la sigue al desplazarse.
import { onBeforeUnmount, onMounted, ref } from "vue"

const props = defineProps<{ titulo: string; subtitulo?: string; ancho?: "normal" | "amplio"; /** Con cambios sin guardar no se cierra al pulsar fuera. */ retener?: boolean }>()
const emit = defineEmits<{ cerrar: [] }>()
const panel = ref<HTMLElement | null>(null)
const zona = ref<{ top: string; height: string } | undefined>()

const CABECERA = 56 // la barra del Desk, que tapa lo de arriba
function ubicar() {
	const marco = window.frameElement?.getBoundingClientRect()
	if (!marco) return
	const arriba = Math.max(marco.top, CABECERA)
	const abajo = Math.min(marco.bottom, window.parent.innerHeight)
	zona.value = { top: `${arriba - marco.top}px`, height: `${Math.max(abajo - arriba, 320)}px` }
}
let anterior: HTMLElement | null = null
onMounted(() => {
	anterior = document.activeElement as HTMLElement | null
	panel.value?.focus({ preventScroll: true })
	if (window.parent === window) return
	ubicar()
	window.parent.addEventListener("scroll", ubicar, true)
	window.parent.addEventListener("resize", ubicar)
})
onBeforeUnmount(() => {
	anterior?.focus?.({ preventScroll: true })
	if (window.parent === window) return
	window.parent.removeEventListener("scroll", ubicar, true)
	window.parent.removeEventListener("resize", ubicar)
})
const fuera = () => {
	if (!props.retener) emit("cerrar")
}
</script>

<template>
	<div class="fixed inset-0 z-50 bg-tinta/30" @click.self="fuera" @keydown.esc="fuera">
		<aside
			ref="panel"
			tabindex="-1"
			class="panel absolute right-0 top-0 flex h-full w-full flex-col bg-superficie shadow-xl outline-none"
			:class="ancho === 'amplio' ? 'max-w-3xl' : 'max-w-xl'"
			:style="zona"
			role="dialog"
			aria-modal="true"
			aria-labelledby="titulo-panel"
		>
			<header class="border-b border-borde px-5 py-4">
				<p id="titulo-panel" class="m-0 text-lg font-bold text-tinta">{{ titulo }}</p>
				<p v-if="subtitulo" class="m-0 text-sm text-tinta-suave">{{ subtitulo }}</p>
			</header>
			<div class="flex min-h-0 flex-1 flex-col gap-4 overflow-auto p-5"><slot /></div>
			<footer class="flex flex-wrap justify-end gap-2 border-t border-borde px-5 py-4"><slot name="pie" /></footer>
		</aside>
	</div>
</template>

<style scoped>
.panel {
	transition: transform 220ms var(--ease-out), opacity 220ms var(--ease-out);
}
@starting-style {
	.panel {
		transform: translateX(24px);
		opacity: 0;
	}
}
</style>

<script setup lang="ts">
// Una cifra del panel de la DPGC que lleva a la bandeja ya filtrada (como en el sistema de auditoría de la DPGC).
defineProps<{ etiqueta: string; valor: number; nota?: string; borde: string; alerta?: boolean; cargando?: boolean }>()
defineEmits<{ abrir: [] }>()
</script>

<template>
	<button
		type="button"
		class="cifra grid min-w-0 content-start gap-0.5 rounded-panel border border-l-4 border-borde bg-superficie p-4 text-left"
		:class="borde"
		@click="$emit('abrir')"
	>
		<span class="text-xs font-semibold text-tinta-suave">{{ etiqueta }}</span>
		<USkeleton v-if="cargando" class="mt-1 h-8 w-12" />
		<span v-else class="font-display text-3xl font-bold tabular-nums leading-tight" :class="alerta ? 'text-peligro' : 'text-tinta'">
			{{ valor }}
		</span>
		<span v-if="nota" class="text-xs text-tinta-tenue">{{ nota }}</span>
	</button>
</template>

<style scoped>
.cifra {
	transition: background-color var(--duration-fast) var(--ease-out), transform 160ms var(--ease-out);
}
.cifra:hover {
	background: var(--color-superficie-3);
}
.cifra:active {
	transform: scale(0.98);
}
</style>

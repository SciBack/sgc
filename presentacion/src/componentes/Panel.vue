<script setup lang="ts">
// Un panel del tablero: título, nota y el gráfico o la lista.
defineProps<{ titulo: string; nota?: string; id: string }>()
</script>

<template>
	<section class="min-w-0 rounded-panel border border-borde bg-superficie p-5" :aria-labelledby="id">
		<header class="mb-3 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
			<div class="min-w-0">
				<h2 :id="id" class="m-0 font-display text-base font-bold tracking-tight text-tinta">{{ titulo }}</h2>
				<p v-if="nota" class="m-0 mt-0.5 text-xs text-tinta-tenue">{{ nota }}</p>
			</div>
			<slot name="accion" />
		</header>
		<slot />
	</section>
</template>

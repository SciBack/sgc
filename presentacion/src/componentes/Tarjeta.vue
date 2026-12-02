<script setup lang="ts">
// Una cifra del tablero, con su icono y lo que significa.
import type { Component } from "vue"

defineProps<{ etiqueta: string; valor?: number | string; sufijo?: string; nota?: string; icono: Component; cargando?: boolean }>()
</script>

<template>
	<div class="flex min-w-0 items-start gap-4 rounded-panel border border-borde bg-superficie p-5">
		<span class="grid size-10 shrink-0 place-items-center rounded-control bg-superficie-3 text-tinta-suave" aria-hidden="true">
			<component :is="icono" :size="20" />
		</span>
		<div class="min-w-0">
			<p class="m-0 text-xs font-semibold text-tinta-suave">{{ etiqueta }}</p>
			<USkeleton v-if="cargando" class="mt-2 h-8 w-16" />
			<p v-else class="m-0 mt-0.5 font-display text-3xl font-bold tabular-nums leading-tight text-tinta">
				{{ valor }}<span v-if="sufijo" class="text-base font-semibold text-tinta-tenue"> {{ sufijo }}</span>
			</p>
			<p v-if="nota" class="m-0 mt-0.5 text-xs text-tinta-tenue">{{ nota }}</p>
		</div>
	</div>
</template>

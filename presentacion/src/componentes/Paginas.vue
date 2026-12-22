<script setup lang="ts">
// Paso de página de las tablas largas (1.26.0): qué se está viendo y los dos botones.
import { ArrowLeft2, ArrowRight2 } from "reicon-vue"

defineProps<{ pagina: number; paginas: number; total: number; porPagina: number; cargando?: boolean }>()
defineEmits<{ ir: [pagina: number] }>()
</script>

<template>
	<nav v-if="paginas > 1" class="flex flex-wrap items-center justify-between gap-3 text-sm text-tinta-suave" aria-label="Páginas">
		<span class="tabular-nums">{{ (pagina - 1) * porPagina + 1 }}–{{ Math.min(pagina * porPagina, total) }} de {{ total }}</span>
		<div class="flex items-center gap-2">
			<UButton size="sm" color="neutral" variant="outline" label="Anterior" :disabled="pagina <= 1 || cargando" @click="$emit('ir', pagina - 1)">
				<template #leading><ArrowLeft2 :size="16" aria-hidden="true" /></template>
			</UButton>
			<span class="tabular-nums">Página {{ pagina }} de {{ paginas }}</span>
			<UButton size="sm" color="neutral" variant="outline" label="Siguiente" :disabled="pagina >= paginas || cargando" @click="$emit('ir', pagina + 1)">
				<template #trailing><ArrowRight2 :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>
	</nav>
</template>

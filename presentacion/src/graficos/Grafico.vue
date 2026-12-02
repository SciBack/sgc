<script setup lang="ts">
// Un gráfico de la capa. Recibe la configuración ya construida (opciones.ts) y una descripción para quien
// no ve el gráfico; reenvía los clics para filtrar el tablero.
import VChart from "vue-echarts"
import type { Opciones } from "./opciones"
import "./echarts"

defineProps<{ opciones: Opciones; descripcion: string; alto?: string }>()
const emit = defineEmits<{ clic: [indice: number, valor: unknown] }>()
</script>

<template>
	<div role="img" :aria-label="descripcion" :style="{ height: alto ?? '18rem' }" class="w-full">
		<VChart
			:option="opciones"
			autoresize
			class="h-full w-full"
			@click="(p: { dataIndex: number; value: unknown }) => emit('clic', p.dataIndex, p.value)"
		/>
	</div>
</template>

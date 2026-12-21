<script setup lang="ts">
// Seguimiento de lo que dejó la auditoría: hallazgos por estado y no conformidades que siguen abiertas.
// El tratamiento (análisis de causas, acciones, eficacia) vive en Mejora continua.
import type { Seguimiento } from "../api"
import Panel from "./Panel.vue"

defineProps<{ seguimiento: Seguimiento }>()
defineEmits<{ ver: [] }>()
const TONO: Record<string, string> = {
	Abierto: "bg-relleno-aviso/25 text-aviso",
	"Escalado a NC": "bg-info/15 text-info",
	Cerrado: "bg-relleno-exito/25 text-exito",
}
</script>

<template>
	<Panel id="titulo-seguimiento" titulo="Seguimiento" nota="hallazgos de las auditorías · la no conformidad se trata en Mejora continua">
		<template #accion>
			<UButton color="neutral" variant="ghost" size="sm" label="Ver todo" @click="$emit('ver')" />
		</template>
		<p v-if="!seguimiento.total" class="m-0 text-sm text-tinta-suave">
			Sin hallazgos todavía. Se crean desde las listas de verificación con «No cumple» o «Parcial».
		</p>
		<div v-else class="flex flex-wrap items-center gap-2">
			<span
				v-for="(n, estado) in seguimiento.por_estado"
				:key="estado"
				class="rounded-full px-2.5 py-0.5 text-xs font-semibold"
				:class="TONO[estado] ?? 'bg-superficie-3 text-tinta-suave'"
			>
				{{ estado }}: {{ n }}
			</span>
			<span v-if="seguimiento.nc_abiertas" class="text-sm text-tinta-suave">
				· {{ seguimiento.nc_abiertas }} no conformidad(es) en tratamiento
			</span>
		</div>
	</Panel>
</template>

<script setup lang="ts">
// El estado siempre va escrito: el color solo lo acompaña (método SciBack §2.3).
import { computed } from "vue"
import type { Valoracion } from "../api"

const props = defineProps<{ valoracion: Valoracion }>()
const color = computed(
	() =>
		({
			Logrado: "bg-relleno-exito",
			"En proceso": "bg-relleno-aviso",
			"No logrado": "bg-relleno-peligro",
			"Sin empezar": "bg-tinta-tenue",
		})[props.valoracion],
)
</script>

<template>
	<span class="inline-flex items-center gap-1.5 text-xs font-bold text-tinta-suave">
		<span class="size-2 shrink-0 rounded-full" :class="color" aria-hidden="true" />
		{{ valoracion }}
	</span>
</template>

<script setup lang="ts">
// La fase siempre va escrita: el color solo la acompaña (método SciBack §2.3).
import { computed } from "vue"
import type { Fase } from "../api"

const props = defineProps<{ fase: Fase }>()
const color = computed(
	() =>
		({
			"Lista para presentarse": "bg-relleno-exito",
			"Brecha básica superada": "bg-relleno-aviso",
			"Cerrando brechas": "bg-relleno-peligro",
			"Sin empezar": "bg-tinta-tenue",
		})[props.fase],
)
</script>

<template>
	<span class="inline-flex items-center gap-1.5 text-xs font-bold text-tinta-suave">
		<span class="size-2 shrink-0 rounded-full" :class="color" aria-hidden="true" />
		{{ fase }}
	</span>
</template>

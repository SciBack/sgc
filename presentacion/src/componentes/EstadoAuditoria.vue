<script setup lang="ts">
import type { EstadoAuditoria } from "../api"
import { NOMBRE_ESTADO, TONO_ESTADO } from "../auditoria/comun"

defineProps<{ estado: EstadoAuditoria; devuelta?: boolean }>()
</script>

<template>
	<span
		class="inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold"
		:class="devuelta ? 'bg-relleno-aviso/25 text-aviso' : TONO_ESTADO[estado]"
	>
		{{ devuelta ? "Devuelta" : NOMBRE_ESTADO[estado] }}
	</span>
</template>

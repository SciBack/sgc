<script setup lang="ts">
// Las pantallas del módulo de Auditoría, siempre a la vista (1.24.0): en el sistema de la DPGC el menú acompaña a cada
// pantalla. Lo que vive en el Desk (programas, informes, hallazgos) se abre allí.
import { Export } from "reicon-vue"
import { computed, onMounted } from "vue"
import { useRoute } from "vue-router"
import { enDesk } from "../api"
import { irAlDesk, usarPerfilAuditoria } from "../auditoria/comun"

// Quién mira decide las pantallas; se pide una vez y lo comparten todas (el servidor vuelve a comprobarlo en cada una).
const props = defineProps<{ /** El inicio ya trae el perfil: no hace falta pedirlo aparte. */ conDatos?: boolean }>()
const { dpgc, porVerificar, cargar } = usarPerfilAuditoria()
onMounted(() => {
	if (!props.conDatos) cargar()
})
const ruta = useRoute()
const incrustado = computed(() => Boolean(ruta.meta.incrustado))

const VISTAS = [
	{ clave: "inicio", nombre: "Inicio", portada: "auditoria-resumen", suelta: "auditoria-inicio", dpgc: false },
	{ clave: "bandeja", nombre: "Auditorías", portada: "auditoria-bandeja-portada", suelta: "auditoria-bandeja", dpgc: false },
	{ clave: "verificacion", nombre: "Verificación y cierre", portada: "auditoria-verificacion-portada", suelta: "auditoria-verificacion", dpgc: true },
	{ clave: "resultados", nombre: "Resultados por proceso", portada: "auditoria-resultados-portada", suelta: "auditoria-resultados", dpgc: true },
	{ clave: "carga", nombre: "Carga de auditores", portada: "auditoria-carga-portada", suelta: "auditoria-carga", dpgc: true },
]
const vistas = computed(() =>
	VISTAS.filter((v) => dpgc.value || !v.dpgc).map((v) => ({ ...v, destino: incrustado.value ? v.portada : v.suelta,
		// La DPGC entra a todas; el auditor, a lo que tiene por atender (el grupo por defecto).
		query: v.clave === "bandeja" && dpgc.value ? { grupo: "todas" } : undefined,
	})),
)
const DESK = [
	{ nombre: "Programación", ruta: enDesk.programasDeAuditoria },
	{ nombre: "Informes", ruta: enDesk.informesDeAuditoria },
	{ nombre: "Hallazgos", ruta: enDesk.hallazgos },
]
</script>

<template>
	<nav aria-label="Pantallas de auditoría" class="flex flex-wrap items-center gap-1 rounded-panel border border-borde bg-superficie p-1.5">
		<RouterLink
			v-for="v in vistas"
			:key="v.clave"
			:to="{ name: v.destino, query: v.query }"
			class="enlace inline-flex min-h-9 items-center gap-2 rounded-control px-3 text-sm font-semibold no-underline"
			:class="ruta.name === v.destino ? 'bg-tinta text-superficie' : 'text-tinta-suave'"
			:aria-current="ruta.name === v.destino ? 'page' : undefined"
		>
			{{ v.nombre }}
			<span
				v-if="v.clave === 'verificacion' && porVerificar"
				class="rounded-full bg-relleno-aviso px-1.5 text-xs font-bold tabular-nums text-tinta"
				:aria-label="`${porVerificar} por verificar`"
			>{{ porVerificar }}</span>
		</RouterLink>
		<span class="mx-1 hidden h-5 w-px bg-borde sm:block" aria-hidden="true" />
		<button
			v-for="d in DESK"
			:key="d.nombre"
			type="button"
			class="enlace inline-flex min-h-9 items-center gap-1.5 rounded-control px-3 text-sm font-semibold text-tinta-suave"
			@click="irAlDesk(d.ruta)"
		>
			{{ d.nombre }}<Export :size="14" class="text-tinta-tenue" aria-hidden="true" />
		</button>
	</nav>
</template>

<style scoped>
.enlace {
	transition: background-color var(--duration-fast) var(--ease-out), color var(--duration-fast) var(--ease-out), transform 160ms var(--ease-out);
}
.enlace:not([aria-current]):hover {
	background: var(--color-superficie-3);
	color: var(--color-tinta);
}
.enlace:active {
	transform: scale(0.98);
}
</style>

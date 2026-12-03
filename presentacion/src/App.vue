<script setup lang="ts">
import { Export } from "reicon-vue"
import { useRoute } from "vue-router"
import { enDesk } from "./api"
import { boot } from "./boot"

// Una vista incrustada en el Desk (el ranking de la portada) va sin cabecera ni márgenes: ya está dentro del SGC.
const ruta = useRoute()
</script>

<template>
	<UApp>
		<RouterView v-if="ruta.meta.incrustado" />
		<div v-else class="min-h-screen">
			<header
				class="sticky top-0 z-10 flex min-h-16 items-center justify-between gap-4 border-b border-borde bg-fondo/95 px-4 backdrop-blur sm:px-8"
			>
				<RouterLink to="/acreditacion" class="flex items-baseline gap-2 text-tinta no-underline">
					<span class="font-display text-lg font-bold tracking-tight">{{ boot.sistema }}</span>
					<span class="hidden text-sm text-tinta-tenue sm:inline">{{ boot.institucion }}</span>
				</RouterLink>
				<div class="flex items-center gap-3">
					<span class="hidden text-sm text-tinta-suave sm:inline">{{ boot.nombre }}</span>
					<UButton :to="enDesk.inicio" color="neutral" variant="outline" label="Abrir el SGC">
						<template #trailing><Export :size="16" aria-hidden="true" /></template>
					</UButton>
				</div>
			</header>
			<main class="mx-auto w-full max-w-(--container-content) px-4 py-8 sm:px-8">
				<RouterView />
			</main>
		</div>
	</UApp>
</template>

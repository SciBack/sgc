<script setup lang="ts">
// Elegir varios de una lista larga (1.26.0): buscador, casillas y «marcar las visibles». Lo marcado se conserva aunque
// el buscador lo oculte, y la cuenta lo dice siempre.
import { Search } from "reicon-vue"
import { computed, ref, useId } from "vue"
import { sinTildes } from "../texto"

export interface OpcionMarcable {
	valor: string
	texto: string
	detalle?: string | null
	/** Por qué conviene mirarla dos veces («sin ficha publicada»). */
	aviso?: string | null
}
const props = defineProps<{ titulo: string; opciones: OpcionMarcable[]; buscar: string; ayuda?: string }>()
const marcadas = defineModel<string[]>({ required: true })
const texto = ref("")
const id = useId()

const visibles = computed(() => {
	const palabras = sinTildes(texto.value).split(/\s+/).filter(Boolean)
	return props.opciones.filter((o) => {
		const donde = sinTildes(`${o.texto} ${o.detalle ?? ""}`)
		return palabras.every((p) => donde.includes(p))
	})
})
const todas = computed(() => visibles.value.length > 0 && visibles.value.every((o) => marcadas.value.includes(o.valor)))
function alternarVisibles() {
	const v = visibles.value.map((o) => o.valor)
	marcadas.value = todas.value ? marcadas.value.filter((m) => !v.includes(m)) : [...new Set([...marcadas.value, ...v])]
}
</script>

<template>
	<fieldset class="m-0 grid min-w-0 gap-2 border-0 p-0">
		<legend class="mb-1 flex w-full items-baseline justify-between gap-2 text-sm font-semibold text-tinta">
			{{ titulo }}
			<span class="text-xs font-normal tabular-nums" :class="marcadas.length ? 'text-accion' : 'text-tinta-tenue'">
				{{ marcadas.length ? `${marcadas.length} elegido${marcadas.length === 1 ? "" : "s"}` : "ninguno" }}
			</span>
		</legend>
		<p v-if="ayuda" class="m-0 text-xs text-tinta-suave">{{ ayuda }}</p>
		<div class="overflow-hidden rounded-control border border-borde">
			<div class="flex items-center gap-2 border-b border-borde bg-superficie-2 px-3 py-1.5">
				<Search :size="16" class="shrink-0 text-tinta-tenue" aria-hidden="true" />
				<label :for="id" class="sr-only">{{ buscar }}</label>
				<input :id="id" v-model="texto" type="search" :placeholder="buscar" class="min-w-0 flex-1 border-0 bg-transparent py-1 text-sm text-tinta outline-none" />
				<button type="button" class="shrink-0 text-xs font-semibold text-accion disabled:text-tinta-tenue" :disabled="!visibles.length" @click="alternarVisibles">
					{{ todas ? "Quitar" : "Marcar" }} {{ visibles.length === opciones.length ? "todos" : `los ${visibles.length}` }}
				</button>
			</div>
			<div class="grid max-h-52 content-start overflow-auto py-1">
				<label
					v-for="o in visibles"
					:key="o.valor"
					class="flex cursor-pointer items-start gap-2 px-3 py-1.5 text-sm hover:bg-superficie-2"
				>
					<input v-model="marcadas" type="checkbox" :value="o.valor" class="mt-1 shrink-0" />
					<span class="min-w-0">
						<span class="block text-tinta">{{ o.texto }}</span>
						<span v-if="o.detalle" class="block text-xs text-tinta-tenue">{{ o.detalle }}</span>
						<span v-if="o.aviso" class="block text-xs text-aviso">{{ o.aviso }}</span>
					</span>
				</label>
				<p v-if="!visibles.length" class="m-0 px-3 py-3 text-sm text-tinta-tenue">Nada coincide con «{{ texto }}».</p>
			</div>
		</div>
	</fieldset>
</template>

<script setup lang="ts">
// Qué se evalúa de un procedimiento en una auditoría (1.28.0): qué registros e indicadores entran, en cuáles la
// evidencia es obligatoria y con qué meta se mide cada indicador. La ficha no cambia: por eso se ve siempre lo que dice.
import { computed } from "vue"
import type { GrupoDeAlcance, PuntoDeAlcance, SentidoMeta } from "../api"
import { resumenDeAlcance, SIGNO } from "../auditoria/alcance"

const grupo = defineModel<GrupoDeAlcance>({ required: true })
const partes = computed(() =>
	[
		{ titulo: "Evidencias", puntos: grupo.value.puntos.filter((p) => p.tipo !== "Indicador") },
		{ titulo: "Indicadores", puntos: grupo.value.puntos.filter((p) => p.tipo === "Indicador") },
	].filter((x) => x.puntos.length),
)
const todos = (puntos: PuntoDeAlcance[]) => puntos.every((p) => p.evalua)
function alternar(puntos: PuntoDeAlcance[]) {
	const v = !todos(puntos)
	for (const p of puntos) p.evalua = v
}
const SENTIDOS = Object.entries(SIGNO) as [SentidoMeta, string][]
const deFicha = (p: PuntoDeAlcance) => (p.origen.sentido ? `${SIGNO[p.origen.sentido]} ${p.origen.valor_meta}` : "")
const otraMeta = (p: PuntoDeAlcance) => Number(p.valor_meta) !== Number(p.origen.valor_meta) || p.sentido !== p.origen.sentido
</script>

<template>
	<div class="grid gap-3">
		<p class="m-0 text-xs text-tinta-suave" aria-live="polite">
			{{ resumenDeAlcance(grupo) }}. Lo que quite no le aparece al auditor; la {{ grupo.origen === "plantilla" ? "plantilla" : "ficha" }} no cambia.
		</p>
		<div v-for="x in partes" :key="x.titulo" class="overflow-hidden rounded-control border border-borde">
			<div class="flex items-center justify-between gap-2 border-b border-borde bg-superficie-2 px-3 py-1.5">
				<span class="text-sm font-semibold text-tinta">
					{{ x.titulo }}
					<span class="font-normal tabular-nums text-tinta-tenue">{{ x.puntos.filter((p) => p.evalua).length }} de {{ x.puntos.length }}</span>
				</span>
				<button type="button" class="text-xs font-semibold text-accion-texto" @click="alternar(x.puntos)">{{ todos(x.puntos) ? "Quitar todos" : "Marcar todos" }}</button>
			</div>
			<ul class="m-0 grid list-none p-0">
				<li v-for="p in x.puntos" :key="p.clave" class="grid gap-x-4 gap-y-1 border-b border-borde/60 px-3 py-2 text-sm last:border-0 sm:grid-cols-[minmax(0,1fr)_auto]">
					<label class="flex min-w-0 cursor-pointer items-start gap-2">
						<input v-model="p.evalua" type="checkbox" class="mt-1 shrink-0" />
						<span class="min-w-0" :class="p.evalua ? 'text-tinta' : 'text-tinta-tenue line-through'">
							<span class="mr-1 font-mono text-xs text-tinta-tenue">{{ p.codigo }}</span>{{ p.nombre }}
						</span>
					</label>
					<div v-if="p.evalua" class="flex flex-wrap items-center gap-x-4 gap-y-1 pl-6 sm:justify-end sm:pl-0">
						<span v-if="p.tipo === 'Indicador'" class="flex items-center gap-1 text-xs text-tinta-suave">
							Meta
							<select v-model="p.sentido" :aria-label="`Sentido de la meta de ${p.nombre}`" class="rounded-control border border-borde bg-superficie px-1 py-1 text-sm text-tinta">
								<option v-for="[valor, signo] in SENTIDOS" :key="valor" :value="valor">{{ signo }}</option>
							</select>
							<input v-model="p.valor_meta" type="number" step="any" :aria-label="`Meta de ${p.nombre}`" class="w-20 rounded-control border border-borde bg-superficie px-2 py-1 text-right text-sm tabular-nums text-tinta" />
							<span v-if="otraMeta(p)" class="text-aviso">ficha: {{ deFicha(p) }}</span>
						</span>
						<label class="flex cursor-pointer items-center gap-1.5 text-xs text-tinta-suave">
							<input v-model="p.evidencia_obligatoria" type="checkbox" class="shrink-0" /> Evidencia obligatoria
						</label>
					</div>
				</li>
			</ul>
		</div>
	</div>
</template>

<script setup lang="ts">
// Resultados oficiales de auditoría (cerradas o con el informe aprobado), igual que los informes: suma de
// puntos, nunca promedio de porcentajes. Por programa, por tipo de proceso y por modalidad. La barra va en un solo
// color, como en el sistema de la DPGC: el % de registros no se pinta en semáforo.
import type { GrupoResultado, Resultados, UmbralesAuditoria } from "../api"
import { cifra, pct } from "../graficos/formato"
import Panel from "./Panel.vue"

defineProps<{ resultados: Resultados; umbrales: UmbralesAuditoria }>()
const TABLAS: { clave: "por_programa" | "por_tipo" | "por_modalidad"; titulo: string; columna: string }[] = [
	{ clave: "por_programa", titulo: "Por programa de estudios", columna: "Programa" },
	{ clave: "por_tipo", titulo: "Por tipo de proceso", columna: "Tipo" },
	{ clave: "por_modalidad", titulo: "Por modalidad", columna: "Modalidad" },
]
const indicadores = (g: GrupoResultado) =>
	g.indicadores_con_dato ? pct((100 * g.indicadores_en_meta) / g.indicadores_con_dato, 0) : "—"
</script>

<template>
	<section class="grid gap-4" aria-labelledby="titulo-resultados">
		<h3 id="titulo-resultados" class="m-0 font-display text-base font-bold tracking-tight text-tinta">
			Resultados <span class="font-normal text-tinta-suave">(auditorías cerradas, igual que los informes)</span>
		</h3>
		<div v-if="!resultados.auditorias" class="rounded-panel border border-dashed border-borde-fuerte bg-superficie p-6 text-center">
			<p class="m-0 font-semibold text-tinta">Aún no hay resultados oficiales</p>
			<p class="m-0 mt-1 text-sm text-tinta-suave">
				Se muestran cuando hay auditorías cerradas o con el informe aprobado, con el mismo cálculo que los informes.
			</p>
		</div>
		<template v-else>
			<div class="grid grid-cols-2 gap-3 md:grid-cols-4">
				<div class="rounded-panel border border-borde bg-superficie p-4">
					<p class="m-0 text-xs font-semibold text-tinta-suave">Cumplimiento de registros</p>
					<p class="m-0 font-display text-3xl font-bold tabular-nums text-tinta">{{ resultados.cumplimiento === null ? "—" : pct(resultados.cumplimiento) }}</p>
					<p class="m-0 text-xs text-tinta-tenue">{{ cifra(resultados.puntos) }} de {{ cifra(resultados.posibles) }} puntos</p>
				</div>
				<div class="rounded-panel border border-borde bg-superficie p-4">
					<p class="m-0 text-xs font-semibold text-tinta-suave">Indicadores que cumplen meta</p>
					<p class="m-0 font-display text-3xl font-bold tabular-nums text-tinta">{{ indicadores(resultados) }}</p>
					<p class="m-0 text-xs text-tinta-tenue">{{ resultados.indicadores_en_meta }} de {{ resultados.indicadores_con_dato }} con dato</p>
				</div>
				<div class="rounded-panel border border-borde bg-superficie p-4">
					<p class="m-0 text-xs font-semibold text-tinta-suave">Auditorías cerradas</p>
					<p class="m-0 font-display text-3xl font-bold tabular-nums text-exito">{{ resultados.auditorias }}</p>
				</div>
				<div class="rounded-panel border border-borde bg-superficie p-4">
					<p class="m-0 text-xs font-semibold text-tinta-suave">Registros que no cumplen</p>
					<p class="m-0 font-display text-3xl font-bold tabular-nums" :class="resultados.no_conformes ? 'text-peligro' : 'text-tinta-tenue'">
						{{ resultados.no_conformes }}
					</p>
				</div>
			</div>
			<div class="grid gap-4 lg:grid-cols-2">
				<template v-for="t in TABLAS" :key="t.clave">
					<Panel v-if="resultados[t.clave].length" :id="`titulo-${t.clave}`" :titulo="t.titulo">
						<table class="w-full border-collapse text-sm">
							<thead class="text-xs text-tinta-suave">
								<tr>
									<th scope="col" class="py-2 text-left font-semibold">{{ t.columna }}</th>
									<th scope="col" class="py-2 text-right font-semibold">Auditorías</th>
									<th scope="col" class="py-2 pl-4 text-left font-semibold">Registros</th>
									<th scope="col" class="py-2 text-right font-semibold">Indicadores</th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="g in resultados[t.clave]" :key="g.nombre" class="border-t border-borde">
									<th scope="row" class="py-2 text-left font-medium text-tinta">{{ g.nombre }}</th>
									<td class="py-2 text-right tabular-nums text-tinta">{{ g.auditorias }}</td>
									<td class="min-w-44 py-2 pl-4">
										<span v-if="g.cumplimiento === null" class="text-tinta-tenue">—</span>
										<span v-else class="flex items-center gap-2">
											<span class="h-2 flex-1 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
												<span class="block h-full bg-accion" :style="{ width: `${g.cumplimiento}%` }" />
											</span>
											<strong class="w-14 text-right tabular-nums text-tinta">{{ pct(g.cumplimiento) }}</strong>
										</span>
									</td>
									<td class="py-2 text-right tabular-nums text-tinta">{{ indicadores(g) }}</td>
								</tr>
							</tbody>
						</table>
					</Panel>
				</template>
			</div>
		</template>
	</section>
</template>

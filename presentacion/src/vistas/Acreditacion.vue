<script setup lang="ts">
import { Activity, ArrowDown2, ArrowRight2, Award, Chart, CloseCircle, Danger, Layer, Refresh, TaskSquare, TickCircle } from "reicon-vue"
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue"
import { useRouter } from "vue-router"
import { api, ErrorApi, type Juicio, type Programa, type Tablero, type Valoracion } from "../api"
import EstadoFase from "../componentes/EstadoFase.vue"
import EstadoValoracion from "../componentes/EstadoValoracion.vue"
import Panel from "../componentes/Panel.vue"
import Tarjeta from "../componentes/Tarjeta.vue"
import { type Colores, leerColores } from "../graficos/echarts"
import { cifra, pct } from "../graficos/formato"
import Grafico from "../graficos/Grafico.vue"
import * as g from "../graficos/opciones"
import { segun } from "../texto"

const router = useRouter()
const datos = ref<Tablero | null>(null)
const cargando = ref(true)
const error = ref<string | null>(null)
const colores = shallowRef<Colores | null>(null)

// Filtros del servidor (cambian los datos) y programa elegido (solo enfoca los gráficos).
const periodo = ref<string | undefined>()
const sede = ref<string | undefined>()
const facultad = ref<string | undefined>()
const estandar = ref<string | undefined>()
const seleccionado = ref<string | undefined>()
let pedido = 0

async function cargar() {
	const este = ++pedido
	cargando.value = true
	error.value = null
	try {
		const r = await api.tablero({
			periodo: periodo.value,
			sede: sede.value,
			facultad: facultad.value,
			estandar: estandar.value,
		})
		if (este !== pedido) return
		datos.value = r
		if (!r.programas.some((p) => p.iniciada && p.autoevaluacion === seleccionado.value)) seleccionado.value = undefined
	} catch (e) {
		if (este === pedido) error.value = e instanceof ErrorApi ? e.message : "No se pudo cargar el tablero."
	} finally {
		if (este === pedido) cargando.value = false
	}
}

// En pantallas estrechas los nombres de los programas se acortan para dejar sitio a las barras.
const estrecha = window.matchMedia("(max-width: 640px)")
const compacto = ref(estrecha.matches)
const alCambiarAncho = () => (compacto.value = estrecha.matches)

onMounted(() => {
	colores.value = leerColores()
	estrecha.addEventListener("change", alCambiarAncho)
	cargar()
})
onBeforeUnmount(() => estrecha.removeEventListener("change", alCambiarAncho))
watch([periodo, sede, facultad, estandar], cargar)

const iniciadas = computed(() => datos.value?.programas.filter((p) => p.iniciada) ?? [])
const planificadas = computed(() => datos.value?.programas.filter((p) => !p.iniciada) ?? [])
const porAvance = computed(() => [...iniciadas.value].sort((a, b) => b.avance - a.avance))
const programa = computed(() => iniciadas.value.find((p) => p.autoevaluacion === seleccionado.value))
const denominaciones = computed(() => new Map(datos.value?.estandares.map((e) => [e.estandar, e.denominacion]) ?? []))
const nombreEstandar = computed(() => datos.value?.filtros.estandares.find((e) => e.value === estandar.value)?.label)
// El modelo en pantalla, para no confundir este tablero con el de otro ente (3-dic-2026, con la DPGC).
const modelo = computed(() => {
	const m = datos.value?.modelos ?? []
	if (m.length !== 1) return null
	// La versión solo se añade si el nombre no la lleva ya («… del Coneau (2025)» no repite «2025»).
	const { ente, nombre, version } = m[0]
	return { ente, nombre: version && !nombre.includes(version) ? `${nombre} · ${version}` : nombre }
})
const hayFiltros = computed(() => Boolean(periodo.value || sede.value || facultad.value || estandar.value || seleccionado.value))

// Lo que enseñan el velocímetro, la dona y las barras por estándar: un programa o el conjunto.
const foco = computed(() => {
	const d = datos.value
	if (!d) return null
	const p = programa.value
	if (p) {
		return {
			titulo: g.etiquetaPrograma(p),
			avance: p.avance,
			valoracion: p.valoracion,
			juicios: p,
			estandares: p.por_estandar.map((e) => ({ ...e, denominacion: denominaciones.value.get(e.estandar) })),
		}
	}
	return {
		titulo: null,
		avance: d.resumen.promedio,
		valoracion: d.resumen.valoracion,
		juicios: d.resumen,
		estandares: d.estandares,
	}
})

// Las vueltas del ciclo del programa elegido: sus autoevaluaciones iniciadas, de la más antigua a la más reciente.
const evolucion = computed(() => {
	const ps = programa.value?.programa_sede
	return ps ? (datos.value?.evolucion?.[ps] ?? []) : []
})

const faltan = computed(() => (datos.value && foco.value ? Math.max(0, datos.value.umbral - foco.value.avance) : 0))
const criteriosValorados = computed(() => {
	const j = foco.value?.juicios
	return j ? j.logrados + j.en_proceso + j.no_logrados + j.pendientes : 0
})

const opciones = computed(() => {
	const d = datos.value
	const c = colores.value
	const f = foco.value
	if (!d || !c || !f) return null
	return {
		velocimetro: g.velocimetro(f.avance, f.valoracion, d.umbrales, c),
		ranking: g.rankingProgramas(iniciadas.value, d.umbrales, c, seleccionado.value, compacto.value),
		diagnostico: g.valoracionDiagnostica(f.juicios, c),
		calor: g.mapaDeCalor(iniciadas.value, d.umbrales, c, compacto.value),
		evolucion: evolucion.value.length > 1 ? g.evolucionPrograma(evolucion.value, d.umbrales, c) : null,
	}
})
// «promedio de los programas en curso», o «del programa en curso» cuando solo hay uno
const delConjunto = computed(() =>
	segun(iniciadas.value.length, "del programa en curso", "promedio de los programas en curso"),
)
const hayMapa = computed(() => iniciadas.value.some((p) => p.por_estandar.length))
const altoFilas = (n: number) => `${Math.max(12, n * 2.75 + 3)}rem`

function elegirPrograma(indice: number) {
	const p = porAvance.value[indice]
	if (p) seleccionado.value = seleccionado.value === p.autoevaluacion ? undefined : p.autoevaluacion
}
function elegirEstandar(nombre: string) {
	estandar.value = estandar.value === nombre ? undefined : nombre
}

// El programa también se elige en un desplegable, como en el Power BI de la dirección de calidad.
const opcionesPrograma = computed(() =>
	porAvance.value.map((p) => ({ value: p.autoevaluacion, label: g.etiquetaPrograma(p) })),
)

// «Avance del estándar»: de mayor a menor, con su semáforo.
const estandaresOrdenados = computed(() => [...(foco.value?.estandares ?? [])].sort((a, b) => b.avance - a.avance))
const SEMAFORO = {
	Logrado: { icono: TickCircle, color: "text-relleno-exito" },
	"En proceso": { icono: Danger, color: "text-relleno-aviso" },
	"No logrado": { icono: CloseCircle, color: "text-relleno-peligro" },
	"Sin empezar": { icono: CloseCircle, color: "text-tinta-tenue" },
} as const
const RELLENO: Record<Valoracion, string> = {
	Logrado: "bg-relleno-exito",
	"En proceso": "bg-relleno-aviso",
	"No logrado": "bg-relleno-peligro",
	"Sin empezar": "bg-tinta-tenue",
}

// Tabla estándar-criterio: con un programa elegido, el juicio de cada criterio en él.
const filasCriterio = computed(() =>
	(datos.value?.criterios ?? []).map((c) => ({
		...c,
		juicio: programa.value ? (programa.value.por_criterio[c.criterio] ?? "Sin valorar") : undefined,
	})),
)
const COLOR_JUICIO: Record<Juicio, string> = {
	Logrado: "bg-relleno-exito",
	"En proceso": "bg-relleno-aviso",
	"No logrado": "bg-relleno-peligro",
	"No aplica": "bg-borde-fuerte",
	"Sin valorar": "bg-borde-fuerte",
}
function abrirCelda(_indice: number, valor: unknown) {
	const p: Programa | undefined = porAvance.value[(valor as number[])[1]]
	if (p) router.push({ name: "autoevaluacion", params: { autoevaluacion: p.autoevaluacion } })
}
function quitarFiltros() {
	periodo.value = sede.value = facultad.value = estandar.value = seleccionado.value = undefined
}
</script>

<template>
	<section aria-labelledby="titulo-tablero">
		<div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
			<div class="min-w-0">
				<p class="mb-1 text-xs font-bold uppercase tracking-widest text-tinta-tenue">Acreditación</p>
				<h1 id="titulo-tablero" class="m-0 font-display text-2xl font-bold tracking-tight text-tinta sm:text-3xl">
					{{ modelo?.ente ? `Tablero de autoevaluaciones ${modelo.ente}` : "Tablero de autoevaluaciones" }}
				</h1>
				<p v-if="modelo" class="m-0 mt-1 text-sm text-tinta-suave">{{ modelo.nombre }}</p>
			</div>
			<p class="m-0 max-w-xl text-sm text-tinta-suave">
				Un programa se acredita cuando todos sus estándares están logrados. Pulsa un programa o un estándar
				para enfocar el tablero en él.
			</p>
		</div>

		<!-- Filtros -->
		<div class="mt-6 flex flex-wrap items-end gap-3" role="search" aria-label="Filtrar el tablero">
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Periodo
				<USelect v-model="periodo" :items="datos?.filtros.periodos ?? []" placeholder="Todos" class="w-32" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Sede
				<USelect v-model="sede" :items="datos?.filtros.sedes ?? []" placeholder="Todas" class="w-44" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Facultad
				<USelect v-model="facultad" :items="datos?.filtros.facultades ?? []" placeholder="Todas" class="w-64 max-w-full" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Estándar
				<USelect v-model="estandar" :items="datos?.filtros.estandares ?? []" placeholder="Todos" class="w-72 max-w-full" :disabled="!datos">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<label class="grid gap-1 text-xs font-semibold text-tinta-suave">
				Programa de estudio
				<USelect v-model="seleccionado" :items="opcionesPrograma" placeholder="Todos" class="w-72 max-w-full" :disabled="!opcionesPrograma.length">
					<template #trailing><ArrowDown2 :size="16" aria-hidden="true" /></template>
				</USelect>
			</label>
			<UButton v-if="hayFiltros" color="neutral" variant="ghost" label="Quitar filtros" @click="quitarFiltros" />
		</div>
		<p v-if="nombreEstandar" class="mt-3 text-sm text-tinta-suave" aria-live="polite">
			Avance de cada programa solo en el estándar <strong class="text-tinta">{{ nombreEstandar }}</strong>.
		</p>

		<!-- Error -->
		<div
			v-if="error"
			role="alert"
			class="mt-6 flex flex-wrap items-center gap-4 rounded-panel border border-borde border-t-[3px] border-t-peligro bg-superficie p-5"
		>
			<Danger :size="22" class="text-peligro" aria-hidden="true" />
			<p class="m-0 flex-1 text-sm text-tinta">{{ error }}</p>
			<UButton color="neutral" variant="outline" label="Reintentar" @click="cargar">
				<template #leading><Refresh :size="16" aria-hidden="true" /></template>
			</UButton>
		</div>

		<template v-else>
			<!-- Cifras -->
			<div class="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
				<Tarjeta :icono="Layer" etiqueta="Estándares" :valor="datos?.resumen.estandares" nota="del modelo de acreditación" :cargando="!datos" />
				<Tarjeta :icono="TaskSquare" etiqueta="Criterios" :valor="datos?.resumen.criterios" nota="a valorar en cada programa" :cargando="!datos" />
				<Tarjeta
					:icono="Activity"
					etiqueta="Autoevaluaciones en curso"
					:valor="datos?.resumen.iniciadas"
					:sufijo="`de ${datos?.resumen.autoevaluaciones ?? 0}`"
					:nota="segun(planificadas.length, '1 planificada', `${planificadas.length} planificadas`, 'ninguna planificada')"
					:cargando="!datos"
				/>
				<Tarjeta
					:icono="Chart"
					etiqueta="Brecha básica superada"
					:valor="datos?.resumen.brecha_superada"
					:nota="`avance ≥ ${datos?.umbrales.brecha_basica ?? 50} %: pasan a la siguiente fase`"
					:cargando="!datos"
				/>
				<Tarjeta
					class="sm:col-span-2 xl:col-span-1"
					:icono="Award"
					etiqueta="Listas para la evaluación externa"
					:valor="datos?.resumen.listas"
					:nota="`todos sus estándares ≥ ${datos?.umbral ?? 75} %`"
					:cargando="!datos"
				/>
			</div>

			<div v-if="cargando && !datos" class="mt-4 grid gap-4 lg:grid-cols-3" aria-busy="true">
				<USkeleton v-for="n in 3" :key="n" class="h-72 rounded-panel" />
			</div>

			<Panel v-else-if="!iniciadas.length" id="titulo-vacio" titulo="Todavía no hay autoevaluaciones en curso" class="mt-4">
				<p class="m-0 text-sm text-tinta-suave">
					{{ hayFiltros ? "Ninguna con estos filtros." : "Los gráficos aparecen en cuanto un programa inicia su autoevaluación." }}
				</p>
			</Panel>

			<template v-else-if="opciones && foco">
				<!-- Velocímetro y valoración diagnóstica -->
				<div class="mt-4 grid gap-4 lg:grid-cols-3">
					<Panel
						id="titulo-velocimetro"
						:titulo="foco.titulo ? 'Avance del programa' : 'Avance de estándar'"
						:nota="foco.titulo ?? segun(iniciadas.length, 'promedio de la autoevaluación en curso', `promedio de las ${iniciadas.length} autoevaluaciones en curso`)"
					>
						<Grafico
							:opciones="opciones.velocimetro"
							alto="14rem"
							:descripcion="`Avance ${pct(foco.avance)}, ${foco.valoracion}`"
						/>
						<p class="m-0 text-center text-sm text-tinta-suave" aria-live="polite">
							<template v-if="faltan > 0">
								Faltan <strong class="text-tinta">{{ cifra(faltan) }} puntos</strong> para la evaluación externa
							</template>
							<strong v-else class="text-exito">Alcanza la evaluación externa</strong>
						</p>
						<div v-if="programa" class="mt-3 flex justify-center">
							<UButton
								:to="{ name: 'autoevaluacion', params: { autoevaluacion: programa.autoevaluacion } }"
								color="neutral"
								variant="outline"
								size="sm"
								label="Ver el detalle"
							>
								<template #trailing><ArrowRight2 :size="14" aria-hidden="true" /></template>
							</UButton>
						</div>
					</Panel>

					<Panel
						id="titulo-diagnostico"
						class="lg:col-span-2"
						titulo="Valoración diagnóstica de criterios"
						:nota="foco.titulo ? `de ${foco.titulo}` : 'criterios de los programas en curso · «sin valorar» va aparte: aún nadie lo ha revisado'"
					>
						<Grafico
							:opciones="opciones.diagnostico"
							alto="13rem"
							:descripcion="`${foco.juicios.logrados} logrados, ${foco.juicios.en_proceso} en proceso, ${foco.juicios.no_logrados} no logrados, ${foco.juicios.pendientes} sin valorar`"
						/>
						<dl class="m-0 mt-3 grid grid-cols-2 gap-2 border-t border-borde pt-3 sm:grid-cols-4">
							<div v-for="[clave, nombre, relleno] in ([['logrados', 'Logrados', 'bg-relleno-exito'], ['en_proceso', 'En proceso', 'bg-relleno-aviso'], ['no_logrados', 'No logrados', 'bg-relleno-peligro'], ['pendientes', 'Sin valorar', 'bg-tinta-tenue']] as const)" :key="clave" class="text-center">
								<dt class="inline-flex items-center gap-1.5 text-xs font-semibold text-tinta-suave">
									<span class="size-2 rounded-full" :class="relleno" aria-hidden="true" />{{ nombre }}
								</dt>
								<dd class="m-0 font-display text-2xl font-bold tabular-nums text-tinta">{{ foco.juicios[clave] }}</dd>
							</div>
						</dl>
					</Panel>
				</div>

				<!-- Evolución del programa elegido por las vueltas del ciclo -->
				<Panel
					v-if="programa"
					id="titulo-evolucion"
					class="mt-4"
					titulo="Evolución del programa"
					:nota="`${foco.titulo} · su avance en cada autoevaluación, de la más antigua a la más reciente`"
				>
					<Grafico
						v-if="opciones.evolucion"
						:opciones="opciones.evolucion"
						alto="16rem"
						:descripcion="evolucion.map((e) => `${e.periodo ?? e.titulo}: ${pct(e.avance)}`).join('; ')"
					/>
					<p v-else class="m-0 text-sm text-tinta-suave">
						Tiene una sola autoevaluación iniciada<template v-if="evolucion[0]?.periodo"> ({{ evolucion[0].periodo }})</template>:
						la línea aparece cuando inicie la siguiente vuelta del ciclo.
					</p>
				</Panel>

				<!-- Ranking y avance del estándar -->
				<div class="mt-4 grid gap-4 lg:grid-cols-5">
					<Panel
						id="titulo-ranking"
						class="lg:col-span-3"
						titulo="Avance por programa"
						:nota="`líneas: brecha básica (${datos?.umbrales.brecha_basica ?? 50} %) y evaluación externa (${datos?.umbral ?? 75} %) · pulsa un programa para enfocar el tablero`"
					>
						<template #accion>
							<div class="flex flex-wrap gap-3">
								<EstadoFase fase="Lista para presentarse" />
								<EstadoFase fase="Brecha básica superada" />
								<EstadoFase fase="Cerrando brechas" />
							</div>
						</template>
						<Grafico
							:opciones="opciones.ranking"
							:alto="altoFilas(iniciadas.length)"
							descripcion="Avance de cada programa en curso, de mayor a menor"
							@clic="elegirPrograma"
						/>
					</Panel>
					<Panel
						id="titulo-avance-estandar"
						class="lg:col-span-2"
						titulo="Avance del estándar"
						:nota="foco.titulo ? `de ${foco.titulo} · pulsa uno para filtrar` : `${delConjunto} · pulsa uno para filtrar`"
					>
						<ul class="m-0 grid list-none gap-1 p-0">
							<li v-for="e in estandaresOrdenados" :key="e.estandar">
								<button
									type="button"
									class="fila-estandar grid w-full grid-cols-[1.25rem_2.5rem_minmax(0,1fr)_3.5rem] items-center gap-2 rounded-control px-2 py-1.5 text-left"
									:class="estandar === e.estandar ? 'bg-superficie-3' : ''"
									:aria-pressed="estandar === e.estandar"
									:title="'denominacion' in e ? e.denominacion : undefined"
									@click="elegirEstandar(e.estandar)"
								>
									<component :is="SEMAFORO[e.valoracion].icono" :size="18" :class="SEMAFORO[e.valoracion].color" aria-hidden="true" />
									<strong class="text-sm tabular-nums text-tinta">{{ e.codigo }}</strong>
									<span class="relative h-2.5 overflow-hidden rounded-full bg-superficie-3" aria-hidden="true">
										<span class="absolute inset-y-0 left-0 rounded-full" :class="RELLENO[e.valoracion]" :style="{ width: `${e.avance}%` }" />
									</span>
									<span class="text-right text-sm font-bold tabular-nums text-tinta">
										{{ pct(e.avance) }}<span class="sr-only">, {{ e.valoracion }}</span>
									</span>
								</button>
							</li>
						</ul>
					</Panel>
				</div>

				<!-- Tabla estándar-criterio -->
				<Panel
					id="titulo-criterios"
					class="mt-4"
					titulo="Criterios"
					:nota="programa ? `valoración de cada criterio en ${foco.titulo}` : 'cuántos programas en curso tienen cada criterio en cada estado'"
				>
					<div class="max-h-[28rem] overflow-auto rounded-control border border-borde">
						<table class="w-full border-collapse text-sm">
							<thead class="sticky top-0 z-[1] bg-superficie-2 text-xs text-tinta-suave">
								<tr>
									<th scope="col" class="px-3 py-2 text-left font-semibold">Criterio</th>
									<template v-if="!programa">
										<th scope="col" class="w-24 px-3 py-2 text-right font-semibold">Logrados</th>
										<th scope="col" class="w-24 px-3 py-2 text-right font-semibold">En proceso</th>
										<th scope="col" class="w-24 px-3 py-2 text-right font-semibold">No logrados</th>
										<th scope="col" class="w-24 px-3 py-2 text-right font-semibold">Sin valorar</th>
									</template>
									<th v-else scope="col" class="w-36 px-3 py-2 text-left font-semibold">Valoración</th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="c in filasCriterio" :key="c.criterio" class="border-t border-borde">
									<th scope="row" class="px-3 py-2 text-left font-normal text-tinta">
										<strong class="mr-2 tabular-nums">{{ c.codigo }}</strong>{{ c.denominacion }}
									</th>
									<template v-if="!c.juicio">
										<td class="px-3 py-2 text-right tabular-nums" :class="c.logrados ? 'font-bold text-tinta' : 'text-tinta-tenue'">{{ c.logrados }}</td>
										<td class="px-3 py-2 text-right tabular-nums" :class="c.en_proceso ? 'font-bold text-tinta' : 'text-tinta-tenue'">{{ c.en_proceso }}</td>
										<td class="px-3 py-2 text-right tabular-nums" :class="c.no_logrados ? 'font-bold text-tinta' : 'text-tinta-tenue'">{{ c.no_logrados }}</td>
										<td class="px-3 py-2 text-right tabular-nums text-tinta-tenue">{{ c.pendientes }}</td>
									</template>
									<td v-else class="px-3 py-2">
										<span class="inline-flex items-center gap-1.5 text-xs font-bold text-tinta-suave">
											<span class="size-2 rounded-full" :class="COLOR_JUICIO[c.juicio]" aria-hidden="true" />{{ c.juicio }}
										</span>
									</td>
								</tr>
							</tbody>
						</table>
					</div>
				</Panel>

				<!-- Mapa de calor -->
				<Panel
					v-if="hayMapa"
					id="titulo-calor"
					class="mt-4"
					titulo="Programas × estándares"
					nota="el avance de cada estándar en cada programa · pulsa una celda para abrir la autoevaluación"
				>
					<template #accion>
						<div class="flex flex-wrap gap-3">
							<EstadoValoracion valoracion="Logrado" />
							<EstadoValoracion valoracion="En proceso" />
							<EstadoValoracion valoracion="No logrado" />
						</div>
					</template>
					<Grafico
						:opciones="opciones.calor"
						:alto="altoFilas(iniciadas.length)"
						descripcion="Mapa de calor del avance de cada estándar en cada programa"
						@clic="abrirCelda"
					/>
				</Panel>
			</template>

			<!-- Planificadas -->
			<section v-if="planificadas.length" class="mt-8" aria-labelledby="titulo-planificadas">
				<h2 id="titulo-planificadas" class="m-0 text-sm font-bold text-tinta">
					Planificadas <span class="font-normal text-tinta-tenue">({{ planificadas.length }})</span>
				</h2>
				<p class="mt-1 text-xs text-tinta-tenue">Aún sin empezar: entran en los gráficos cuando se inician.</p>
				<ul class="mt-3 grid list-none gap-x-6 p-0 sm:grid-cols-2 lg:grid-cols-3">
					<li v-for="p in planificadas" :key="p.autoevaluacion" class="flex justify-between gap-3 border-b border-borde py-2 text-sm">
						<span class="truncate text-tinta-suave">{{ p.programa }}</span>
						<span class="shrink-0 text-xs text-tinta-tenue">{{ p.sede_nombre }}</span>
					</li>
				</ul>
			</section>
		</template>
	</section>
</template>

<style scoped>
.fila-estandar {
	transition: background-color var(--duration-fast) var(--ease-out);
}
.fila-estandar:hover {
	background: var(--color-superficie-3);
}
</style>

// Adaptador de gráficos de la capa (design system: «Gráficos: adaptador validado por producto»).
// Apache ECharts, cargando solo las piezas que usa el SGC para no inflar el paquete. Los colores salen de
// los tokens del design system (leerColores), nunca de la paleta por defecto de ECharts.
import { BarChart, GaugeChart, HeatmapChart, LineChart, PieChart } from "echarts/charts"
import {
	AriaComponent,
	GridComponent,
	LegendComponent,
	MarkLineComponent,
	TooltipComponent,
	VisualMapComponent,
} from "echarts/components"
import { use } from "echarts/core"
import { CanvasRenderer } from "echarts/renderers"

use([
	CanvasRenderer,
	BarChart,
	GaugeChart,
	HeatmapChart,
	LineChart,
	PieChart,
	AriaComponent,
	GridComponent,
	LegendComponent,
	MarkLineComponent,
	TooltipComponent,
	VisualMapComponent,
])

export interface Colores {
	/** Relleno de cada estado en barras, arcos y celdas (main.css, medido contra la superficie). */
	exito: string
	aviso: string
	peligro: string
	info: string
	tinta: string
	tintaSuave: string
	tintaTenue: string
	borde: string
	rejilla: string
	superficie: string
	superficie3: string
	fuente: string
	fuenteDisplay: string
}

const TOKENS: Record<keyof Colores, [string, string]> = {
	exito: ["--color-relleno-exito", "#16a34a"],
	aviso: ["--color-relleno-aviso", "#d97706"],
	peligro: ["--color-relleno-peligro", "#dc2626"],
	info: ["--color-info", "#2563eb"],
	tinta: ["--color-tinta", "#18181b"],
	tintaSuave: ["--color-tinta-suave", "#52525b"],
	tintaTenue: ["--color-tinta-tenue", "#71717a"],
	borde: ["--color-borde", "#e4e4e7"],
	rejilla: ["--color-rejilla", "#e4e4e7"],
	superficie: ["--color-superficie", "#ffffff"],
	superficie3: ["--color-superficie-3", "#f1f1f3"],
	fuente: ["--font-sans", "Public Sans Variable, sans-serif"],
	fuenteDisplay: ["--font-display", "Archivo Variable, sans-serif"],
}

/** Los valores vivos de los tokens (la capa va siempre en tema claro). */
export function leerColores(raiz: Element = document.documentElement): Colores {
	const estilo = getComputedStyle(raiz)
	return Object.fromEntries(
		Object.entries(TOKENS).map(([clave, [token, reserva]]) => [clave, estilo.getPropertyValue(token).trim() || reserva]),
	) as unknown as Colores
}

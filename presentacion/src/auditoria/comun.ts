// Piezas compartidas del inicio y la bandeja de auditoría (1.20.0): textos de plazo y estado, y cómo se abre
// cada cosa cuando la vista va incrustada en la portada del Desk (iframe) o suelta en /sgc.
import { computed, onBeforeUnmount, onMounted, type Ref, ref } from "vue"
import { type Accion, api, type EstadoAuditoria, type Grupo, type InicioAuditoria } from "../api"

export const NOMBRE_ESTADO: Record<EstadoAuditoria, string> = {
	Planificada: "Programada",
	"En ejecucion": "En ejecución",
	Ejecutada: "Finalizada",
	Verificada: "Verificada",
	"Informe emitido": "Informe emitido",
	Cerrada: "Cerrada",
	Anulada: "Anulada",
}

// Color del estado: el mismo significado que en el Desk (gris sin empezar, azul en curso, ámbar espera, verde fin).
export const TONO_ESTADO: Record<EstadoAuditoria, string> = {
	Planificada: "bg-superficie-3 text-tinta-suave",
	"En ejecucion": "bg-info/15 text-info",
	Ejecutada: "bg-relleno-aviso/25 text-aviso",
	Verificada: "bg-info/15 text-info",
	"Informe emitido": "bg-info/15 text-info",
	Cerrada: "bg-relleno-exito/25 text-exito",
	Anulada: "bg-superficie-3 text-tinta-tenue",
}

export const GRUPOS: { valor: Grupo | "todas"; nombre: string }[] = [
	{ valor: "atender", nombre: "Por atender" },
	{ valor: "verificacion", nombre: "En verificación" },
	{ valor: "cerradas", nombre: "Cerradas" },
	{ valor: "todas", nombre: "Todas" },
]

/** «Vencida hace 3 d», «Vence hoy», «Faltan 5 d». */
export function plazoCorto(dias: number | null): string {
	if (dias === null) return "Sin fecha"
	if (dias < 0) return `Vencida hace ${-dias} d`
	return dias === 0 ? "Vence hoy" : `Faltan ${dias} d`
}

/** «vence hoy», «venció hace 2 día(s)», «vence en 4 día(s)». */
export function plazoLargo(dias: number | null): string {
	if (dias === null) return "sin fecha límite"
	if (dias < 0) return `venció hace ${-dias} día(s)`
	return dias === 0 ? "vence hoy" : `vence en ${dias} día(s)`
}

/** Rojo si venció, ámbar si está dentro del aviso, gris si no. */
export function tonoPlazo(dias: number | null, aviso: number): string {
	if (dias === null) return "bg-superficie-3 text-tinta-tenue"
	if (dias < 0) return "bg-relleno-peligro/20 text-peligro"
	return dias <= aviso ? "bg-relleno-aviso/25 text-aviso" : "bg-superficie-3 text-tinta-suave"
}

export const fechaCorta = (iso: string | null) =>
	iso ? new Date(`${iso}T12:00:00`).toLocaleDateString("es-PE", { day: "numeric", month: "short", year: "numeric" }) : "—"

/** Abre una página del Desk: desde la portada incrustada, en la ventana del Desk (no dentro del marco). */
export function irAlDesk(ruta: string) {
	const destino = window.top ?? window
	destino.location.href = ruta
}

/** El botón de cada fila. Iniciar y continuar llevan a la pantalla de ejecución (1.21.0), en la ventana entera aunque
 * se pulse en la portada; ver abre su detalle. */
export function abrirAuditoria(nombre: string, accion: Accion, incrustado: boolean) {
	if (accion !== "Ver") return irAlDesk(`/sgc/auditoria/${encodeURIComponent(nombre)}/ejecutar`)
	const ruta = `/sgc/auditoria/${encodeURIComponent(nombre)}`
	if (incrustado) window.open(ruta, "_blank", "noopener")
	else window.location.href = ruta
}

/** Dentro del iframe de la portada, avisa el alto de la vista para que el marco no tenga barra propia. */
export function usarAltoEnPortada(raiz: Ref<HTMLElement | null>, incrustado: boolean) {
	let observador: ResizeObserver | null = null
	onMounted(() => {
		if (!incrustado || !raiz.value || window.parent === window) return
		observador = new ResizeObserver(() => {
			if (raiz.value) window.parent.postMessage({ sgcAltura: raiz.value.scrollHeight }, window.location.origin)
		})
		observador.observe(raiz.value)
	})
	onBeforeUnmount(() => observador?.disconnect())
}

// Quién mira y cuántas esperan verificación: lo que necesita el menú del módulo (1.24.0). Lo anota el inicio, que ya lo
// trae; las demás pantallas lo piden una vez.
const perfil = ref<{ dpgc: boolean; porVerificar: number } | null>(null)
export function anotarPerfilAuditoria(r: InicioAuditoria) {
	perfil.value = { dpgc: r.usuario.perfiles.includes("dpgc"), porVerificar: r.dpgc?.por_estado.Ejecutada ?? 0 }
}
export function usarPerfilAuditoria() {
	return {
		dpgc: computed(() => perfil.value?.dpgc ?? false),
		porVerificar: computed(() => perfil.value?.porVerificar ?? 0),
		async cargar(denuevo = false) {
			if (perfil.value && !denuevo) return
			try {
				anotarPerfilAuditoria(await api.inicioAuditoria())
			} catch {
				// Sin perfil el menú enseña solo lo que ve cualquiera; el error lo cuenta cada pantalla.
			}
		},
	}
}

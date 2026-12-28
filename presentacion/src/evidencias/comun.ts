import type { ValoracionEvidencia } from "../api"

// El estado siempre va escrito; el color solo lo acompaña.
export const ESTADO: Record<ValoracionEvidencia, { nombre: string; punto: string }> = {
	Logrado: { nombre: "Logrado", punto: "bg-relleno-exito" },
	"En proceso": { nombre: "En proceso", punto: "bg-relleno-aviso" },
	"No logrado": { nombre: "No logrado", punto: "bg-relleno-peligro" },
	"No aplica": { nombre: "No aplica", punto: "bg-superficie-3" },
	Pendiente: { nombre: "Sin valorar", punto: "bg-tinta-tenue" },
}

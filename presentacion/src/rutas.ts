import { createRouter, createWebHistory } from "vue-router"

// La capa vive bajo /sgc (sgc/www/sgc + website_route_rules). En `vite --mode demo` cuelga de la raíz.
const base = import.meta.env.MODE === "demo" ? "/" : "/sgc/"

export const router = createRouter({
	history: createWebHistory(base),
	routes: [
		{ path: "/", redirect: "/acreditacion" },
		{ path: "/acreditacion", name: "acreditacion", component: () => import("./vistas/Acreditacion.vue") },
		// Antes que «/acreditacion/:autoevaluacion»: si no, «ranking» se leería como el nombre de una autoevaluación.
		{
			path: "/acreditacion/ranking",
			name: "ranking",
			component: () => import("./vistas/RankingIncrustado.vue"),
			meta: { incrustado: true },
		},
		{ path: "/auditoria", name: "auditoria", component: () => import("./vistas/Auditoria.vue") },
		// El tablero completo, incrustado como portada de Auditoría. Antes que «/auditoria/:auditoria»: si no, «resumen» se
		// leería como el nombre de una auditoría.
		{
			path: "/auditoria/resumen",
			name: "auditoria-resumen",
			component: () => import("./vistas/Auditoria.vue"),
			meta: { incrustado: true },
		},
		{
			path: "/auditoria/:auditoria",
			name: "auditoria-detalle",
			component: () => import("./vistas/AuditoriaDetalle.vue"),
			props: true,
		},
		{
			path: "/acreditacion/:autoevaluacion",
			name: "autoevaluacion",
			component: () => import("./vistas/Autoevaluacion.vue"),
			props: true,
		},
	],
})

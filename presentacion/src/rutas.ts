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
		// 1.27.0: la matriz de evidencias por estándar, suelta y en su entrada del menú de Acreditación.
		{ path: "/acreditacion/evidencias", name: "evidencias", component: () => import("./vistas/Evidencias.vue") },
		{
			path: "/acreditacion/evidencias/portada",
			name: "evidencias-portada",
			component: () => import("./vistas/Evidencias.vue"),
			meta: { incrustado: true },
		},
		{ path: "/auditoria", name: "auditoria", component: () => import("./vistas/Auditoria.vue") },
		// Todas antes que «/auditoria/:auditoria»: si no, «inicio», «bandeja» o «resumen» se leerían como el nombre de una
		// auditoría. 1.20.0: la portada de Auditoría (iframe en «/auditoria/resumen») es el inicio por perfil de la DPGC.
		{ path: "/auditoria/inicio", name: "auditoria-inicio", component: () => import("./vistas/AuditoriaInicio.vue") },
		{ path: "/auditoria/bandeja", name: "auditoria-bandeja", component: () => import("./vistas/AuditoriaBandeja.vue") },
		{
			path: "/auditoria/resumen",
			name: "auditoria-resumen",
			component: () => import("./vistas/AuditoriaInicio.vue"),
			meta: { incrustado: true },
		},
		{
			path: "/auditoria/resumen/bandeja",
			name: "auditoria-bandeja-portada",
			component: () => import("./vistas/AuditoriaBandeja.vue"),
			meta: { incrustado: true },
		},
		// 1.22.0: verificación y cierre de la DPGC (pestañas por grupo, panel lateral por acción).
		{ path: "/auditoria/verificacion", name: "auditoria-verificacion", component: () => import("./vistas/AuditoriaVerificacion.vue") },
		{
			path: "/auditoria/resumen/verificacion",
			name: "auditoria-verificacion-portada",
			component: () => import("./vistas/AuditoriaVerificacion.vue"),
			meta: { incrustado: true },
		},
		// 1.23.0: resultados por proceso (por programa o por campus) y carga de los auditores.
		{ path: "/auditoria/resultados", name: "auditoria-resultados", component: () => import("./vistas/AuditoriaResultados.vue") },
		{
			path: "/auditoria/resumen/resultados",
			name: "auditoria-resultados-portada",
			component: () => import("./vistas/AuditoriaResultados.vue"),
			meta: { incrustado: true },
		},
		{ path: "/auditoria/carga", name: "auditoria-carga", component: () => import("./vistas/AuditoriaCarga.vue") },
		{
			path: "/auditoria/resumen/carga",
			name: "auditoria-carga-portada",
			component: () => import("./vistas/AuditoriaCarga.vue"),
			meta: { incrustado: true },
		},
		// 1.25.0: informes individuales y consolidado.
		{ path: "/auditoria/informes", name: "auditoria-informes", component: () => import("./vistas/AuditoriaInformes.vue") },
		{
			path: "/auditoria/resumen/informes",
			name: "auditoria-informes-portada",
			component: () => import("./vistas/AuditoriaInformes.vue"),
			meta: { incrustado: true },
		},
		// 1.26.0: programación, seguimiento de las acciones de mejora e historial con su Excel.
		{ path: "/auditoria/programacion", name: "auditoria-programacion", component: () => import("./vistas/AuditoriaProgramacion.vue") },
		{
			path: "/auditoria/resumen/programacion",
			name: "auditoria-programacion-portada",
			component: () => import("./vistas/AuditoriaProgramacion.vue"),
			meta: { incrustado: true },
		},
		{ path: "/auditoria/seguimiento", name: "auditoria-seguimiento", component: () => import("./vistas/AuditoriaSeguimiento.vue") },
		{
			path: "/auditoria/resumen/seguimiento",
			name: "auditoria-seguimiento-portada",
			component: () => import("./vistas/AuditoriaSeguimiento.vue"),
			meta: { incrustado: true },
		},
		{ path: "/auditoria/historial", name: "auditoria-historial", component: () => import("./vistas/AuditoriaHistorial.vue") },
		{
			path: "/auditoria/resumen/historial",
			name: "auditoria-historial-portada",
			component: () => import("./vistas/AuditoriaHistorial.vue"),
			meta: { incrustado: true },
		},
		// 1.21.0: la ejecución de una auditoría (registros, indicadores, hallazgos y finalización), como en el sistema
		// de la DPGC. «Iniciar» y «Continuar» del inicio y la bandeja llevan aquí.
		{
			path: "/auditoria/:auditoria/ejecutar",
			name: "auditoria-ejecucion",
			component: () => import("./vistas/AuditoriaEjecucion.vue"),
			props: true,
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

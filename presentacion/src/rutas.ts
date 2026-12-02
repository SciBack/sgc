import { createRouter, createWebHistory } from "vue-router"

// La capa vive bajo /sgc (sgc/www/sgc + website_route_rules). En `vite --mode demo` cuelga de la raíz.
const base = import.meta.env.MODE === "demo" ? "/" : "/sgc/"

export const router = createRouter({
	history: createWebHistory(base),
	routes: [
		{ path: "/", redirect: "/acreditacion" },
		{ path: "/acreditacion", name: "acreditacion", component: () => import("./vistas/Acreditacion.vue") },
		{
			path: "/acreditacion/:autoevaluacion",
			name: "autoevaluacion",
			component: () => import("./vistas/Autoevaluacion.vue"),
			props: true,
		},
	],
})

// Configuración global de Nuxt UI (stack.md del design system SciBack): los alias de iconos se anulan
// para que ningún componente traiga Lucide; los iconos entran por slots desde reicon-vue.
const iconos = [
	"arrowDown", "arrowLeft", "arrowRight", "arrowUp", "caution", "check", "chevronDoubleLeft",
	"chevronDoubleRight", "chevronDown", "chevronLeft", "chevronRight", "chevronUp", "close", "copy",
	"copyCheck", "dark", "drag", "ellipsis", "error", "external", "eye", "eyeOff", "file", "folder",
	"folderOpen", "hash", "info", "light", "loading", "menu", "minus", "panelClose", "panelOpen", "plus",
	"reload", "search", "star", "stop", "success", "system", "tip", "upload", "warning",
] as const

export const configuracionUi = {
	icons: Object.fromEntries(iconos.map((i) => [i, ""])),
	button: {
		slots: {
			base: "font-bold rounded-control transition-[transform,background-color,border-color] duration-fast ease-out active:scale-[0.975]",
		},
	},
	// Las listas se abren por encima del panel lateral (z-50): sin esto quedaban detrás y parecían no abrirse.
	select: { slots: { base: "rounded-control", content: "z-60" } },
	selectMenu: { slots: { base: "rounded-control", content: "z-60" } },
	badge: { slots: { base: "rounded-control font-bold" } },
}

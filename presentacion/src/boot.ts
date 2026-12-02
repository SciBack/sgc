// Datos de arranque que pone sgc/www/sgc/index.py en la página.
export interface Boot {
	csrf_token: string
	usuario: string
	nombre: string
	sistema: string
	institucion: string
	lang: string
}

export const boot: Boot = (window as unknown as { sgc_boot: Boot }).sgc_boot

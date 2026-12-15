"""Puntaje de las listas de verificación de auditoría (1.17.0).

Cada punto de la lista vale según su resultado: Conforme 1, Conforme parcialmente ½, No conforme 0. «No aplica»
y lo que aún no tiene resultado quedan fuera del cálculo. El cumplimiento de un conjunto (una lista, una
auditoría, un programa entero) es la SUMA de los puntos entre la suma de los posibles: nunca el promedio de
porcentajes, que da el mismo peso a una lista de 3 puntos que a una de 30.

«Observación» (un punto que se cumple pero deja algo por mejorar, ISO 19011) cuenta como conforme: no es un
incumplimiento. Si la institución decide otra cosa, se cambia aquí.

Los cortes del cumplimiento (alto ≥ 90 %, medio ≥ 70 % por defecto) se declaran en `site_config`
(`sgc_auditoria_umbral_alto`, `sgc_auditoria_umbral_medio`): la pantalla solo los pinta.

Funciones puras salvo `umbrales()`, que lee la configuración del sitio.
"""

CONFORME = "Conforme"
PARCIAL = "Conforme parcialmente"
NO_CONFORME = "No conforme"
OBSERVACION = "Observacion"
NO_APLICA = "No aplica"

PUNTOS = {CONFORME: 1.0, OBSERVACION: 1.0, PARCIAL: 0.5, NO_CONFORME: 0.0}

# Los resultados que exigen decir por qué (la observación del auditor sustenta la nota).
EXIGEN_NOTA = (PARCIAL, NO_CONFORME)
# Los que afirman que el punto se cumple, total o parcialmente: se sostienen con evidencia.
AFIRMAN = (CONFORME, PARCIAL, OBSERVACION)

ALTO = "Alto"
MEDIO = "Medio"
BAJO = "Bajo"


def puntaje(resultados):
	"""(puntos, posibles) de una serie de resultados."""
	puntos = posibles = 0.0
	for r in resultados:
		if r in PUNTOS:
			puntos += PUNTOS[r]
			posibles += 1
	return puntos, posibles


def cumplimiento(puntos, posibles):
	"""puntos / posibles por 100, con 4 decimales; None si no hay nada evaluado."""
	return round(100 * puntos / posibles, 4) if posibles else None


def nivel(valor, cortes):
	"""«Alto», «Medio» o «Bajo» según los cortes; None si no hay cumplimiento."""
	if valor is None:
		return None
	if valor >= cortes["alto"]:
		return ALTO
	return MEDIO if valor >= cortes["medio"] else BAJO


def sin_evidencia(resultado, evidencia=None, evidencia_vista=None):
	"""Un punto que se da por cumplido sin evidencia enlazada ni descrita."""
	return resultado in AFIRMAN and not evidencia and not (evidencia_vista or "").strip()


def umbrales():
	import frappe

	conf = frappe.conf or {}
	return {
		"alto": float(conf.get("sgc_auditoria_umbral_alto", 90)),
		"medio": float(conf.get("sgc_auditoria_umbral_medio", 70)),
	}

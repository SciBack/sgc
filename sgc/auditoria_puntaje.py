"""Puntaje de las listas de verificación de auditoría (1.17.0; indicadores contra su meta desde la 1.18.0).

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

# Los resultados que exigen decir por qué (la observación del auditor sustenta la nota). «No aplica» también:
# sacar un punto del cálculo es una decisión del auditor y queda justificada (1.18.0).
EXIGEN_NOTA = (PARCIAL, NO_CONFORME, NO_APLICA)
# Los que afirman que el punto se cumple, total o parcialmente: se sostienen con evidencia.
AFIRMAN = (CONFORME, PARCIAL, OBSERVACION)

# Tipos de punto (1.18.0). Los registros y las preguntas suman al puntaje; los indicadores se miden aparte,
# contra su meta: «X de Y indicadores en meta», como en la práctica de la DPGC.
PREGUNTA = "Pregunta"
REGISTRO = "Registro"
INDICADOR = "Indicador"

MAYOR_O_IGUAL = "Mayor o igual"
MENOR_O_IGUAL = "Menor o igual"
IGUAL = "Igual"
# Tolerancia para «Igual»: un valor con decimales no debe fallar por redondeo.
TOLERANCIA_IGUAL = 0.01

ALTO = "Alto"
MEDIO = "Medio"
BAJO = "Bajo"


def puntaje(resultados):
	"""(puntos, posibles) de una serie de resultados (de registros y preguntas, no de indicadores)."""
	puntos = posibles = 0.0
	for r in resultados:
		if r in PUNTOS:
			puntos += PUNTOS[r]
			posibles += 1
	return puntos, posibles


def cumple_meta(valor, meta, sentido):
	"""True/False si el valor alcanza la meta; None si falta el valor o la meta."""
	if valor is None or meta is None:
		return None
	valor, meta = float(valor), float(meta)
	if sentido == MENOR_O_IGUAL:
		return valor <= meta
	if sentido == IGUAL:
		return abs(valor - meta) <= TOLERANCIA_IGUAL
	return valor >= meta


def resultado_de_indicador(valor, meta, sentido):
	"""El resultado de un punto de tipo indicador según su valor: Conforme si alcanza la meta."""
	cumple = cumple_meta(valor, meta, sentido)
	if cumple is None:
		return None
	return CONFORME if cumple else NO_CONFORME


def indicadores(filas):
	"""(con_dato, en_meta) de los puntos de tipo indicador. «No aplica» y sin resultado quedan fuera."""
	con_dato = en_meta = 0
	for tipo, resultado in filas:
		if tipo != INDICADOR or resultado not in (CONFORME, NO_CONFORME):
			continue
		con_dato += 1
		en_meta += resultado == CONFORME
	return con_dato, en_meta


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


# 1.19.0: indicadores con variables, como las fichas de la DPGC (100 · V1 / V2).
VALOR_DIRECTO = "Valor directo"
COCIENTE = "Porcentaje (V1/V2)"


def valor_de_cociente(calculo, v1, v2):
	"""100 · V1 / V2 con dos decimales; None si no es un cociente o falta el denominador (V2 = 0)."""
	if calculo != COCIENTE or not v2:
		return None
	return round(100 * float(v1 or 0) / float(v2), 2)


def informe_directo():
	"""Si el informe de una auditoría sale sin que lo apruebe otra persona de la dirección de calidad (1.28.0).

	`sgc_auditoria_aprobacion_informe` en site_config: 1 (o ausente) pide la aprobación independiente; 0 la apaga y
	el informe lo confirma quien auditó. La regla no desaparece: volver a 1 la recupera.
	"""
	import frappe

	valor = (frappe.conf or {}).get("sgc_auditoria_aprobacion_informe")
	return valor is not None and not int(valor)


def nota_minima():
	"""Caracteres mínimos de la nota del auditor en un punto parcial, no conforme o que no aplica.

	`sgc_auditoria_nota_minima` en site_config; 0 (o ausente) = basta con que haya nota.
	"""
	import frappe

	return int((frappe.conf or {}).get("sgc_auditoria_nota_minima") or 0)


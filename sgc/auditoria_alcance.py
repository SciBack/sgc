"""Alcance de una auditoría: qué puntos de la ficha (o de la plantilla) se evalúan en ella (1.28.0).

Al programar, la dirección de calidad elige qué registros e indicadores entran, en cuáles exige la evidencia y con qué
meta se mide cada indicador. Vale solo para esa auditoría: la ficha del procedimiento y su plantilla no se tocan, y lo
que se deja fuera no le aparece al auditor.

Un punto se reconoce por su `clave` (tipo y código o, sin código, su pregunta). El alcance es una lista de
`{"clave", "evalua", "evidencia_obligatoria", "valor_meta", "sentido"}`; lo que no se menciona queda como en su origen.

Funciones puras: trabajan con diccionarios y no leen la base.
"""

import re

from sgc import auditoria_puntaje as ap

SENTIDOS = (ap.MAYOR_O_IGUAL, ap.MENOR_O_IGUAL, ap.IGUAL)
# «¿alcanza la meta (mayor o igual 80 %)?»: lo que cambia en la pregunta de un indicador cuando cambia su meta.
_META = re.compile(r"\((?:mayor o igual|menor o igual|igual) [\d.,]+(?P<unidad> [^)]*)?\)", re.I)


class AlcanceInvalido(ValueError):
	"""El alcance no corresponde a los puntos o los deja sin nada que evaluar."""


def claves(puntos):
	"""La clave de cada punto, en su orden. Dos puntos iguales se distinguen por su número de aparición."""
	vistas, salida = {}, []
	for p in puntos:
		base = f"{p.get('tipo') or ap.PREGUNTA}|{p.get('codigo') or (p.get('pregunta') or '').strip()}"
		vistas[base] = vistas.get(base, 0) + 1
		salida.append(base if vistas[base] == 1 else f"{base}#{vistas[base]}")
	return salida


def numero(valor):
	"""80.0 → «80»; 92.5 → «92.5»."""
	return f"{float(valor):g}"


def con_meta(pregunta, valor_meta, sentido):
	"""La pregunta del indicador con otra meta, conservando su unidad. Si no la nombra, queda igual."""
	return _META.sub(lambda m: f"({(sentido or ap.MAYOR_O_IGUAL).lower()} {numero(valor_meta)}{m['unidad'] or ''})",
					 pregunta or "", count=1)


def aplicar(puntos, alcance):
	"""(puntos que se evalúan, claves fuera, metas cambiadas) según el alcance. Sin alcance, todos.

	Los puntos salen como copias: el origen no cambia. Las metas cambiadas son `(código, antes, ahora)`.
	"""
	pedido = {a["clave"]: a for a in alcance or []}
	todas = claves(puntos)
	desconocidas = set(pedido) - set(todas)
	if desconocidas:
		raise AlcanceInvalido("La ficha cambió desde que eligió qué se evalúa: vuelva a elegirlo.")
	elegidos, fuera, metas = [], [], []
	for clave, punto in zip(todas, puntos, strict=True):
		a = pedido.get(clave) or {}
		if not _si(a.get("evalua", 1)):
			fuera.append(clave)
			continue
		p = dict(punto)
		if a.get("evidencia_obligatoria") is not None:
			p["evidencia_obligatoria"] = 1 if _si(a["evidencia_obligatoria"]) else 0
		if p.get("tipo") == ap.INDICADOR and a.get("valor_meta") not in (None, ""):
			sentido = a.get("sentido") or p.get("sentido")
			if sentido not in SENTIDOS:
				raise AlcanceInvalido(f"No se reconoce el sentido de la meta: {sentido}.")
			try:
				meta = float(a["valor_meta"])
			except (TypeError, ValueError):
				raise AlcanceInvalido(f"La meta de {p.get('codigo')} tiene que ser un número.") from None
			if meta != float(p.get("valor_meta") or 0) or sentido != p.get("sentido"):
				metas.append((p.get("codigo"), f"{(p.get('sentido') or '').lower()} {numero(p.get('valor_meta') or 0)}",
							  f"{sentido.lower()} {numero(meta)}"))
				p.update(valor_meta=meta, sentido=sentido, pregunta=con_meta(p.get("pregunta"), meta, sentido))
		elegidos.append(p)
	if not elegidos:
		raise AlcanceInvalido("Deje al menos un registro o indicador por evaluar.")
	return elegidos, fuera, metas


def resumen(total, fuera, metas):
	"""El alcance en una frase para el historial de la auditoría; None si se evalúa todo tal como está."""
	partes = []
	if fuera:
		partes.append(f"Se evalúan {total - len(fuera)} de {total} puntos. Fuera: "
					  + ", ".join(c.split("|", 1)[1][:60] for c in fuera) + ".")
	if metas:
		partes.append("Metas solo para esta auditoría: "
					  + "; ".join(f"{codigo}, {ahora} (en la ficha, {antes})" for codigo, antes, ahora in metas) + ".")
	return " ".join(partes) or None


def _si(valor):
	return valor not in (0, "0", False, None, "", "false")

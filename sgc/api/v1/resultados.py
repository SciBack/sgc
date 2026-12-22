"""Resultados por proceso y carga de los auditores (`/sgc/auditoria/resultados` y `/sgc/auditoria/carga`, 1.23.0).

Son las dos pantallas de la DPGC del sistema de auditoría de la DPGC que faltaban:

- **Resultados por proceso**: se elige el tipo de proceso y el proceso; se ven el cumplimiento de cada auditoría
  terminada (por programa o, en los procesos que se auditan por campus, por campus), los indicadores del proceso
  en cada grupo y el detalle. Como en su sistema, entran las auditorías finalizadas aunque no estén cerradas:
  cada una lleva su sello «Oficial» o «Preliminar». A diferencia de su sistema, el cumplimiento del proceso **suma
  los puntos** de todas sus auditorías; no promedia porcentajes.
- **Carga de los auditores**: cuántas auditorías tiene cada miembro de un equipo en el periodo, por estado, con
  las vencidas.

Solo lee, con los permisos de quien llama (`frappe.get_list`): nadie ve auditorías que no podría abrir en el Desk.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import re

import frappe

from sgc import auditoria_puntaje as ap
from sgc.api.v1.auditoria import (
	ANULADA,
	ROL_AUDITOR,
	TERMINADAS,
	_auditorias,
	_filas,
	_niveles,
	_nombres,
	_programas,
	_titulos,
	perfiles,
)

AGRUPADO_CAMPUS = "campus"
AGRUPADO_PROGRAMA = "programa"
_TRAS_PUNTO = re.compile(r"·\s*(?P<resto>.+)$")


def etiqueta(fila):
	"""Cómo se nombra el grupo de una auditoría: su programa y sede, o lo que dice su título tras «·»."""
	if fila.get("programa_sede"):
		sede = (fila.get("sede_nombre") or "").removeprefix("Sede ").strip()
		return f"{fila['programa']} · {sede}" if sede else fila["programa"]
	m = _TRAS_PUNTO.search(fila.get("titulo") or "")
	return m.group("resto").strip() if m else (fila.get("titulo") or fila["auditoria"])


@frappe.whitelist(methods=["GET"])
def por_proceso(proceso=None, periodo=None):
	"""Las auditorías terminadas de un proceso, con su cumplimiento y sus indicadores.

	Respuesta::

		{"umbrales": {"alto", "medio"},
		 "filtros": {"tipos": [str], "procesos": [{"value", "label", "tipo"}], "periodos": [str]},
		 "proceso": {"codigo", "nombre", "tipo"} | None,
		 "agrupado_por": "campus" | "programa",
		 "resumen": {"auditorias", "oficiales", "puntos", "posibles", "cumplimiento",
		             "indicadores_con_dato", "indicadores_en_meta"},
		 "auditorias": [{"auditoria", "etiqueta", "programa", "sede_nombre", "estado", "oficial", "periodo",
		                 "fecha_fin", "puntos", "posibles", "cumplimiento", "conformes", "parciales",
		                 "no_conformes", "no_aplica", "indicadores_con_dato", "indicadores_en_meta"}],
		 "indicadores": [{"codigo", "nombre", "meta", "por_auditoria": {auditoría: {"valor", "resultado"}}}]}

	Entran las auditorías terminadas (Ejecutada, Verificada, Informe emitido, Cerrada); sin `proceso`, la
	respuesta trae solo los filtros. `agrupado_por` es «campus» si ninguna auditoría del proceso es de un
	programa. `resumen.cumplimiento` suma los puntos de todas: no promedia porcentajes.
	"""
	todas = [a for a in _auditorias({}) if a.estado != ANULADA]
	niveles = _niveles({a.proceso for a in todas})
	nombres_proceso = _titulos("Proceso", "proceso", {a.proceso for a in todas})
	salida = {
		"umbrales": ap.umbrales(),
		"filtros": {
			"tipos": sorted({niveles[p] for p in nombres_proceso if niveles.get(p)}),
			"procesos": sorted(({"value": p, "label": f"{p} · {n}" if n else p, "tipo": niveles.get(p)}
								for p, n in nombres_proceso.items()), key=lambda x: x["value"]),
			"periodos": sorted({a.periodo_academico for a in todas if a.periodo_academico}, reverse=True),
		},
		"proceso": None,
		"agrupado_por": AGRUPADO_PROGRAMA,
		"resumen": _resumen([]),
		"auditorias": [],
		"indicadores": [],
	}
	if not proceso:
		return salida
	elegidas = [a for a in todas if a.proceso == proceso and a.estado in TERMINADAS
				and (not periodo or a.periodo_academico == periodo)]
	programas = _programas({a.programa_sede for a in elegidas if a.programa_sede})
	filas, puntos_de, _h = _filas(elegidas, programas)
	fechas = {a.name: a.fecha_fin for a in elegidas}
	filas.sort(key=lambda f: (f["cumplimiento"] is None, -(f["cumplimiento"] or 0), etiqueta(f)))
	salida.update({
		"proceso": {"codigo": proceso, "nombre": nombres_proceso.get(proceso) or proceso,
					"tipo": niveles.get(proceso)},
		"agrupado_por": AGRUPADO_PROGRAMA if any(f["programa_sede"] for f in filas) else AGRUPADO_CAMPUS,
		"resumen": _resumen(filas),
		"auditorias": [{
			"auditoria": f["auditoria"], "etiqueta": etiqueta(f), "programa": f["programa"],
			"sede_nombre": f["sede_nombre"], "estado": f["estado"], "oficial": f["oficial"], "periodo": f["periodo"],
			"fecha_fin": str(fechas[f["auditoria"]]) if fechas.get(f["auditoria"]) else None,
			**{k: f[k] for k in ("puntos", "posibles", "cumplimiento", "conformes", "parciales", "no_conformes",
								 "no_aplica", "indicadores_con_dato", "indicadores_en_meta")},
		} for f in filas],
		"indicadores": _indicadores(puntos_de),
	})
	return salida


@frappe.whitelist(methods=["GET"])
def carga(periodo=None):
	"""Cuántas auditorías tiene cada auditor en el periodo, por estado.

	Respuesta::

		{"dpgc": bool, "periodo": str | None, "periodos": [str],
		 "auditores": [{"usuario", "nombre", "unidad", "total", "pendientes", "en_curso", "devueltas",
		                "finalizadas", "vencidas"}]}

	Cuenta a cada miembro del equipo de las auditorías que el usuario puede leer (sin las anuladas). Sin
	`periodo`, el más reciente. `pendientes` = Planificada; `en_curso` = En ejecución (las devueltas también,
	y además se cuentan aparte); `finalizadas` = terminadas. Para la DPGC salen también los auditores sin
	ninguna auditoría en el periodo, para repartir la carga.
	"""
	mis_perfiles = perfiles(frappe.get_roles(frappe.session.user))
	todas = [a for a in _auditorias({}) if a.estado != ANULADA]
	periodos = sorted({a.periodo_academico for a in todas if a.periodo_academico}, reverse=True)
	periodo = periodo or (periodos[0] if periodos else None)
	elegidas = [a for a in todas if not periodo or a.periodo_academico == periodo]
	filas, _p, _h = _filas(elegidas, _programas({a.programa_sede for a in elegidas if a.programa_sede}))
	de = {f["auditoria"]: f for f in filas}
	equipo = frappe.get_all("Equipo Auditoria", limit=0, fields=["parent", "usuario"], filters={
		"parenttype": "Auditoria", "parent": ["in", list(de) or [""]], "usuario": ["is", "set"]})
	usuarios = {m.usuario for m in equipo}
	dpgc = "dpgc" in mis_perfiles
	if dpgc:
		usuarios |= set(frappe.get_all("Has Role", pluck="parent", limit=0, filters={
			"parenttype": "User", "role": ROL_AUDITOR}))
		activos = set(frappe.get_all("User", pluck="name", limit=0,
									 filters={"name": ["in", list(usuarios) or [""]], "enabled": 1}))
		usuarios = {u for u in usuarios if u in activos or any(m.usuario == u for m in equipo)}
	nombres = _nombres(usuarios)
	unidades = _unidades(usuarios)
	salida = {u: {"usuario": u, "nombre": nombres.get(u) or u, "unidad": unidades.get(u), "total": 0,
				  "pendientes": 0, "en_curso": 0, "devueltas": 0, "finalizadas": 0, "vencidas": 0}
			  for u in usuarios}
	for m in {(m.parent, m.usuario) for m in equipo}:
		f, fila = de[m[0]], salida[m[1]]
		fila["total"] += 1
		fila["pendientes"] += f["estado"] == "Planificada"
		fila["en_curso"] += f["estado"] == "En ejecucion"
		fila["devueltas"] += f["devuelta"]
		fila["finalizadas"] += f["estado"] in TERMINADAS
		fila["vencidas"] += f["vencida"]
	return {"dpgc": dpgc, "periodo": periodo, "periodos": periodos,
			"auditores": sorted(salida.values(), key=lambda u: (-u["total"], u["nombre"]))}


# ------------------------------------------------------------------------------------------------- agregados
def _resumen(filas):
	puntos = sum(f["puntos"] for f in filas)
	posibles = sum(f["posibles"] for f in filas)
	return {"auditorias": len(filas), "oficiales": sum(bool(f["oficial"]) for f in filas),
			"puntos": puntos, "posibles": posibles, "cumplimiento": ap.cumplimiento(puntos, posibles),
			"indicadores_con_dato": sum(f["indicadores_con_dato"] for f in filas),
			"indicadores_en_meta": sum(f["indicadores_en_meta"] for f in filas)}


def _indicadores(puntos_de):
	"""Cada indicador del proceso, en su orden, con su valor y su resultado en cada auditoría."""
	orden, salida = [], {}
	for auditoria, puntos in puntos_de.items():
		for x in puntos:
			if x["tipo"] != ap.INDICADOR:
				continue
			if x["codigo"] not in salida:
				orden.append((x["procedimiento"] or "", x["orden"], x["codigo"]))
				salida[x["codigo"]] = {"codigo": x["codigo"], "nombre": x["nombre"], "meta": x["meta"],
									   "por_auditoria": {}}
			salida[x["codigo"]]["por_auditoria"][auditoria] = {
				"valor": x["valor_obtenido"],
				"resultado": x["resultado"] if x["resultado"] in (ap.CONFORME, ap.NO_CONFORME) else None}
	return [salida[c] for _p, _o, c in sorted(orden)]


def _unidades(usuarios):
	"""{usuario: nombre de su unidad} («Unidad a la que pertenece»)."""
	if not usuarios:
		return {}
	filas = frappe.get_all("User", filters={"name": ["in", list(usuarios)]}, limit=0,
						   fields=["name", "sgc_unidad_organica"])
	nombres = _titulos("Unidad Organica", "nombre", {f.sgc_unidad_organica for f in filas})
	return {f.name: nombres.get(f.sgc_unidad_organica) or f.sgc_unidad_organica
			for f in filas if f.sgc_unidad_organica}

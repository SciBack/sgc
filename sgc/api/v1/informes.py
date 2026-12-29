"""Informes de auditoría desde la capa de presentación (`/sgc/auditoria/informes`, 1.25.0).

Es la pantalla «Informes» del sistema de auditoría de la DPGC, con el ciclo del SGC:

- **Individual**, uno por auditoría verificada: se redacta (resumen, conclusiones y recomendaciones), se envía a la
  DPGC, lo aprueba alguien independiente y se distribuye. Aprobado, el resultado de la auditoría es oficial.
- **Consolidado**, de un periodo y, si se quiere, de un proceso: la cobertura y los resultados por tipo de proceso,
  facultad, campus, modalidad y programa. Solo se lee y se descarga; dice cuánto de lo que cuenta es oficial.

Con el **informe directo** (1.28.0) lo redacta la dirección de calidad y, en vez de aprobarlo otra persona, lo confirma
quien auditó: `enviar` se lo pasa, o lo deja oficial si la auditó quien lo envía.

Las cifras salen siempre de las listas de verificación (`auditoria._filas`). `propuesta` redacta un borrador con esas
cifras y las notas del auditor, sin inteligencia artificial: quien firma el informe lo revisa y lo cambia.

No reimplementa reglas: cada paso es una transición del flujo, y lo que exige (informe no vacío, aprobador
independiente, destinatarios) lo deciden `informe_auditoria.py` y el flujo. Aprobar y devolver son los de
`sgc.api.v1.verificacion`.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import html
import re

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow
from frappe.utils import cint

from sgc import auditoria_puntaje as ap
from sgc.api.v1 import auditoria as base
from sgc.api.v1 import verificacion as ver
from sgc.api.v1.ejecucion import enviar_informe
from sgc.sgc_auditoria.doctype.informe_auditoria.informe_auditoria import (
	APROBADOS,
	POR_CONFIRMAR,
	auditores_de,
)

INFORME = "Informe Auditoria"
DISTRIBUIR = "Distribuir"
FORMATO = "Informe de Auditoria"
PLANTILLA = "templates/auditoria/consolidado.html"
REDACTABLES = ("Verificada", "Informe emitido")


def grupo_de(informe):
	"""Las pestañas de la pantalla: por redactar (sin informe, en borrador o devuelto), por aprobar o confirmar, y
	aprobados."""
	if not informe or informe["estado"] == "Borrador":
		return "redactar"
	return "aprobar" if informe["estado"] in ("En revision", POR_CONFIRMAR) else "aprobados"


# --------------------------------------------------------------------------------------------------- lecturas
@frappe.whitelist(methods=["GET"])
def informes():
	"""Los informes individuales que le tocan a quien llama.

	La DPGC ve todas las auditorías verificadas, con informe o sin él; el auditor, las suyas y los aprobados; los
	demás, solo los aprobados. Respuesta::

		{"dpgc": bool, "periodos": [..], "procesos": [{"value", "label"}],
		 "informes": [fila del tablero + {"grupo", "nivel", "informe": {"nombre", "estado", "emitido_por", "fecha",
		              "aprobado_por", "fecha_aprobacion", "observaciones", "destinatarios"} | None,
		              "acciones": [..], "sin_aprobar": texto | None}]}

	`acciones`: redactar, aprobar_informe, devolver_informe, distribuir, cerrar. `sin_aprobar` dice por qué quien
	llama no puede aprobar un informe que está en revisión.

	1.28.0: `directo` y, en cada fila, `propia` (la auditó quien llama); en el informe, `confirma`, `confirmado_por`,
	`fecha_confirmacion` y `sin_confirmar` (el motivo si quedó oficial sin la confirmación); y las acciones confirmar,
	observar y hacer_oficial (`sgc.api.v1.verificacion`).
	"""
	usuario = frappe.session.user
	perfiles = base.perfiles(frappe.get_roles())
	dpgc = "dpgc" in perfiles
	auditorias = base._auditorias({"estado": ["in", list(base.VERIFICADAS)]})
	filas, _p, _h = base._filas(auditorias, base._programas({a.programa_sede for a in auditorias if a.programa_sede}))
	de_auditoria = {a.name: a.informe for a in auditorias}
	datos = _datos_informes([i for i in de_auditoria.values() if i])
	mias = base._mias(usuario, list(de_auditoria))
	equipos = _equipos(list(de_auditoria))
	cortes = ap.umbrales()
	salida = []
	for f in filas:
		nombre = f["auditoria"]
		informe = datos.get(de_auditoria[nombre])
		oficial = bool(informe and informe["estado"] in APROBADOS)
		if not (dpgc or oficial or ("auditor" in perfiles and nombre in mias)):
			continue
		if not informe and f["estado"] not in REDACTABLES:
			continue  # cerrada antes de que el SGC exigiera el informe: ya no hay nada que redactar
		f.pop("por_registro", None)
		salida.append({
			**f,
			"grupo": grupo_de(informe),
			"nivel": ap.nivel(f["cumplimiento"], cortes),
			"propia": usuario in auditores_de(nombre),
			"informe": {k: v for k, v in informe.items() if not k.startswith("_")} if informe else None,
			**_acciones(f, informe, dpgc, nombre in mias, equipos.get(nombre, set()), usuario),
		})
	return {
		"dpgc": dpgc,
		"directo": ap.informe_directo(),
		"periodos": sorted({f["periodo"] for f in salida if f["periodo"]}, reverse=True),
		"procesos": _procesos({f["proceso"] for f in salida}),
		"informes": salida,
	}


def _acciones(fila, informe, dpgc, mia, equipo, usuario):
	acciones, motivo = [], None
	if _redacta(dpgc, mia) and fila["estado"] in REDACTABLES and (not informe or informe["estado"] == "Borrador"):
		acciones.append("redactar")
	if informe and informe["estado"] != "Borrador":
		acciones += [a for a in ver._acciones(fila["auditoria"], informe)
					 if a in ("aprobar_informe", "devolver_informe", "cerrar", "confirmar", "observar", "hacer_oficial")]
	if "aprobar_informe" in acciones and usuario in {informe["_owner"], informe["_emisor"]} | equipo:
		acciones.remove("aprobar_informe")
		motivo = _("Lo aprueba otra persona de la DPGC: usted lo redactó o participó en la auditoría.")
	if informe and informe["estado"] == "Aprobado" and dpgc:
		acciones.append("distribuir")
	return {"acciones": acciones, "sin_aprobar": motivo}


def _redacta(dpgc, mia):
	"""Redacta el equipo de la auditoría, o la DPGC que además es auditora: el flujo exige el rol de auditor. Con el
	informe directo (1.28.0) lo redacta quien lo emite: la DPGC."""
	if ap.informe_directo():
		return dpgc
	return base.ROL_AUDITOR in frappe.get_roles() and (dpgc or mia)


def _datos_informes(nombres):
	if not nombres:
		return {}
	try:
		filas = frappe.get_list(INFORME, filters={"name": ["in", nombres]}, limit=0, fields=[
			"name", "estado", "owner", "emitido_por", "fecha_emision", "aprobado_por", "fecha_aprobacion",
			"observaciones_revision", "destinatarios", "resumen_ejecutivo", "conclusiones", "confirma", "confirmado_por",
			"fecha_confirmacion", "motivo_sin_confirmar"])
	except frappe.PermissionError:
		return {}
	personas = base._nombres({u for i in filas for u in (i.emitido_por, i.aprobado_por, i.confirma, i.confirmado_por)
							if u})
	return {i.name: {
		"nombre": i.name, "estado": i.estado, "emitido_por": personas.get(i.emitido_por),
		"fecha": str(i.fecha_emision) if i.fecha_emision else None, "aprobado_por": personas.get(i.aprobado_por),
		"fecha_aprobacion": str(i.fecha_aprobacion) if i.fecha_aprobacion else None,
		"observaciones": i.observaciones_revision, "destinatarios": i.destinatarios,
		"confirma": personas.get(i.confirma), "confirmado_por": personas.get(i.confirmado_por),
		"fecha_confirmacion": str(i.fecha_confirmacion) if i.fecha_confirmacion else None,
		"sin_confirmar": i.motivo_sin_confirmar,
		"_owner": i.owner, "_emisor": i.emitido_por,
	} for i in filas}


def _equipos(auditorias):
	salida = {}
	if auditorias:
		for m in frappe.get_all("Equipo Auditoria", filters={"parenttype": "Auditoria", "parent": ["in", auditorias]},
								fields=["parent", "usuario"], limit=0):
			salida.setdefault(m.parent, set()).add(m.usuario)
	return salida


def _procesos(codigos):
	titulos = base._titulos("Proceso", "proceso", codigos)
	return sorted(({"value": c, "label": f"{c} · {titulos[c]}" if titulos.get(c) else c} for c in codigos if c),
				  key=lambda p: p["label"])


@frappe.whitelist(methods=["GET"])
def redaccion(auditoria):
	"""Lo que hace falta para redactar o leer el informe de una auditoría.

	Respuesta: {"auditoria": fila, "nivel", "puede_redactar": bool, "informe": {"nombre", "estado", "observaciones",
	"resumen", "conclusiones", "recomendaciones"}, "atencion": [{"codigo", "nombre", "tipo", "resultado", "nota",
	"valor", "meta"}], "hallazgos": [{"hallazgo", "tipo", "descripcion", "estado"}], "propuesta": {"resumen",
	"conclusiones", "recomendaciones"}}. `atencion`: lo no conforme, parcial u observado y los indicadores fuera de
	su meta.
	"""
	doc = frappe.get_doc("Auditoria", auditoria)
	doc.check_permission("read")
	filas, puntos_de, _h = base._filas(base._auditorias({"name": auditoria}),
									   base._programas({doc.programa_sede} if doc.programa_sede else set()))
	fila = filas[0]
	fila.pop("por_registro")
	informe = frappe.get_doc(INFORME, doc.informe) if doc.informe else None
	if informe:
		informe.check_permission("read")
	perfiles = base.perfiles(frappe.get_roles())
	mia = auditoria in base._mias(frappe.session.user, [auditoria])
	oficial = bool(informe and informe.estado in APROBADOS)
	if not ("dpgc" in perfiles or mia or oficial):
		frappe.throw(_("El informe de esta auditoría aún no está aprobado."), frappe.PermissionError)
	puntos = puntos_de.get(auditoria, [])
	atencion = [_atencion(p) for p in puntos if _pide_atencion(p)]
	hallazgos = frappe.get_list("Hallazgo Auditoria", filters={"auditoria": auditoria}, order_by="creation asc", limit=0,
								fields=["name as hallazgo", "tipo", "descripcion", "estado"])
	nivel = ap.nivel(fila["cumplimiento"], ap.umbrales())
	return {
		"auditoria": fila,
		"nivel": nivel,
		"puede_redactar": bool(_redacta("dpgc" in perfiles, mia) and doc.estado in REDACTABLES
							   and (not informe or informe.estado == "Borrador")),
		"informe": {
			"nombre": informe.name if informe else None,
			"estado": informe.estado if informe else None,
			"observaciones": informe.observaciones_revision if informe else None,
			"resumen": a_texto(informe.resumen_ejecutivo) if informe else "",
			"conclusiones": (informe.conclusiones or "") if informe else "",
			"recomendaciones": (informe.recomendaciones or "") if informe else "",
		},
		"atencion": atencion,
		"hallazgos": hallazgos,
		"propuesta": propuesta(fila, puntos, nivel),
	}


def _pide_atencion(p):
	if p["tipo"] == ap.INDICADOR:
		return p["resultado"] == ap.NO_CONFORME
	return p["resultado"] in (ap.NO_CONFORME, ap.PARCIAL, ap.OBSERVACION)


def _nombre(p):
	"""El nombre corto del punto: sin la coletilla del indicador («: ¿alcanza la meta (…)?») y, si lleva título y
	pregunta («2.1. Preparación ¿El programa tenía…?»), solo el título."""
	nombre = re.split(r":\s*¿alcanza la meta", p["nombre"] or "", maxsplit=1)[0].strip()
	titulo = nombre.split("¿", 1)[0].strip(" :.-")
	return titulo if len(re.findall(r"[^\W\d_]{2,}", titulo)) >= 2 else nombre


def _nota(p):
	"""La nota del auditor, salvo la de un punto con datos personales o sensibles: el informe sale del equipo."""
	return None if p.get("sensible") else (p["observacion"] or "").strip() or None


def _en_linea(texto):
	"""La nota en una sola línea y sin su guion inicial, para ponerla como elemento de una lista."""
	return re.sub(r"\s+", " ", re.sub(r"(^|\n)\s*[-•]\s*", r"\1", texto)).strip()


def _atencion(p):
	return {"codigo": p["codigo"], "nombre": _nombre(p), "tipo": p["tipo"], "resultado": p["resultado"],
			"nota": _nota(p), "valor": p["valor_obtenido"], "meta": p["meta"]}


# -------------------------------------------------------------------------------------------------- redacción
def porcentaje(v):
	"""«93.3 %». El redondeo nunca sube la cifra a un entero que no alcanza (89.96 no es 90)."""
	for decimales in (1, 2, 3, 4):
		r = round(v, decimales)
		if not (r == int(r) and r > v):
			break
	return f"{r:g} %"


def _cuenta(n, uno, varios):
	return f"{n} {uno if n == 1 else varios}"


def propuesta(fila, puntos, nivel):
	"""Un borrador del informe hecho solo con las cifras de la auditoría y las notas del auditor."""
	registros = [p for p in puntos if p["tipo"] != ap.INDICADOR]
	de = {r: [p for p in registros if p["resultado"] == r]
		  for r in (ap.CONFORME, ap.OBSERVACION, ap.PARCIAL, ap.NO_CONFORME, ap.NO_APLICA)}
	fuera = [p for p in puntos if p["tipo"] == ap.INDICADOR and p["resultado"] == ap.NO_CONFORME]
	ambito = " · ".join(x for x in (fila["programa"], fila["sede_nombre"], fila["periodo"]) if x)
	resumen = [f"La auditoría interna {fila['auditoria']} evaluó {_cuenta(len(registros), 'registro', 'registros')} de "
			   f"{ambito}."]
	if fila["cumplimiento"] is not None:
		resumen.append(f"El cumplimiento fue de {porcentaje(fila['cumplimiento'])} ({fila['puntos']:g} de "
					   f"{fila['posibles']:g} puntos): nivel {(nivel or '').lower()}.")
	partes = [_cuenta(len(de[r]), uno, varios) for r, uno, varios in (
		(ap.CONFORME, "conforme", "conformes"), (ap.OBSERVACION, "con observación", "con observación"),
		(ap.PARCIAL, "parcialmente conforme", "parcialmente conformes"),
		(ap.NO_CONFORME, "no conforme", "no conformes"), (ap.NO_APLICA, "no aplica", "no aplican")) if de[r]]
	if partes:
		resumen.append(f"Resultado de los registros: {', '.join(partes)}.")
	if fila["indicadores_con_dato"]:
		resumen.append(f"Alcanzan su meta {fila['indicadores_en_meta']} de "
					   f"{_cuenta(fila['indicadores_con_dato'], 'indicador', 'indicadores')} con dato.")

	conclusiones = []
	incumplen = de[ap.NO_CONFORME] + de[ap.PARCIAL]
	if incumplen:
		conclusiones.append("No se cumplen, o se cumplen en parte:\n" + "\n".join(f"- {_nombre(p)}" for p in incumplen))
	elif registros:
		conclusiones.append("Todos los registros evaluados cumplen.")
	if de[ap.OBSERVACION]:
		conclusiones.append("Con observaciones por atender:\n"
							+ "\n".join(f"- {_nombre(p)}" for p in de[ap.OBSERVACION]))
	if fuera:
		conclusiones.append("Indicadores que no alcanzan su meta:\n" + "\n".join(
			f"- {_nombre(p)}" + (f": {p['valor_obtenido']:g} frente a {p['meta']:g}"
								 if p["valor_obtenido"] is not None and p["meta"] is not None else "") for p in fuera))

	recomendaciones = [f"- {_nombre(p)}: {_en_linea(_nota(p))}" for p in incumplen + de[ap.OBSERVACION] if _nota(p)]
	return {
		"resumen": " ".join(resumen),
		"conclusiones": "\n\n".join(conclusiones),
		"recomendaciones": ("Atender lo que anotó el equipo auditor:\n" + "\n".join(recomendaciones)
							if recomendaciones else ""),
	}


def a_texto(contenido):
	"""El resumen ejecutivo (Text Editor, HTML) como texto con saltos de línea."""
	texto = re.sub(r"<br\s*/?>|</(p|div|li|h\d)>", "\n", contenido or "", flags=re.I)
	return html.unescape(re.sub(r"<[^>]+>", "", texto)).strip()


def a_html(texto):
	return "".join(f"<p>{html.escape(l, quote=False)}</p>" for l in (texto or "").strip().split("\n") if l.strip())


# ------------------------------------------------------------------------------------------------- escrituras
@frappe.whitelist(methods=["POST"])
def guardar(auditoria, resumen=None, conclusiones=None, recomendaciones=None):
	"""Guarda el borrador del informe (lo crea si no existe). No lo envía."""
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("read")
	mia = auditoria in base._mias(frappe.session.user, [auditoria])
	if not _redacta("dpgc" in base.perfiles(frappe.get_roles()), mia):
		frappe.throw(_("El informe lo redacta el equipo de la auditoría."), frappe.PermissionError)
	if aud.estado not in REDACTABLES:
		frappe.throw(_("El informe se redacta cuando la DPGC verificó la auditoría."), title=_("Auditoría sin verificar"))
	informe = frappe.get_doc(INFORME, aud.informe) if aud.informe else frappe.new_doc(INFORME)
	if informe.estado and informe.estado != "Borrador":
		frappe.throw(_("El informe {0} ya está {1}.").format(informe.name, informe.estado.lower()))
	informe.auditoria = auditoria
	informe.conclusiones = conclusiones
	informe.recomendaciones = recomendaciones
	# El resumen puede llevar formato puesto en el Desk: solo se reescribe si el texto cambió.
	if a_texto(informe.resumen_ejecutivo) != (resumen or "").strip():
		informe.resumen_ejecutivo = a_html(resumen)
	informe.save()
	return redaccion(auditoria)


@frappe.whitelist(methods=["POST"])
def enviar(auditoria, resumen=None, conclusiones=None, recomendaciones=None):
	"""Guarda el informe y lo envía a la DPGC: pasa a revisión y la auditoría, a «Informe emitido».

	Con el informe directo va a quien auditó, para que lo confirme; o queda oficial, si la auditó quien lo envía."""
	guardar(auditoria, resumen, conclusiones, recomendaciones)
	if ap.informe_directo():
		ver.cerrar_directo(auditoria)
	else:
		enviar_informe(auditoria, conclusiones)
	return redaccion(auditoria)


def preparar(auditoria, de_nuevo=False):
	"""El informe de la auditoría listo para emitirse. Sin texto, o con `de_nuevo`, lleva el de `propuesta`."""
	nombre = frappe.db.get_value("Auditoria", auditoria, "informe")
	informe = frappe.get_doc(INFORME, nombre) if nombre else frappe.new_doc(INFORME)
	informe.auditoria = auditoria
	if de_nuevo or not (a_texto(informe.resumen_ejecutivo) or (informe.conclusiones or "").strip()):
		texto = redaccion(auditoria)["propuesta"]
		informe.update({"resumen_ejecutivo": a_html(texto["resumen"]), "conclusiones": texto["conclusiones"],
						"recomendaciones": texto["recomendaciones"]})
	return informe.save()


@frappe.whitelist(methods=["POST"])
def distribuir(informe, destinatarios):
	"""Registra a quién se distribuye el informe aprobado (el flujo exige los destinatarios y sella quién y cuándo)."""
	doc = frappe.get_doc(INFORME, informe)
	doc.check_permission("write")
	doc.destinatarios = destinatarios
	doc.save()
	apply_workflow(frappe.get_doc(INFORME, informe), DISTRIBUIR)
	return {"ok": True}


# ----------------------------------------------------------------------------------------------- consolidado
@frappe.whitelist(methods=["GET"])
def consolidado(periodo=None, proceso=None, solo_oficiales=None):
	"""El informe consolidado de las auditorías terminadas (o, con `solo_oficiales`, de las oficiales).

	Respuesta::

		{"periodo", "proceso", "proceso_nombre", "solo_oficiales", "umbrales", "periodos", "procesos",
		 "oficial": bool, "cobertura": {"programadas", "terminadas", "oficiales", "sin_terminar", "vencidas",
		 "incluidas"}, "total": grupo + {"nivel", "conformes", "observaciones", "parciales", "no_conformes",
		 "no_aplica"}, "por_tipo", "por_proceso", "por_facultad", "por_sede", "por_modalidad", "por_programa":
		 [grupo], "indicadores": [{"codigo", "nombre", "en_meta", "con_dato"}], "incumplimientos": [{"auditoria",
		 "programa", "sede", "codigo", "nombre", "resultado", "nota"}], "seguimiento"}

	El cumplimiento suma puntos: nunca promedia porcentajes. `oficial` es verdadero si todo lo incluido lo es y no
	queda ninguna auditoría fuera.
	"""
	solo = bool(cint(solo_oficiales))
	todas = [a for a in base._auditorias({}) if a.estado != base.ANULADA]
	periodos = sorted({a.periodo_academico for a in todas if a.periodo_academico}, reverse=True)
	procesos = _procesos({a.proceso for a in todas})
	elegidas = [a for a in todas if (not periodo or a.periodo_academico == periodo)
				and (not proceso or a.proceso == proceso)]
	filas, puntos_de, _h = base._filas(elegidas, base._programas({a.programa_sede for a in elegidas if a.programa_sede}))
	terminadas = [f for f in filas if f["estado"] in base.TERMINADAS]
	oficiales = [f for f in filas if f["oficial"]]
	incluidas = oficiales if solo else terminadas
	niveles = base._niveles({f["proceso"] for f in incluidas})
	nombres = {p["value"]: p["label"] for p in procesos}
	total = base._grupo("Total", incluidas)
	cortes = ap.umbrales()
	registros = base._registros({f["auditoria"]: puntos_de.get(f["auditoria"], []) for f in incluidas})
	de_registros = [r for r in registros if r["tipo"] != ap.INDICADOR]
	observaciones = sum(r["observaciones"] for r in de_registros)
	sede = lambda f: re.sub(r"^Sede\s+", "", f["sede_nombre"] or "")  # noqa: E731
	return {
		"periodo": periodo or None,
		"proceso": proceso or None,
		"proceso_nombre": nombres.get(proceso),
		"solo_oficiales": solo,
		"umbrales": cortes,
		"periodos": periodos,
		"procesos": procesos,
		"oficial": bool(incluidas) and len(oficiales) == len(filas),
		"cobertura": {
			"programadas": len(filas), "terminadas": len(terminadas), "oficiales": len(oficiales),
			"sin_terminar": len(filas) - len(terminadas), "vencidas": sum(f["vencida"] for f in filas),
			"incluidas": len(incluidas)},
		"total": {
			**total,
			"nivel": ap.nivel(total["cumplimiento"], cortes),
			"conformes": sum(r["conformes"] for r in de_registros) - observaciones,
			"observaciones": observaciones,
			**{k: sum(r[k] for r in de_registros) for k in ("parciales", "no_conformes", "no_aplica")}},
		"por_tipo": base._agrupar(incluidas, lambda f: niveles.get(f["proceso"]), "Sin tipo"),
		"por_proceso": base._agrupar(incluidas, lambda f: nombres.get(f["proceso"]), "Sin proceso"),
		"por_facultad": base._agrupar(incluidas, lambda f: f["facultad_nombre"], "Sin facultad"),
		"por_sede": base._agrupar(incluidas, sede, "Sin campus"),
		"por_modalidad": base._agrupar(incluidas, lambda f: f["modalidad"], "Sin modalidad"),
		"por_programa": base._agrupar(incluidas, lambda f: " · ".join(x for x in (f["programa"], sede(f)) if x),
									  "Sin programa"),
		"indicadores": [{"codigo": r["codigo"], "nombre": _nombre(r), "en_meta": r["conformes"],
						 "con_dato": r["conformes"] + r["no_conformes"]}
						for r in registros if r["tipo"] == ap.INDICADOR and r["conformes"] + r["no_conformes"]],
		"incumplimientos": [
			{"auditoria": f["auditoria"], "programa": f["programa"], "sede": sede(f), "codigo": p["codigo"],
			 "nombre": _nombre(p), "resultado": p["resultado"], "nota": _nota(p)}
			for f in incluidas for p in puntos_de.get(f["auditoria"], [])
			if p["tipo"] != ap.INDICADOR and p["resultado"] in (ap.NO_CONFORME, ap.PARCIAL)],
		"seguimiento": base._seguimiento([f["auditoria"] for f in incluidas]),
	}


# ------------------------------------------------------------------------------------------------------- PDF
def _responder_pdf(nombre, contenido):
	frappe.local.response.filename = f"{nombre}.pdf"
	frappe.local.response.filecontent = contenido
	frappe.local.response.type = "pdf"


@frappe.whitelist(methods=["GET"])
def pdf(informe):
	"""El PDF del informe individual, con el formato estándar «Informe de Auditoria»."""
	doc = frappe.get_doc(INFORME, informe)
	doc.check_permission("read")
	frappe.local.lang = "es"
	_responder_pdf(informe, frappe.get_print(INFORME, informe, print_format=FORMATO, as_pdf=True, pdf_generator="chrome"))


@frappe.whitelist(methods=["GET"])
def consolidado_pdf(periodo=None, proceso=None, solo_oficiales=None):
	"""El PDF del consolidado, con los mismos datos que la pantalla."""
	from frappe.utils.pdf import get_chrome_pdf

	frappe.local.lang = "es"
	d = consolidado(periodo, proceso, solo_oficiales)
	contenido = frappe.render_template(PLANTILLA, {"d": d, "porcentaje": porcentaje, "hoy": frappe.utils.today()},
									   is_path=True)
	_responder_pdf("-".join(x for x in ("Informe-consolidado", proceso, periodo) if x),
				   get_chrome_pdf(FORMATO, contenido, {}, None, pdf_generator="chrome"))

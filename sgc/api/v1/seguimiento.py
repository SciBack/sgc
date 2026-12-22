"""Seguimiento de las acciones de mejora de la auditoría (`/sgc/auditoria/seguimiento`, 1.26.0).

La pantalla de seguimiento del sistema de auditoría de la DPGC: un ítem por cada hallazgo de una auditoría con el
informe aprobado, que recorre la cadena **hallazgo → acción de mejora → evidencias → revisión**. El responsable de
calidad registra la acción, adjunta sus evidencias y la presenta; la dirección de calidad la da por atendida o la
observa.

No hay un documento nuevo: el ítem **es** el hallazgo de auditoría con su `Accion Mejora`, y cada paso es una transición
del flujo de esa acción:

- registrar la acción → se crea y se **inicia**;
- presentarla → **Marcar ejecutada** (con al menos una evidencia);
- atendida → **Verificar eficaz** (nadie verifica la que registró) y se cierra el hallazgo si no es una no conformidad:
  esas se cierran por su propio flujo, donde ISO 9001 §10.2 pide el análisis de causas;
- observada → **Observar**, con lo que falta: vuelve al responsable.

Quién ve cada ítem lo decide la auditoría de la que sale (un responsable acotado a su programa solo ve los suyos).
El plazo de un hallazgo sin acción es `sgc_auditoria_dias_seguimiento` días desde que se aprobó el informe (30 si la
institución no lo define); con acción, su fecha de compromiso.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_transitions, has_approval_access
from frappe.utils import add_days, cint, getdate, strip_html, today

from sgc.api.v1.auditoria import _auditorias, _filas, _nombres, _programas, perfiles
from sgc.sgc_auditoria.doctype.hallazgo_auditoria.hallazgo_auditoria import TIPO_A_NC
from sgc.sgc_auditoria.doctype.informe_auditoria.informe_auditoria import APROBADOS

HALLAZGO = "Hallazgo Auditoria"
ACCION = "Accion Mejora"
NO_CONFORMIDADES = ("No conformidad mayor", "No conformidad menor")
MINIMO_TEXTO = 10
INICIAR, PRESENTAR = "Iniciar", "Marcar ejecutada"
ATENDER, OBSERVAR = "Verificar eficaz", "Observar"
CERRAR = "Cerrar"
EDITABLES = ("Planificada", "En ejecucion", "Verificada no eficaz")
GRUPOS = {"por_atender": "atencion", "en_proceso": "atencion", "observada": "atencion", "vencida": "vencidos",
		  "presentada": "revision", "atendida": "atendidos"}


def dias_de_plazo():
	"""Días que tiene un hallazgo sin acción registrada desde que se aprobó el informe."""
	return cint((frappe.conf or {}).get("sgc_auditoria_dias_seguimiento")) or 30


def estado_de(hallazgo_estado, accion, vence, hoy):
	"""El estado del ítem. «Vencida» manda sobre todo lo que aún depende del responsable."""
	if (accion and accion["estado"] == "Verificada eficaz") or (not accion and hallazgo_estado == "Cerrado"):
		return "atendida"
	if accion and accion["estado"] == "Ejecutada":
		return "presentada"
	if vence and getdate(vence) < getdate(hoy):
		return "vencida"
	if accion and (accion["estado"] == "Verificada no eficaz" or accion["observacion"]):
		return "observada"
	return "en_proceso" if accion else "por_atender"


@frappe.whitelist(methods=["GET"])
def seguimiento():
	"""Los hallazgos en seguimiento que el usuario puede ver.

	Respuesta::

		{"revisa": bool, "atiende": bool, "hoy", "dias_plazo": int, "periodos": [str],
		 "esperan_informe": int, "sin_hallazgo": int,
		 "personas": [{"usuario", "nombre"}],
		 "items": [{"hallazgo", "tipo", "descripcion", "registro", "auditoria", "programa", "sede_nombre", "modalidad",
		            "periodo", "procedimientos", "no_conformidad", "estado", "grupo", "vence", "dias",
		            "fuera_de_plazo", "otras_acciones": int,
		            "accion": {"nombre", "estado", "descripcion", "fecha", "responsable", "responsable_nombre",
		                       "observacion", "fecha_presentacion"} | None,
		            "evidencias": int, "puede": ["atender" | "revisar"]}]}

	`revisa`: dirección de calidad; `atiende`: puede registrar acciones. `esperan_informe`: hallazgos de auditorías cuyo
	informe aún no se aprueba (entran al seguimiento cuando se apruebe). `sin_hallazgo`: puntos no conformes de los que
	nadie levantó un hallazgo. `estado`: por_atender, en_proceso, presentada, observada, atendida o vencida. `personas`:
	a quién se le puede encargar una acción (solo para quien atiende).
	"""
	items, esperan, sin_hallazgo = _items()
	atiende = bool(frappe.has_permission(ACCION, "create"))
	return {
		"revisa": "dpgc" in perfiles(frappe.get_roles()),
		"atiende": atiende,
		"hoy": str(getdate(today())),
		"dias_plazo": dias_de_plazo(),
		"periodos": sorted({i["periodo"] for i in items if i["periodo"]}, reverse=True),
		"esperan_informe": esperan,
		"sin_hallazgo": sin_hallazgo,
		"personas": _personas() if atiende else [],
		"items": items,
	}


@frappe.whitelist(methods=["GET"])
def detalle(hallazgo):
	"""Un ítem con su cadena completa: el de la lista más {"evidencias_lista": [{"nombre", "titulo", "url", "fecha",
	"por", "vigente"}], "historial": [{"texto", "por", "fecha"}], "sin_revisar": str | None}.

	`sin_revisar` dice por qué una acción presentada no la puede revisar quien llama (la registró esa misma persona).
	"""
	item = _item(hallazgo)
	accion = item["accion"]["nombre"] if item["accion"] else None
	item["evidencias_lista"] = _evidencias(accion)
	item["historial"] = _historial(accion)
	item["sin_revisar"] = None
	if item["estado"] == "presentada" and "dpgc" in perfiles(frappe.get_roles()) and "revisar" not in item["puede"]:
		item["sin_revisar"] = _("Usted registró esta acción: la revisa otra persona de la dirección de calidad.")
	return item


# --------------------------------------------------------------------------------------------- escrituras
@frappe.whitelist(methods=["POST"])
def guardar(hallazgo, descripcion, fecha=None, responsable=None):
	"""Registra la acción de mejora del hallazgo, o corrige la que ya tiene. La primera vez queda iniciada.

	Sin responsable, quien la registra; sin fecha, el plazo del hallazgo. Una vez iniciada, la fecha de compromiso solo la
	cambia la dirección de calidad: si no, ningún plazo vencería nunca.
	"""
	item = _item(hallazgo)
	descripcion = (descripcion or "").strip()
	if len(descripcion) < MINIMO_TEXTO:
		frappe.throw(_("Describa la acción de mejora (mínimo {0} caracteres).").format(MINIMO_TEXTO))
	if item["accion"]:
		doc = _accion_editable(item)
		if fecha and doc.estado != "Planificada" and getdate(fecha) != getdate(doc.fecha_compromiso) and (
				"dpgc" not in perfiles(frappe.get_roles())):
			frappe.throw(_("La fecha de compromiso ya está fijada: para ampliarla, pídalo a la dirección de calidad."),
						 title=_("Plazo fijado"))
	else:
		if item["estado"] == "atendida":
			frappe.throw(_("El hallazgo {0} ya está cerrado.").format(hallazgo))
		doc = frappe.new_doc(ACCION)
		doc.update({"tipo": "Mejora" if item["tipo"] == "Oportunidad de mejora" else "Correctiva",
					"hallazgo_auditoria": hallazgo, "fecha_compromiso": item["vence"],
					"responsable": frappe.session.user})
	doc.descripcion = descripcion
	if fecha:
		doc.fecha_compromiso = getdate(fecha)
	if responsable:
		doc.responsable = responsable
	doc.save()
	_transitar(doc.name, INICIAR, exigir=False)
	return detalle(hallazgo)


@frappe.whitelist(methods=["POST"])
def adjuntar(hallazgo, titulo=None, archivo=None, enlace=None, reemplaza=None):
	"""Añade una evidencia a la acción (archivo ya subido con `upload_file`, o enlace).

	Con `reemplaza`, la evidencia anterior no se borra: deja de estar vigente desde hoy.
	"""
	item = _item(hallazgo)
	if not item["accion"]:
		frappe.throw(_("Registre primero la acción de mejora."))
	doc = _accion_editable(item)
	if not (archivo or enlace):
		frappe.throw(_("Adjunte un archivo o escriba el enlace de la evidencia."))
	aud = frappe.db.get_value("Auditoria", item["auditoria"], ["programa_sede", "periodo_academico", "unidad_organica"],
							  as_dict=True)
	nueva = frappe.get_doc({
		"doctype": "Evidencia", "titulo": (titulo or "").strip() or _("Evidencia de {0}").format(doc.name),
		"tipo": "Documento" if archivo else "Enlace", "archivo": archivo, "enlace_url": enlace,
		"programa_sede": aud.programa_sede, "periodo_academico": aud.periodo_academico,
		"unidad_organica": aud.unidad_organica,
		"descripcion": _("Evidencia de la acción {0}, del hallazgo {1}.").format(doc.name, hallazgo),
		"origen_doctype": ACCION, "origen_id": doc.name,
	}).insert()
	if reemplaza:
		vieja = frappe.get_doc("Evidencia", reemplaza)
		if (vieja.origen_doctype, vieja.origen_id) != (ACCION, doc.name):
			frappe.throw(_("La evidencia {0} no es de esta acción.").format(reemplaza))
		vieja.vigencia_hasta = today()
		vieja.save()
		doc.add_comment("Comment", _("Evidencia reemplazada: {0} → {1}").format(vieja.titulo, nueva.titulo))
	doc.evidencia_cierre = nueva.name
	doc.save()
	return detalle(hallazgo)


@frappe.whitelist(methods=["POST"])
def presentar(hallazgo):
	"""Presenta la acción a la dirección de calidad. Exige al menos una evidencia vigente."""
	item = _item(hallazgo)
	if not item["accion"]:
		frappe.throw(_("Registre la acción de mejora antes de presentarla."))
	doc = _accion_editable(item)
	if not any(e["vigente"] for e in _evidencias(doc.name)):
		frappe.throw(_("Adjunte al menos una evidencia antes de presentarla."), title=_("Falta la evidencia"))
	_transitar(doc.name, INICIAR, exigir=False)
	_transitar(doc.name, PRESENTAR)
	return detalle(hallazgo)


@frappe.whitelist(methods=["POST"])
def revisar(hallazgo, resultado, observacion=None):
	"""La dirección de calidad da la acción por `atendida` o la deja `observada` (con lo que falta)."""
	item = _item(hallazgo)
	if item["estado"] != "presentada":
		frappe.throw(_("Solo se revisa una acción presentada."))
	if resultado not in ("atendida", "observada"):
		frappe.throw(_("El resultado de la revisión es «atendida» u «observada»."))
	observacion = (observacion or "").strip()
	doc = frappe.get_doc(ACCION, item["accion"]["nombre"])
	doc.check_permission("write")
	if resultado == "observada":
		if len(observacion) < MINIMO_TEXTO:
			frappe.throw(_("Escriba qué falta (mínimo {0} caracteres).").format(MINIMO_TEXTO),
						 title=_("Falta la observación"))
		doc.observacion_revision = observacion
		doc.save()
		_transitar(doc.name, OBSERVAR)
	else:
		_transitar(doc.name, ATENDER)
		_cerrar_hallazgo(hallazgo, item["tipo"])
	doc.add_comment("Comment", (_("Atendida.") if resultado == "atendida" else _("Observada.")) + (
		f" {observacion}" if observacion else ""))
	return detalle(hallazgo)


def _accion_editable(item):
	doc = frappe.get_doc(ACCION, item["accion"]["nombre"])
	doc.check_permission("write")
	if doc.estado not in EDITABLES:
		frappe.throw(_("La acción ya fue atendida.") if item["estado"] == "atendida" else _(
			"La acción está en revisión de la dirección de calidad: no admite cambios."))
	return doc


def _transitar(accion, transicion, exigir=True):
	doc = frappe.get_doc(ACCION, accion)
	if exigir or transicion in {t.action for t in get_transitions(doc)}:
		apply_workflow(doc, transicion)


def _cerrar_hallazgo(hallazgo, tipo):
	"""Atendida la acción, el hallazgo que no es una no conformidad queda cerrado, si quien revisa puede cerrarlo."""
	if tipo in NO_CONFORMIDADES:
		return
	doc = frappe.get_doc(HALLAZGO, hallazgo)
	if any(t.action == CERRAR and has_approval_access(frappe.session.user, doc, t) for t in get_transitions(doc)):
		apply_workflow(doc, CERRAR)


# ------------------------------------------------------------------------------------------------- lecturas
def _item(hallazgo):
	"""El ítem de un hallazgo que el usuario puede ver; si no lo puede ver, PermissionError."""
	auditoria = frappe.db.get_value(HALLAZGO, hallazgo, "auditoria")
	items, _e, _s = _items(auditoria) if auditoria else ([], 0, 0)
	item = next((i for i in items if i["hallazgo"] == hallazgo), None)
	if not item:
		frappe.throw(_("El hallazgo {0} no está en su seguimiento.").format(hallazgo), frappe.PermissionError)
	return item


def _items(auditoria=None):
	"""(ítems, hallazgos que esperan el informe, puntos no conformes sin hallazgo). Primero lo que vence antes."""
	auditorias = _auditorias({"name": auditoria} if auditoria else {"estado": ["!=", "Anulada"]})
	filas, puntos_de, _h = _filas(auditorias, _programas({a.programa_sede for a in auditorias if a.programa_sede}))
	de = {f["auditoria"]: f for f in filas}
	hallazgos = frappe.get_list(
		HALLAZGO, limit=0, order_by="creation asc", fields=["name", "auditoria", "tipo", "descripcion", "estado", "no_conformidad"],
		filters={"auditoria": ["in", list(de) or [""]], "tipo": ["in", list(TIPO_A_NC)]})
	aprobado = _aprobados(list(de))
	acciones = _acciones(hallazgos)
	evidencias = _cuenta_evidencias([a["nombre"] for lista in acciones.values() for a in lista])
	registros = {p["hallazgo"]: p["codigo"] for ps in puntos_de.values() for p in ps if p["hallazgo"]}
	hoy, plazo, crea = getdate(today()), dias_de_plazo(), bool(frappe.has_permission(ACCION, "create"))
	revisa = "dpgc" in perfiles(frappe.get_roles())
	items, esperan = [], 0
	for h in hallazgos:
		f, suyas = de[h.auditoria], acciones.get(h.name, [])
		if h.auditoria not in aprobado and not suyas:
			esperan += 1
			continue
		# La que está en marcha; si todas terminaron, la última.
		accion = next((a for a in suyas if a["estado"] != "Verificada eficaz"), suyas[-1] if suyas else None)
		desde = aprobado.get(h.auditoria)
		vence = (accion or {}).get("fecha") or (str(getdate(add_days(desde, plazo))) if desde else None)
		estado = estado_de(h.estado, accion, vence, hoy)
		presentada = (accion or {}).get("fecha_presentacion")
		puede = []
		if estado not in ("presentada", "atendida") and (frappe.has_permission(ACCION, "write", accion["nombre"])
														 if accion else crea) and crea:
			puede.append("atender")
		if estado == "presentada" and revisa and _puede_verificar(accion["nombre"]):
			puede.append("revisar")
		items.append({
			"hallazgo": h.name, "tipo": h.tipo, "descripcion": strip_html(h.descripcion or "").strip(),
			"registro": registros.get(h.name), "auditoria": h.auditoria,
			**{k: f[k] for k in ("programa", "sede_nombre", "modalidad", "periodo", "procedimientos")},
			"no_conformidad": h.no_conformidad, "estado": estado, "grupo": GRUPOS[estado], "vence": vence,
			"dias": (getdate(vence) - hoy).days if vence else None,
			"fuera_de_plazo": bool(presentada and vence and getdate(presentada) > getdate(vence)),
			"otras_acciones": max(0, len(suyas) - 1), "accion": accion,
			"evidencias": evidencias.get(accion["nombre"], 0) if accion else 0, "puede": puede,
		})
	items.sort(key=lambda i: (i["estado"] == "atendida", i["vence"] or "9999", i["hallazgo"]))
	return items, esperan, sum(f["sin_hallazgo"] for f in filas)


def _puede_verificar(accion):
	doc = frappe.get_doc(ACCION, accion)
	return any(t.action == ATENDER and has_approval_access(frappe.session.user, doc, t) for t in get_transitions(doc))


def _aprobados(auditorias):
	"""{auditoría: fecha en que se aprobó su informe}."""
	return {i.auditoria: i.fecha_aprobacion or i.modified for i in frappe.get_all(
		"Informe Auditoria", filters={"auditoria": ["in", auditorias or [""]], "estado": ["in", APROBADOS]},
		fields=["auditoria", "fecha_aprobacion", "modified"], limit=0)}


def _acciones(hallazgos):
	"""{hallazgo: [acción]}: las que cuelgan del hallazgo o de la no conformidad a la que escaló, por antigüedad."""
	de_nc = {h.no_conformidad: h.name for h in hallazgos if h.no_conformidad}
	nombres = [h.name for h in hallazgos]
	if not nombres:
		return {}
	filas = frappe.get_list(ACCION, limit=0, order_by="creation asc", or_filters={
		"hallazgo_auditoria": ["in", nombres], "no_conformidad": ["in", list(de_nc) or [""]]}, fields=[
		"name", "estado", "descripcion", "fecha_compromiso", "responsable", "observacion_revision", "fecha_presentacion",
		"hallazgo_auditoria", "no_conformidad"])
	personas = _nombres({a.responsable for a in filas if a.responsable})
	salida = {}
	for a in filas:
		dueno = a.hallazgo_auditoria if a.hallazgo_auditoria in nombres else de_nc.get(a.no_conformidad)
		salida.setdefault(dueno, []).append({
			"nombre": a.name, "estado": a.estado, "descripcion": strip_html(a.descripcion or "").strip(),
			"fecha": str(a.fecha_compromiso) if a.fecha_compromiso else None, "responsable": a.responsable,
			"responsable_nombre": personas.get(a.responsable) or a.responsable,
			"observacion": (a.observacion_revision or "").strip() or None,
			"fecha_presentacion": str(a.fecha_presentacion) if a.fecha_presentacion else None})
	return salida


def _cuenta_evidencias(acciones):
	cuenta = {}
	for e in frappe.get_all("Evidencia", limit=0, fields=["origen_id", "vigencia_hasta"], filters={
			"origen_doctype": ACCION, "origen_id": ["in", acciones or [""]]}):
		cuenta[e.origen_id] = cuenta.get(e.origen_id, 0) + (not e.vigencia_hasta)
	return cuenta


def _evidencias(accion):
	if not accion:
		return []
	filas = frappe.get_all("Evidencia", limit=0, order_by="creation asc", filters={"origen_doctype": ACCION, "origen_id": accion},
						   fields=["name", "titulo", "archivo", "enlace_url", "creation", "owner", "vigencia_hasta"])
	personas = _nombres({e.owner for e in filas})
	return [{"nombre": e.name, "titulo": e.titulo, "url": e.archivo or e.enlace_url, "fecha": str(getdate(e.creation)),
			 "por": personas.get(e.owner) or e.owner, "vigente": not e.vigencia_hasta} for e in filas]


def _historial(accion):
	if not accion:
		return []
	filas = frappe.get_all("Comment", limit=0, order_by="creation asc", fields=["content", "owner", "creation"], filters={
		"reference_doctype": ACCION, "reference_name": accion, "comment_type": "Comment"})
	personas = _nombres({c.owner for c in filas})
	return [{"texto": strip_html(c.content or "").strip(), "por": personas.get(c.owner) or c.owner,
			 "fecha": str(getdate(c.creation))} for c in filas]


def _personas():
	"""A quién se le puede encargar una acción: los usuarios activos del Desk."""
	return [{"usuario": u.name, "nombre": u.full_name or u.name} for u in frappe.get_all(
		"User", filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]},
		fields=["name", "full_name"], order_by="full_name asc", limit=0)]

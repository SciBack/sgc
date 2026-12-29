"""Verificación y cierre de las auditorías desde la capa de presentación (`/sgc/auditoria/verificacion`, 1.22.0).

Es la pantalla de la DPGC del sistema de auditoría de la DPGC, con el ciclo del SGC en tres pasos:

1. **Verificar** la auditoría finalizada (los cinco puntos de la verificación) o **devolverla** al auditor con el
   motivo y los puntos a corregir.
2. **Aprobar el informe** que envía el auditor (`sgc.api.v1.ejecucion.enviar_informe`), o devolverlo con
   observaciones.
3. **Cerrar** la auditoría (o reabrirla mientras su informe está emitido).

**Informe directo** (1.28.0, `auditoria_puntaje.informe_directo`): si la institución apagó la aprobación de otra
persona, los pasos 1 a 3 son uno. `cerrar_directo` verifica (si la auditó otra persona), genera el informe con
`informes.propuesta` y se lo pasa al auditor, que lo confirma (`confirmar_informe`) y con eso cierra la auditoría, o
lo observa (`observar_informe`). Si la auditó quien la cierra, queda oficial en el acto.

No reimplementa reglas: cada paso es una transición del flujo con `apply_workflow`, y lo que exige (verificador fuera
del equipo, motivo de la devolución, aprobador independiente del informe, informe aprobado para cerrar) lo deciden
`auditoria.py`, `informe_auditoria.py` y el flujo. Lo que la pantalla ofrece en cada fila sale de `get_transitions`:
quien llama solo ve los botones que el flujo le permite.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_transitions
from frappe.utils import cint, getdate

from sgc import auditoria_puntaje as ap
from sgc.api.v1.auditoria import _auditorias, _filas, _programas, perfiles
from sgc.sgc_auditoria.doctype.auditoria.auditoria import PUNTOS_VERIFICACION
from sgc.sgc_auditoria.doctype.informe_auditoria.informe_auditoria import (
	APROBADOS,
	POR_CONFIRMAR,
	auditores_de,
)
from sgc.sgc_auditoria.doctype.lista_verificacion.lista_verificacion import RESULTADO_A_TIPO

ESTADOS = ("Ejecutada", "Verificada", "Informe emitido", "Cerrada", "En ejecucion")
VERIFICAR = "Verificar"
DEVOLVER = "Devolver al auditor"
CERRAR = "Cerrar auditoria"
REABRIR = "Reabrir"
APROBAR_INFORME = "Aprobar"
DEVOLVER_INFORME = "Devolver a borrador"
EMITIR = "Emitir informe"
ENVIAR_AL_AUDITOR = "Enviar al auditor"
CONFIRMAR = "Confirmar"
OBSERVAR = "Observar"
HACER_OFICIAL = "Hacer oficial"
LISTA = "Lista Verificacion"


def grupo_de(estado, devoluciones):
	"""Las pestañas de la pantalla: pendientes, verificadas (con su informe), devueltas y cerradas."""
	if estado == "Ejecutada":
		return "pendientes"
	if estado in ("Verificada", "Informe emitido"):
		return "verificadas"
	if estado == "Cerrada":
		return "cerradas"
	if estado == "En ejecucion" and devoluciones:
		return "devueltas"
	return None


def paso_de(estado, informe):
	"""En qué está una auditoría verificada: lo que espera para avanzar."""
	if estado == "Verificada" or not informe:
		return "esperando_informe"
	if informe["estado"] == "Borrador":
		return "informe_devuelto"
	if informe["estado"] == "En revision":
		return "aprobar_informe"
	if informe["estado"] == POR_CONFIRMAR:
		return "por_confirmar"
	return "cerrar"


@frappe.whitelist(methods=["GET"])
def verificacion(periodo=None):
	"""Las auditorías finalizadas, verificadas, devueltas y cerradas que el usuario puede leer.

	Respuesta::

		{"dpgc": bool, "puntos": [{"campo", "etiqueta"}], "periodos": [..],
		 "auditorias": [fila del tablero + {"grupo", "paso", "verificado_por", "informe": {"nombre", "estado",
		                "conclusiones", "resumen", "observaciones"} | None, "acciones": [..]}]}

	`acciones` son las que el flujo permite a quien llama: verificar, devolver, aprobar_informe, devolver_informe,
	cerrar, reabrir.

	1.28.0: `directo` (la institución no pide la aprobación de otra persona) y, en cada fila, `propia` (si la auditó
	quien llama), `por_confirmar` (quién tiene que confirmar el informe) y `por_hallar` (puntos que aún no tienen su
	hallazgo y lo generarían); y las acciones cerrar_directo, confirmar,
	observar y hacer_oficial. Con `directo`, `cerrar_directo` ocupa el lugar de verificar.
	"""
	meta = frappe.get_meta("Auditoria")
	todas = [a for a in _auditorias({"estado": ["in", list(ESTADOS)]}) if grupo_de(a.estado, a.devoluciones)]
	periodos = sorted({a.periodo_academico for a in todas if a.periodo_academico}, reverse=True)
	if periodo:
		todas = [a for a in todas if a.periodo_academico == periodo]
	filas, puntos_de, _h = _filas(todas, _programas({a.programa_sede for a in todas if a.programa_sede}))
	informes = _informes([a.informe for a in todas if a.informe])
	verificadores = dict(frappe.get_all("Auditoria", filters={"name": ["in", [a.name for a in todas] or [""]]},
										fields=["name", "verificado_por"], as_list=True, limit=0))
	nombres = _nombres(set(verificadores.values()))
	por_nombre = {a.name: a for a in todas}
	levanta = frappe.has_permission("Hallazgo Auditoria", "create")
	salida = []
	for f in filas:
		a = por_nombre[f["auditoria"]]
		informe = informes.get(a.informe)
		f.pop("por_registro", None)
		salida.append({
			**f,
			"grupo": grupo_de(a.estado, a.devoluciones),
			"paso": paso_de(a.estado, informe) if a.estado in ("Verificada", "Informe emitido") else None,
			"verificado_por": nombres.get(verificadores.get(a.name)),
			"informe": informe,
			"acciones": _acciones(a.name, informe),
			"propia": frappe.session.user in auditores_de(a.name),
			"por_confirmar": (informe or {}).get("confirma"),
			"por_hallar": sum(1 for p in puntos_de.get(a.name, []) if p["resultado"] in RESULTADO_A_TIPO
							  and not p["hallazgo"]) if levanta else 0,
		})
	return {
		"directo": ap.informe_directo(),
		"dpgc": "dpgc" in perfiles(frappe.get_roles()),
		"puntos": [{"campo": c, "etiqueta": meta.get_label(c)} for c in PUNTOS_VERIFICACION],
		"periodos": periodos,
		"auditorias": salida,
	}


def _informes(nombres):
	if not nombres:
		return {}
	try:
		filas = frappe.get_list("Informe Auditoria", filters={"name": ["in", nombres]}, limit=0,
								fields=["name", "estado", "conclusiones", "resumen_ejecutivo", "observaciones_revision",
										"confirma"])
	except frappe.PermissionError:
		return {}
	personas = _nombres({i.confirma for i in filas})
	return {i.name: {"nombre": i.name, "estado": i.estado, "conclusiones": i.conclusiones,
					 "resumen": i.resumen_ejecutivo, "observaciones": i.observaciones_revision,
					 "confirma": personas.get(i.confirma) if i.estado == POR_CONFIRMAR else None} for i in filas}


def _nombres(usuarios):
	usuarios = [u for u in usuarios if u]
	if not usuarios:
		return {}
	return dict(frappe.get_all("User", filters={"name": ["in", usuarios]}, fields=["name", "full_name"],
							   as_list=True, limit=0))


def _acciones(auditoria, informe):
	doc = frappe.get_doc("Auditoria", auditoria)
	transiciones = {t.action for t in get_transitions(doc)}
	acciones = [clave for clave, accion in (("verificar", VERIFICAR), ("devolver", DEVOLVER), ("cerrar", CERRAR),
											("reabrir", REABRIR)) if accion in transiciones]
	# El flujo ofrece «Cerrar» con el informe emitido, pero cerrarlo exige el informe aprobado: no se ofrece antes.
	if "cerrar" in acciones and not (informe and informe["estado"] in APROBADOS):
		acciones.remove("cerrar")
	if informe and informe["estado"] == "En revision":
		inf = frappe.get_doc("Informe Auditoria", informe["nombre"])
		del_informe = {t.action for t in get_transitions(inf)}
		if APROBAR_INFORME in del_informe:
			acciones.append("aprobar_informe")
		if DEVOLVER_INFORME in del_informe:
			acciones.append("devolver_informe")
	if informe and informe["estado"] == POR_CONFIRMAR:
		inf = frappe.get_doc("Informe Auditoria", informe["nombre"])
		del_informe = {t.action for t in get_transitions(inf)}
		usuario = frappe.session.user
		if CONFIRMAR in del_informe and usuario != inf.emitido_por and usuario in auditores_de(auditoria):
			acciones += ["confirmar", "observar"]
		elif HACER_OFICIAL in del_informe:
			acciones.append("hacer_oficial")
	if _cierra_directo(doc, informe):
		acciones = ["cerrar_directo", *(a for a in acciones if a != "verificar")]
	return acciones


def _cierra_directo(doc, informe):
	"""Con el informe directo, la dirección de calidad cierra lo que aún no tiene un informe oficial ni enviado."""
	return bool(ap.informe_directo() and "dpgc" in perfiles(frappe.get_roles())
				and doc.estado in ("Ejecutada", "Verificada", "Informe emitido")
				and (doc.estado == "Ejecutada" or not informe or informe["estado"] in ("Borrador", "En revision")))


# --------------------------------------------------------------------------------------------- escrituras
@frappe.whitelist(methods=["POST"])
def verificar(auditoria, puntos=None, comentario=None):
	"""Marca los puntos revisados y da la auditoría por verificada (el flujo exige los cinco y un verificador
	fuera del equipo). El comentario queda en el historial de la auditoría."""
	puntos = frappe.parse_json(puntos) if isinstance(puntos, str) else (puntos or [])
	doc = frappe.get_doc("Auditoria", auditoria)
	doc.check_permission("write")
	for campo in PUNTOS_VERIFICACION:
		doc.set(campo, 1 if campo in puntos else 0)
	doc.save()
	if (comentario or "").strip():
		doc.add_comment("Comment", _("Verificación: {0}").format(comentario.strip()))
	apply_workflow(frappe.get_doc("Auditoria", auditoria), VERIFICAR)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def devolver(auditoria, motivo, puntos=None, plazo=None):
	"""Devuelve la auditoría al auditor: marca los puntos a corregir (solo esos se podrán cambiar) y aplica la
	transición, que exige el motivo y reabre las listas."""
	puntos = frappe.parse_json(puntos) if isinstance(puntos, str) else (puntos or [])
	doc = frappe.get_doc("Auditoria", auditoria)
	doc.check_permission("write")
	marcar = set(puntos)
	for nombre in frappe.get_all(LISTA, filters={"auditoria": auditoria}, pluck="name"):
		lista = frappe.get_doc(LISTA, nombre)
		cambia = False
		for item in lista.items:
			if item.name in marcar and not item.devuelto:
				item.devuelto = 1
				cambia = True
		if cambia:
			lista.save()
	doc.motivo_devolucion = motivo
	if plazo:
		doc.fecha_compromiso = getdate(plazo)
	doc.save()
	apply_workflow(frappe.get_doc("Auditoria", auditoria), DEVOLVER)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def aprobar_informe(informe):
	"""Aprueba el informe en revisión (el flujo exige un aprobador independiente del equipo y de quien lo emitió)."""
	apply_workflow(frappe.get_doc("Informe Auditoria", informe), APROBAR_INFORME)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def devolver_informe(informe, observaciones):
	"""Devuelve el informe al auditor con lo que hay que corregir (el flujo exige las observaciones)."""
	doc = frappe.get_doc("Informe Auditoria", informe)
	doc.check_permission("write")
	doc.observaciones_revision = observaciones
	doc.save()
	apply_workflow(frappe.get_doc("Informe Auditoria", informe), DEVOLVER_INFORME)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def cerrar_directo(auditoria, puntos=None, comentario=None, hallazgos=0):
	"""Cierra la auditoría y genera su informe en un paso (solo con el informe directo).

	Si la auditó otra persona, marca los `puntos` de la verificación, la verifica y le pasa el informe para que lo
	confirme; si la auditó quien llama, el informe queda oficial y la auditoría, cerrada. El texto sale de
	`informes.propuesta`; si alguien ya había redactado el informe, se respeta el suyo. Con `hallazgos`, antes genera
	los de las listas: cerrada la auditoría ya no se puede.

	Respuesta: {"informe", "estado": estado del informe, "confirma": quién tiene que confirmarlo | None}.
	"""
	from sgc.api.v1 import informes

	doc = frappe.get_doc("Auditoria", auditoria)
	doc.check_permission("write")
	if not _cierra_directo(doc, (_informes([doc.informe]) if doc.informe else {}).get(doc.informe)):
		frappe.throw(_("La auditoría {0} no se puede cerrar así.").format(doc.name), title=_("No se puede cerrar"))
	propia = frappe.session.user in auditores_de(doc.name)
	de_nuevo = doc.estado == "Ejecutada"  # recién terminada o reabierta: las cifras del informe son las de ahora
	if de_nuevo and not propia:
		verificar(auditoria, puntos, comentario)
	elif (comentario or "").strip():
		doc.add_comment("Comment", _("Verificación: {0}").format(comentario.strip()))
	if cint(hallazgos):
		for nombre in frappe.get_all(LISTA, filters={"auditoria": auditoria}, pluck="name"):
			frappe.get_doc(LISTA, nombre).generar_hallazgos()
	if doc.informe and frappe.db.get_value("Informe Auditoria", doc.informe, "estado") == "En revision":
		# Enviado cuando la institución aún pedía la aprobación: vuelve a borrador, con el mismo texto, y sigue.
		devolver_informe(doc.informe, _("La institución ya no pide la aprobación: pasa a confirmación."))
	informe = informes.preparar(auditoria, de_nuevo)
	informe = apply_workflow(informe, HACER_OFICIAL if propia else ENVIAR_AL_AUDITOR)
	aud = frappe.get_doc("Auditoria", auditoria)
	if aud.estado == "Verificada":
		apply_workflow(aud, EMITIR)
	return {"informe": informe.name, "estado": informe.estado,
			"confirma": _nombres([informe.confirma]).get(informe.confirma)}


@frappe.whitelist(methods=["POST"])
def confirmar_informe(informe):
	"""Quien auditó confirma el informe: queda oficial y la auditoría se cierra."""
	apply_workflow(frappe.get_doc("Informe Auditoria", informe), CONFIRMAR)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def observar_informe(informe, observaciones):
	"""Quien auditó no está de acuerdo: el informe vuelve a la dirección de calidad con lo que hay que corregir."""
	doc = frappe.get_doc("Informe Auditoria", informe)
	doc.check_permission("write")
	doc.observaciones_revision = observaciones
	doc.save()
	apply_workflow(frappe.get_doc("Informe Auditoria", informe), OBSERVAR)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def hacer_oficial(informe, motivo):
	"""La dirección de calidad deja oficial el informe sin la confirmación del auditor; el flujo exige el motivo."""
	doc = frappe.get_doc("Informe Auditoria", informe)
	doc.check_permission("write")
	doc.motivo_sin_confirmar = motivo
	doc.save()
	apply_workflow(frappe.get_doc("Informe Auditoria", informe), HACER_OFICIAL)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def cerrar(auditoria):
	"""Cierra la auditoría (el flujo exige el informe aprobado)."""
	apply_workflow(frappe.get_doc("Auditoria", auditoria), CERRAR)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def reabrir(auditoria, motivo):
	"""Reabre una auditoría con el informe emitido; el motivo queda en su historial."""
	if not (motivo or "").strip():
		frappe.throw(_("Escriba la justificación de la reapertura."), title=_("Falta el motivo"))
	doc = frappe.get_doc("Auditoria", auditoria)
	apply_workflow(doc, REABRIR)
	frappe.get_doc("Auditoria", auditoria).add_comment("Comment", _("Reabierta: {0}").format(motivo.strip()))
	return {"ok": True}

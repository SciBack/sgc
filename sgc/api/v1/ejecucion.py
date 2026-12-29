"""Ejecución de una auditoría desde la capa de presentación (`/sgc/auditoria/<AUD>/ejecutar`, 1.21.0).

Es la pantalla con la que el auditor recorre los registros e indicadores de la ficha, como en el sistema de
auditoría de la DPGC. **No reimplementa reglas:** cada escritura pasa por el núcleo de Frappe.

- Guardar un punto es `save()` de su `Lista Verificacion`: la lista congelada, los puntos devueltos, el cálculo
  de los indicadores (V1/V2 frente a la meta) y el puntaje los decide `lista_verificacion.py`.
- Iniciar y finalizar son transiciones del flujo «Auditoria SGC» (`apply_workflow`): quién puede y qué exige
  cada paso lo deciden el flujo y `auditoria.py`. Finalizar completa antes cada lista (nota mínima, evidencia
  obligatoria, puntos sin resultado: lo exige `_validar_cierre`).
- Los hallazgos salen de `Lista Verificacion.generar_hallazgos` o se crean como `Hallazgo Auditoria`.
- La evidencia es un `Evidencia` (archivo subido con el `upload_file` nativo, o enlace) que se enlaza al punto.

Las lecturas van con los permisos de quien llama; las escrituras, también (`check_permission`, `insert`, `save`).
`pendientes` solo informa qué falta para finalizar: la regla que bloquea sigue en el servidor.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_transitions
from frappe.utils import flt

from sgc import auditoria_puntaje as ap
from sgc.api.v1.auditoria import registro
from sgc.sgc_auditoria.doctype.informe_auditoria.informe_auditoria import POR_CONFIRMAR, auditores_de

LISTA = "Lista Verificacion"
INICIAR = "Iniciar auditoria"
FINALIZAR = "Marcar ejecutada"
EMITIR = "Emitir informe"
ENVIAR_INFORME = "Enviar a revision"
EN_EJECUCION = "En ejecucion"
COMPLETADA = "Completada"
TIPOS_HALLAZGO = ("No conformidad mayor", "No conformidad menor", "Observacion", "Oportunidad de mejora")
# Lo que el auditor anota en un punto: lo único que esta pantalla escribe (igual que `CAMPOS_TRABAJO` de la lista).
CAMPOS = ("resultado", "notas", "evidencia_vista", "valor_v1", "valor_v2", "valor_obtenido")
NUMERICOS = ("valor_v1", "valor_v2", "valor_obtenido")
RESULTADOS = ("", ap.CONFORME, ap.PARCIAL, ap.NO_CONFORME, ap.OBSERVACION, ap.NO_APLICA)


# --------------------------------------------------------------------------------------------- lectura
@frappe.whitelist(methods=["GET"])
def ejecucion(auditoria):
	"""Todo lo que pinta la pantalla de ejecución de una auditoría. Sin permiso de lectura, PermissionError.

	Respuesta::

		{"auditoria": {"nombre", "titulo", "programa", "sede", "modalidad", "periodo", "proceso", "procedimientos",
		               "estado", "fecha_limite", "dias", "devuelta", "motivo_devolucion", "equipo": [{"nombre", "rol"}]},
		 "puede": {"iniciar", "editar", "finalizar"}, "nota_minima", "umbrales",
		 "puntos": [punto], "hallazgos": [{"hallazgo", "tipo", "descripcion", "estado", "codigo"}],
		 "resumen": {"puntos", "posibles", "cumplimiento", "indicadores_con_dato", "indicadores_en_meta",
		             "evaluados", "total"},
		 "pendientes": [{"lista", "fila", "codigo", "motivo"}],
		 "informe": {"nombre", "estado", "conclusiones", "observaciones"} | None}

	1.28.0: `puede.confirmar_informe` (con el informe directo, quien auditó lo confirma).
	1.22.0: `puede.enviar_informe` y `informe` (el informe de la auditoría verificada que el auditor envía a la DPGC).

	Cada `punto`: {"lista", "fila", "procedimiento", "orden", "tipo", "codigo", "nombre", "pregunta", "resultado",
	"notas", "evidencia_vista", "evidencia": {"nombre", "titulo", "url"} | None, "evidencia_obligatoria",
	"sensible", "devuelto", "editable", "hallazgo", "calculo", "variable_1", "valor_v1", "variable_2", "valor_v2",
	"valor_obtenido", "meta", "sentido"}.
	"""
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("read")
	listas = frappe.get_list(LISTA, filters={"auditoria": aud.name}, limit=0, order_by="creation asc",
							 fields=["name", "procedimiento", "estado"])
	en_ejecucion = aud.estado == EN_EJECUCION
	puntos = []
	for lista in listas:
		doc = frappe.get_doc(LISTA, lista.name)
		escribe = en_ejecucion and doc.has_permission("write")
		con_devueltos = any(i.devuelto for i in doc.items)
		for i in doc.items:
			puntos.append(_punto(doc, i, escribe and (not con_devueltos or bool(i.devuelto))))
	_evidencias(puntos)
	acciones = {t.action for t in get_transitions(aud)}
	return {
		"auditoria": _cabecera(aud),
		"puede": {
			"iniciar": INICIAR in acciones,
			"editar": any(p["editable"] for p in puntos),
			"finalizar": FINALIZAR in acciones,
			"enviar_informe": _puede_enviar_informe(aud, acciones),
			"confirmar_informe": _puede_confirmar_informe(aud),
		},
		"informe": _informe(aud.informe),
		"nota_minima": ap.nota_minima(),
		"umbrales": ap.umbrales(),
		"puntos": puntos,
		"hallazgos": _hallazgos(aud.name, puntos),
		"resumen": _resumen(puntos),
		"pendientes": pendientes(puntos, ap.nota_minima()),
	}


def _cabecera(aud):
	from sgc.api.v1.auditoria import _filas, _programas

	programas = _programas({aud.programa_sede} if aud.programa_sede else set())
	filas, _p, _h = _filas(frappe.get_list("Auditoria", filters={"name": aud.name}, limit=1, fields=[
		"name", "titulo", "estado", "programa_auditoria", "proceso", "programa_sede", "fecha_plan", "fecha_fin",
		"informe", "periodo_academico", "modalidad", "fecha_compromiso", "estado_plazo", "devoluciones",
		"motivo_devolucion", "procedimiento"]), programas)
	f = filas[0]
	nombres = {u.name: u.full_name for u in frappe.get_all(
		"User", filters={"name": ["in", [m.usuario for m in aud.equipo if m.usuario] or [""]]},
		fields=["name", "full_name"], limit=0)}
	return {
		"nombre": aud.name, "titulo": f["titulo"], "programa": f["programa"], "sede": f["sede_nombre"],
		"modalidad": f["modalidad"], "periodo": f["periodo"], "proceso": f["proceso"],
		"procedimientos": f["procedimientos"], "estado": aud.estado, "fecha_limite": f["fecha_limite"],
		"dias": f["dias"], "devuelta": f["devuelta"], "motivo_devolucion": f["motivo_devolucion"],
		"equipo": [{"nombre": nombres.get(m.usuario) or m.usuario, "rol": m.rol} for m in aud.equipo if m.usuario],
	}


def _punto(lista, i, editable):
	reg = registro(i.pregunta, i.orden or i.idx, i.codigo, lista.procedimiento)
	indicador = i.tipo == ap.INDICADOR
	return {
		"lista": lista.name, "fila": i.name, "procedimiento": reg["procedimiento"], "orden": i.orden or i.idx,
		"tipo": i.tipo or ap.PREGUNTA, "codigo": reg["codigo"], "nombre": reg["nombre"], "pregunta": i.pregunta,
		"resultado": i.resultado or "", "notas": i.notas or "", "evidencia_vista": i.evidencia_vista or "",
		"evidencia": i.evidencia or None, "evidencia_obligatoria": bool(i.evidencia_obligatoria),
		"sensible": bool(i.sensible), "devuelto": bool(i.devuelto), "editable": editable,
		"hallazgo": i.hallazgo or None,
		"calculo": i.calculo if indicador else None, "variable_1": i.variable_1 if indicador else None,
		"valor_v1": i.valor_v1 if indicador else None, "variable_2": i.variable_2 if indicador else None,
		"valor_v2": i.valor_v2 if indicador else None, "valor_obtenido": i.valor_obtenido if indicador else None,
		"meta": i.valor_meta if indicador else None, "sentido": i.sentido if indicador else None,
	}


def _evidencias(puntos):
	"""Cambia el nombre de la evidencia de cada punto por {nombre, titulo, url} (la que el usuario puede leer)."""
	nombres = {p["evidencia"] for p in puntos if p["evidencia"]}
	datos = {}
	if nombres:
		try:
			datos = {e.name: e for e in frappe.get_list(
				"Evidencia", filters={"name": ["in", list(nombres)]}, limit=0,
				fields=["name", "titulo", "archivo", "enlace_url"])}
		except frappe.PermissionError:
			datos = {}
	for p in puntos:
		if p["evidencia"]:
			e = datos.get(p["evidencia"])
			p["evidencia"] = {"nombre": p["evidencia"], "titulo": e.titulo if e else p["evidencia"],
							  "url": (e.archivo or e.enlace_url) if e else None}


def _hallazgos(auditoria, puntos):
	codigo_de = {p["hallazgo"]: p["codigo"] for p in puntos if p["hallazgo"]}
	try:
		filas = frappe.get_list("Hallazgo Auditoria", filters={"auditoria": auditoria}, limit=0,
								order_by="creation asc", fields=["name", "tipo", "descripcion", "estado"])
	except frappe.PermissionError:
		return []
	return [{"hallazgo": h.name, "tipo": h.tipo, "descripcion": h.descripcion, "estado": h.estado,
			 "codigo": codigo_de.get(h.name)} for h in filas]


def _resumen(puntos):
	resultados = [p["resultado"] for p in puntos if p["tipo"] != ap.INDICADOR]
	pts, posibles = ap.puntaje(resultados)
	con_dato, en_meta = ap.indicadores((p["tipo"], p["resultado"]) for p in puntos)
	return {"puntos": pts, "posibles": posibles, "cumplimiento": ap.cumplimiento(pts, posibles),
			"indicadores_con_dato": con_dato, "indicadores_en_meta": en_meta,
			"evaluados": sum(1 for p in puntos if p["resultado"]), "total": len(puntos)}


def pendientes(puntos, minimo):
	"""Qué falta para finalizar, punto por punto: lo mismo que exigirá `_validar_cierre` al completar la lista."""
	salida = []
	for p in puntos:
		base = {"lista": p["lista"], "fila": p["fila"], "codigo": p["codigo"]}
		if not p["resultado"]:
			salida.append({**base, "motivo": "Sin evaluar"})
		elif p["resultado"] in ap.EXIGEN_NOTA and len(p["notas"].strip()) < max(minimo, 1):
			salida.append({**base, "motivo": f"Falta la observación (mínimo {max(minimo, 1)} caracteres)"})
		elif p["evidencia_obligatoria"] and p["resultado"] in ap.AFIRMAN and not p["evidencia"]:
			salida.append({**base, "motivo": "Falta la evidencia obligatoria"})
	return salida


# -------------------------------------------------------------------------------------------- escrituras
@frappe.whitelist(methods=["POST"])
def guardar_punto(lista, fila, **valores):
	"""Anota el trabajo del auditor en un punto y guarda la lista con sus reglas. Devuelve la ejecución nueva."""
	doc = _lista_en_ejecucion(lista)
	item = next((i for i in doc.items if i.name == fila), None)
	if not item:
		frappe.throw(_("El punto no pertenece a esta lista."))
	for campo in CAMPOS:
		if campo not in valores:
			continue
		valor = valores[campo]
		if campo in NUMERICOS:
			valor = flt(valor) if valor not in (None, "") else 0
		elif campo == "resultado" and (valor or "") not in RESULTADOS:
			frappe.throw(_("Resultado no válido: {0}.").format(valor))
		item.set(campo, valor or (0 if campo in NUMERICOS else None))
	if doc.estado == "Borrador":
		doc.estado = EN_EJECUCION
	doc.save()
	return ejecucion(doc.auditoria)


@frappe.whitelist(methods=["POST"])
def registrar_evidencia(lista, fila, titulo, archivo=None, enlace=None):
	"""Crea la evidencia del punto (archivo ya subido con `upload_file`, o enlace) y la enlaza a él."""
	doc = _lista_en_ejecucion(lista)
	item = next((i for i in doc.items if i.name == fila), None)
	if not item:
		frappe.throw(_("El punto no pertenece a esta lista."))
	if not (archivo or enlace):
		frappe.throw(_("Adjunte un archivo o escriba el enlace de la evidencia."))
	aud = frappe.db.get_value("Auditoria", doc.auditoria, ["programa_sede", "periodo_academico", "unidad_organica"],
							  as_dict=True)
	evidencia = frappe.get_doc({
		"doctype": "Evidencia",
		"titulo": (titulo or "").strip() or f"{doc.auditoria} · {item.codigo or item.idx}",
		"tipo": "Documento" if archivo else "Enlace",
		"archivo": archivo, "enlace_url": enlace,
		"programa_sede": aud.programa_sede, "periodo_academico": aud.periodo_academico,
		"unidad_organica": aud.unidad_organica,
		"descripcion": _("Evidencia de auditoría {0}, punto {1}.").format(doc.auditoria, item.codigo or item.idx),
		"origen_doctype": LISTA, "origen_id": doc.name,
	}).insert()
	item.evidencia = evidencia.name
	if doc.estado == "Borrador":
		doc.estado = EN_EJECUCION
	doc.save()
	return ejecucion(doc.auditoria)


@frappe.whitelist(methods=["POST"])
def iniciar(auditoria):
	"""Inicia la auditoría por su flujo: desde aquí la lista queda congelada."""
	aud = frappe.get_doc("Auditoria", auditoria)
	apply_workflow(aud, INICIAR)
	return ejecucion(auditoria)


@frappe.whitelist(methods=["POST"])
def finalizar(auditoria):
	"""Completa cada lista (con sus validaciones) y marca la auditoría como ejecutada: pasa a verificación."""
	aud = frappe.get_doc("Auditoria", auditoria)
	if aud.estado != EN_EJECUCION:
		frappe.throw(_("Solo se finaliza una auditoría en ejecución."))
	for nombre in frappe.get_all(LISTA, filters={"auditoria": aud.name, "estado": ["!=", COMPLETADA]}, pluck="name"):
		doc = frappe.get_doc(LISTA, nombre)
		doc.estado = COMPLETADA
		doc.save()
	apply_workflow(frappe.get_doc("Auditoria", auditoria), FINALIZAR)
	return ejecucion(auditoria)


@frappe.whitelist(methods=["POST"])
def generar_hallazgos(auditoria):
	"""Un hallazgo por cada punto no conforme o parcial que aún no lo tenga (No cumple → no conformidad,
	Parcial → observación), en cada lista de la auditoría."""
	frappe.get_doc("Auditoria", auditoria).check_permission("read")
	creados = 0
	for nombre in frappe.get_all(LISTA, filters={"auditoria": auditoria}, pluck="name"):
		creados += len(frappe.get_doc(LISTA, nombre).generar_hallazgos()["creados"])
	return {"creados": creados, "ejecucion": ejecucion(auditoria)}


@frappe.whitelist(methods=["POST"])
def crear_hallazgo(auditoria, tipo, descripcion):
	"""Un hallazgo adicional de la auditoría, escrito por el auditor."""
	if tipo not in TIPOS_HALLAZGO:
		frappe.throw(_("Tipo de hallazgo no válido: {0}.").format(tipo))
	if not (descripcion or "").strip():
		frappe.throw(_("Describa el hallazgo."))
	aud = frappe.db.get_value("Auditoria", auditoria, ["proceso", "unidad_organica"], as_dict=True)
	frappe.get_doc({"doctype": "Hallazgo Auditoria", "auditoria": auditoria, "tipo": tipo,
					"descripcion": descripcion.strip(), "proceso": aud.proceso,
					"unidad_organica": aud.unidad_organica}).insert()
	return ejecucion(auditoria)


# ------------------------------------------------------------------------------------ informe (1.22.0)
def _informe(nombre):
	if not nombre:
		return None
	try:
		i = frappe.get_doc("Informe Auditoria", nombre)
		i.check_permission("read")
	except (frappe.PermissionError, frappe.DoesNotExistError):
		return None
	return {"nombre": i.name, "estado": i.estado, "conclusiones": i.conclusiones or "",
			"observaciones": i.observaciones_revision or ""}


def _puede_enviar_informe(aud, acciones):
	"""Verificada (aún sin emitir) o con el informe devuelto a borrador, y con permiso de crear o editar el informe.
	Con el informe directo (1.28.0) no lo envía el auditor: lo genera la dirección de calidad al cerrar."""
	if ap.informe_directo():
		return False
	if aud.estado == "Verificada":
		return EMITIR in acciones and frappe.has_permission("Informe Auditoria", "create")
	if aud.estado == "Informe emitido" and aud.informe:
		return frappe.db.get_value("Informe Auditoria", aud.informe, "estado") == "Borrador" and frappe.has_permission(
			"Informe Auditoria", "write", aud.informe)
	return False


def _puede_confirmar_informe(aud):
	"""1.28.0: el informe directo espera a quien auditó, y quien llama auditó y no lo emitió."""
	informe = frappe.db.get_value("Informe Auditoria", aud.informe, ["estado", "emitido_por"], as_dict=True) if aud.informe else None
	return bool(informe and informe.estado == POR_CONFIRMAR and informe.emitido_por != frappe.session.user
				and frappe.session.user in auditores_de(aud.name))


@frappe.whitelist(methods=["POST"])
def enviar_informe(auditoria, conclusiones):
	"""El auditor envía a la DPGC el informe de su auditoría verificada: crea (o corrige, si se lo devolvieron) el
	`Informe Auditoria` con sus conclusiones, lo pasa a revisión y emite la auditoría. Las reglas (informe no vacío,
	quién puede) son las del flujo."""
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("read")
	if aud.estado not in ("Verificada", "Informe emitido"):
		frappe.throw(_("El informe se envía cuando la DPGC verificó la auditoría."), title=_("Auditoría sin verificar"))
	informe = frappe.get_doc("Informe Auditoria", aud.informe) if aud.informe else None
	if informe and informe.estado != "Borrador":
		frappe.throw(_("El informe {0} ya está {1}.").format(informe.name, informe.estado.lower()))
	if informe:
		informe.conclusiones = conclusiones
		informe.save()
	else:
		informe = frappe.get_doc({"doctype": "Informe Auditoria", "auditoria": auditoria,
								  "conclusiones": conclusiones}).insert()
	apply_workflow(frappe.get_doc("Informe Auditoria", informe.name), ENVIAR_INFORME)
	aud = frappe.get_doc("Auditoria", auditoria)
	if aud.estado == "Verificada":
		apply_workflow(aud, EMITIR)
	return ejecucion(auditoria)


def _lista_en_ejecucion(nombre):
	doc = frappe.get_doc(LISTA, nombre)
	doc.check_permission("write")
	if frappe.db.get_value("Auditoria", doc.auditoria, "estado") != EN_EJECUCION:
		frappe.throw(_("La auditoría no está en ejecución: inicie la auditoría para evaluar sus puntos."),
					 title=_("Auditoría sin iniciar"))
	return doc


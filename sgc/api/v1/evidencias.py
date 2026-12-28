"""Evidencias por estándar (`/sgc/acreditacion/evidencias`, 1.27.0): la matriz de autoevaluación, en una pantalla.

Es la hoja con la que las escuelas y la dirección de calidad llevan la acreditación: una fila por evidencia que pide el
modelo, bajo su estándar y su criterio, con su % de avance, sus archivos o enlaces, responsable, plazo, brecha y acción
de mejora. Sirve para cualquier marco con evidencias esperadas (`Elemento Marco.evidencias_esperadas`).

**No reimplementa reglas:** cada escritura es el `save()` de su `Valoracion Criterio`, que pone la valoración de la fila
y del criterio, recalcula el avance, vincula cada archivo al criterio (Trazabilidad) y bloquea lo cerrado. Los archivos
son `Evidencia`, subidos con el `upload_file` nativo. Todo va con los permisos de quien llama.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import os

import frappe
from frappe import _
from frappe.utils import cint, flt, validate_url

from sgc import scoring
from sgc.api.v1.acreditacion import JUICIO_DE, PLANIFICADA, SIN_VALORAR, _avance, _cortes, _titulos
from sgc.api.v1.auditoria import _nombres
from sgc.api.v1.seguimiento import _personas
from sgc.sgc_acreditacion.doctype.carga_evidencias.carga_evidencias import TIPO_POR_EXTENSION
from sgc.sgc_acreditacion.report.avance_por_estandar import avance_por_estandar

VALORACION = "Valoracion Criterio"
# Lo que se anota en una fila de la matriz. La valoración (logrado, en proceso…) la pone el sistema.
CAMPOS = ("avance", "no_aplica", "observacion", "accion_mejora", "responsable", "plazo")


# --------------------------------------------------------------------------------------------- lectura
@frappe.whitelist(methods=["GET"])
def autoevaluaciones():
	"""Las autoevaluaciones iniciadas que el usuario puede leer, para elegir programa y sede.

	Respuesta: ``[{"autoevaluacion", "titulo", "programa", "programa_nombre", "sede", "sede_nombre", "periodo", "marco",
	"marco_nombre", "estado", "avance"}]``, por programa y sede.
	"""
	filas = frappe.get_list(
		"Autoevaluacion", filters={"estado": ["!=", PLANIFICADA], "docstatus": ["<", 2]}, limit=0, order_by="creation desc",
		fields=["name", "titulo", "programa_sede", "periodo_academico", "marco_normativo", "estado", "avance_pct"])
	sedes = {p.name: p for p in frappe.get_all(
		"Programa Sede", filters={"name": ["in", [f.programa_sede for f in filas if f.programa_sede] or [""]]},
		fields=["name", "programa", "sede"], limit=0)}
	programas = _titulos("Programa", "nombre", {p.programa for p in sedes.values() if p.programa})
	unidades = _titulos("Unidad Organica", "nombre", {p.sede for p in sedes.values() if p.sede})
	marcos = _titulos("Marco Normativo", "nombre", {f.marco_normativo for f in filas if f.marco_normativo})
	salida = []
	for f in filas:
		ps = sedes.get(f.programa_sede) or frappe._dict()
		salida.append({
			"autoevaluacion": f.name, "titulo": f.titulo or f.name, "programa": ps.programa,
			"programa_nombre": programas.get(ps.programa) or ps.programa or f.titulo or f.name,
			"sede": ps.sede, "sede_nombre": unidades.get(ps.sede) or ps.sede, "periodo": f.periodo_academico,
			"marco": f.marco_normativo, "marco_nombre": marcos.get(f.marco_normativo) or f.marco_normativo,
			"estado": f.estado, "avance": _avance(f.avance_pct or 0),
		})
	return sorted(salida, key=lambda a: (a["programa_nombre"], a["sede_nombre"] or "", a["periodo"] or ""))


@frappe.whitelist(methods=["GET"])
def matriz(autoevaluacion):
	"""La matriz de una autoevaluación. Sin permiso de lectura, PermissionError.

	Respuesta::

		{"autoevaluacion", "titulo", "estado", "puede_editar": bool, "puede_aportar": bool, "umbrales", "personas": [{"usuario", "nombre"}],
		 "limite_mb": int, "resumen": resumen, "estandares": [estandar], "criterios": [criterio]}

	`resumen`: {"avance", "valoracion", "evidencias", "con_archivo", "pendientes"} (las que no aplican no cuentan).
	`estandar`: {"estandar", "codigo", "denominacion", "avance", "valoracion"}.
	`criterio`: {"valoracion" (su registro), "criterio", "codigo", "estandar", "denominacion", "juicio", "avance",
	"evidencias": [{"fila", "codigo", "descripcion", "avance" (None = sin valorar), "no_aplica", "valoracion",
	"responsable", "responsable_nombre", "plazo", "observacion", "accion_mejora",
	"archivos": [{"evidencia", "titulo", "url", "es_enlace", "estado", "fecha", "por"}]}]}.
	"""
	ae = frappe.get_doc("Autoevaluacion", autoevaluacion)
	ae.check_permission("read")
	puede = _puede_editar(ae)
	return {
		"autoevaluacion": ae.name, "titulo": ae.titulo or ae.name, "estado": ae.estado, "puede_editar": puede,
		"puede_aportar": puede and bool(frappe.has_permission("Evidencia", "create")),
		"umbrales": _cortes(), "personas": _personas() if puede else [],
		"limite_mb": cint(frappe.get_system_settings("max_file_size")) or 25,
		**_estado(ae), "criterios": _criterios(ae.name),
	}


def _puede_editar(ae):
	return bool(ae.docstatus == 0 and ae.estado != PLANIFICADA and frappe.has_permission(VALORACION, "write"))


def _estado(ae):
	"""El avance de la autoevaluación y de cada estándar, con los mismos cálculos que el tablero y los informes."""
	estandares, total = avance_por_estandar.estandares_de(ae)
	filas = frappe.db.sql(
		"""select ve.valoracion, ve.evidencia from `tabValoracion Evidencia` ve
		join `tabValoracion Criterio` vc on vc.name = ve.parent and ve.parenttype = 'Valoracion Criterio'
		where vc.autoevaluacion = %s and ve.no_aplica = 0""", ae.name, as_dict=True)
	salida = []
	for e in estandares:
		codigo, _sep, denominacion = e["denominacion"].partition(". ")
		salida.append({"estandar": e["estandar"], "codigo": codigo, "denominacion": denominacion or e["denominacion"],
					   "avance": _avance(e["avance"]), "valoracion": e["semaforo"]})
	return {
		"resumen": {
			"avance": _avance(total), "valoracion": scoring.valoracion_por_avance(total),
			"evidencias": len(filas), "con_archivo": sum(1 for f in filas if f.evidencia),
			"pendientes": sum(1 for f in filas if f.valoracion == "Pendiente"),
		},
		"estandares": salida,
	}


def _criterios(autoevaluacion, solo=None):
	filtros = {"autoevaluacion": autoevaluacion, **({"name": solo} if solo else {})}
	valoraciones = frappe.get_all(VALORACION, filters=filtros, limit=0,
								  fields=["name", "criterio", "cumple", "avance_criterio"])
	if not valoraciones:
		return []
	elementos = {e.name: e for e in frappe.get_all(
		"Elemento Marco", filters={"name": ["in", [v.criterio for v in valoraciones]]}, limit=0,
		fields=["name", "codigo", "denominacion", "parent_elemento_marco", "lft"])}
	de = {"parenttype": VALORACION, "parent": ["in", [v.name for v in valoraciones]]}
	filas = frappe.get_all("Valoracion Evidencia", filters=de, order_by="parent, idx asc", limit=0, fields=[
		"name", "parent", "codigo", "descripcion", "avance", "no_aplica", "valoracion", "responsable", "plazo",
		"observacion", "accion_mejora", "evidencia"])
	personas = _nombres({f.responsable for f in filas if f.responsable})
	archivos = _archivos(de, filas)
	por_valoracion = {}
	for f in filas:
		por_valoracion.setdefault(f.parent, []).append({
			"fila": f.name, "codigo": f.codigo, "descripcion": f.descripcion or "",
			"avance": None if f.valoracion in (None, "", "Pendiente", "No aplica") else flt(f.avance, 2),
			"no_aplica": bool(f.no_aplica), "valoracion": f.valoracion or "Pendiente",
			"responsable": f.responsable, "responsable_nombre": personas.get(f.responsable) or f.responsable,
			"plazo": str(f.plazo) if f.plazo else None, "observacion": f.observacion or "",
			"accion_mejora": f.accion_mejora or "", "archivos": archivos.get((f.parent, f.codigo), []),
		})
	valoraciones.sort(key=lambda v: elementos[v.criterio].lft or 0)
	return [{
		"valoracion": v.name, "criterio": v.criterio,
		"codigo": (elementos[v.criterio].codigo or v.criterio).rsplit("-", 1)[-1],
		"estandar": elementos[v.criterio].parent_elemento_marco, "denominacion": elementos[v.criterio].denominacion or "",
		"juicio": JUICIO_DE.get(v.cumple or "", SIN_VALORAR), "avance": _avance(v.avance_criterio or 0),
		"evidencias": por_valoracion.get(v.name, []),
	} for v in valoraciones]


def _archivos(de, filas):
	"""{(valoración, código de la evidencia esperada): [archivo]}. Incluye lo elegido en la fila antes de la 1.27.0."""
	pares = [(a.parent, a.codigo, a.evidencia) for a in frappe.get_all(
		"Evidencia Archivo", filters=de, fields=["parent", "codigo", "evidencia"], order_by="parent, idx asc", limit=0)]
	pares += [(f.parent, f.codigo, f.evidencia) for f in filas if f.evidencia]
	pares = list(dict.fromkeys(pares))
	if not pares:
		return {}
	datos = {e.name: e for e in frappe.get_all(
		"Evidencia", filters={"name": ["in", [p[2] for p in pares]]}, limit=0,
		fields=["name", "titulo", "archivo", "enlace_url", "estado", "fecha_carga", "cargado_por"])}
	personas = _nombres({e.cargado_por for e in datos.values() if e.cargado_por})
	salida = {}
	for valoracion, codigo, nombre in pares:
		e = datos.get(nombre)
		if e:
			salida.setdefault((valoracion, codigo), []).append({
				"evidencia": e.name, "titulo": e.titulo, "url": e.archivo or e.enlace_url, "es_enlace": not e.archivo,
				"estado": e.estado, "fecha": str(e.fecha_carga)[:10] if e.fecha_carga else None,
				"por": personas.get(e.cargado_por) or e.cargado_por})
	return salida


# --------------------------------------------------------------------------------------------- escritura
def _abrir(valoracion, fila):
	doc = frappe.get_doc(VALORACION, valoracion)
	doc.check_permission("write")
	item = next((f for f in doc.evidencias_valoradas if f.name == fila), None)
	if not item:
		frappe.throw(_("La evidencia no pertenece a este criterio. Actualice la página."))
	return doc, item


def _cambio(doc):
	"""Lo que cambia en la pantalla tras guardar: el criterio y los avances. {"criterio", "resumen", "estandares"}."""
	ae = frappe.get_doc("Autoevaluacion", doc.autoevaluacion)
	return {"criterio": _criterios(ae.name, solo=doc.name)[0], **_estado(ae)}


@frappe.whitelist(methods=["POST"])
def guardar(valoracion, fila, **valores):
	"""Anota avance, «no aplica», brecha, acción de mejora, responsable o plazo de una evidencia. Devuelve el cambio."""
	doc, item = _abrir(valoracion, fila)
	for campo in CAMPOS:
		if campo not in valores:
			continue
		valor = valores[campo]
		if campo == "avance":
			valor = flt(valor)
			if not 0 <= valor <= 100:
				frappe.throw(_("El avance va de 0 a 100 %."))
		elif campo == "no_aplica":
			valor = cint(valor)
		else:
			valor = (valor or "").strip() or None
		item.set(campo, valor)
	doc.save()
	return _cambio(doc)


@frappe.whitelist(methods=["POST"])
def aportar(valoracion, fila, titulo=None, archivo=None, enlace=None):
	"""Suma un archivo (ya subido con `upload_file` a esta valoración) o un enlace a una evidencia esperada."""
	doc, item = _abrir(valoracion, fila)
	enlace = (enlace or "").strip()
	if bool(archivo) == bool(enlace):
		frappe.throw(_("Elija un archivo o escriba un enlace."))
	extension = ""
	if archivo:
		subido = frappe.db.get_value("File", {
			"file_url": archivo, "attached_to_doctype": VALORACION, "attached_to_name": doc.name}, "file_name")
		if not subido:
			frappe.throw(_("El archivo no se subió a este criterio. Vuelva a elegirlo."))
		nombre, extension = os.path.splitext(subido)
		titulo = (titulo or "").strip() or nombre.replace("_", " ")
	else:
		validate_url(enlace, throw=True, valid_schemes=("http", "https"))
	ae = frappe.db.get_value("Autoevaluacion", doc.autoevaluacion, ["programa_sede", "periodo_academico"], as_dict=True)
	evidencia = frappe.get_doc({
		"doctype": "Evidencia", "titulo": ((titulo or "").strip() or item.descripcion or item.codigo)[:140],
		"tipo": TIPO_POR_EXTENSION.get(extension.lstrip(".").lower(), "Documento") if archivo else "Enlace",
		"archivo": archivo or None, "enlace_url": enlace or None,
		"programa_sede": ae.programa_sede, "periodo_academico": ae.periodo_academico,
		"origen_doctype": VALORACION, "origen_id": doc.name,
	}).insert()
	doc.append("archivos_evidencia", {"codigo": item.codigo, "evidencia": evidencia.name})
	doc.save()
	return _cambio(doc)


@frappe.whitelist(methods=["POST"])
def quitar(valoracion, fila, evidencia):
	"""Quita un archivo o enlace de su evidencia esperada. El registro sigue en el repositorio de evidencias."""
	doc, item = _abrir(valoracion, fila)
	doc.set("archivos_evidencia", [{"codigo": a.codigo, "evidencia": a.evidencia} for a in doc.archivos_evidencia
								   if (a.codigo, a.evidencia) != (item.codigo, evidencia)])
	if item.evidencia == evidencia:
		item.evidencia = None
	doc.save()
	return _cambio(doc)

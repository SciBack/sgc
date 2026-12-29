"""Programación de las auditorías desde la capa de presentación (`/sgc/auditoria/programacion`, 1.26.0).

Es la pantalla con la que la DPGC, en su sistema de auditoría, programa por periodo, asigna auditores y controla los
plazos: la lista de lo programado, el alta de una o de muchas auditorías con vista previa, y asignar o reasignar,
cambiar las fechas y anular, siempre con su motivo.

No reimplementa reglas: el alta es `Programa Auditoria.programar_auditorias`, la reasignación
`Auditoria.reasignar_auditor` y la anulación, la transición «Anular» del flujo. Lo que valida cada una (independencia,
auditor obligatorio en un programa aprobado, motivo) lo decide el documento. A diferencia de su sistema, aquí una
auditoría vencida no se bloquea: en vez de una «autorización extraordinaria» se amplía la fecha límite.

1.28.0: **qué se evalúa**. Al programar, o después mientras la auditoría no empiece, se eligen los registros e
indicadores que entran, en cuáles la evidencia es obligatoria y la meta de cada indicador. Es solo de esa auditoría:
la ficha y la plantilla quedan como están (`sgc.auditoria_alcance`).

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import frappe
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.model.workflow import apply_workflow, get_transitions
from frappe.utils import cint, formatdate, getdate, today

from sgc import auditoria_alcance
from sgc import auditoria_puntaje as ap
from sgc.api.v1.auditoria import (
	ABIERTAS,
	ESTADOS,
	ETIQUETA_ESTADO,
	ROL_AUDITOR,
	_arbol,
	_auditorias,
	_filas,
	_nombres,
	_programas,
	_titulos,
	dias_aviso,
	perfiles,
	registro,
)
from sgc.sgc_auditoria.doctype.auditoria.auditoria import acotar, anotar_alcance
from sgc.sgc_auditoria.doctype.lista_verificacion.lista_verificacion import plantilla_de
from sgc.sgc_auditoria.doctype.programa_auditoria.programa_auditoria import (
	carga_de,
	impedimento,
	puntos_por_evaluar,
)

ANULAR = "Anular"
PROGRAMA_CERRADO = "Cerrado"
MINIMO_MOTIVO = 10
SIN_EMPEZAR = "Planificada"
LISTA = "Lista Verificacion"


def acciones_de(estado, con_equipo, con_lista=False):
	"""Lo que se puede hacer con una auditoría programada, según su estado: `asignar` o `reasignar`, `alcance` (solo si
	tiene lista y aún no empieza), `fechas`, `anular`."""
	if estado not in ABIERTAS:
		return []
	alcance = ["alcance"] if con_lista and estado == SIN_EMPEZAR else []
	return ["reasignar" if con_equipo else "asignar", *alcance, "fechas", "anular"]


@frappe.whitelist(methods=["GET"])
def programacion(periodo=None):
	"""Las auditorías programadas que el usuario puede leer, con lo que se puede hacer con cada una.

	Respuesta::

		{"puede": bool, "hoy", "dias_aviso", "periodos": [str], "estados": [{"value", "label"}],
		 "programas": [{"value", "label", "periodo", "estado"}],
		 "auditorias": [fila del tablero + {"fecha_inicio", "programa_auditoria", "extraordinaria",
		                "motivo_extraordinaria", "equipo": [{"usuario", "nombre", "rol"}], "acciones": [str]}]}

	`puede`: si quien llama programa (dirección de calidad). `programas` son los que admiten auditorías (sin cerrar).
	Sin `puede`, `acciones` sale vacía en todas.
	"""
	puede = _coordina()
	todas = _auditorias({})
	periodos = sorted({a.periodo_academico for a in todas if a.periodo_academico}, reverse=True)
	elegidas = [a for a in todas if not periodo or a.periodo_academico == periodo]
	filas, _p, _h = _filas(elegidas, _programas({a.programa_sede for a in elegidas if a.programa_sede}))
	equipos = _equipos([a.name for a in elegidas])
	motivos = dict(frappe.get_all("Auditoria", as_list=True, limit=0, fields=["name", "motivo_extraordinaria"],
								  filters={"name": ["in", [a.name for a in elegidas if a.extraordinaria] or [""]]}))
	por_nombre = {a.name: a for a in elegidas}
	con_lista = set(frappe.get_all(LISTA, pluck="auditoria", limit=0, filters={
		"auditoria": ["in", [a.name for a in elegidas if a.estado == SIN_EMPEZAR] or [""]]})) if puede else set()
	salida = []
	for f in filas:
		a = por_nombre[f["auditoria"]]
		f.pop("por_registro", None)
		equipo = equipos.get(a.name, [])
		salida.append({
			**f,
			"fecha_inicio": f["fecha_plan"],
			"programa_auditoria": a.programa_auditoria,
			"extraordinaria": bool(a.extraordinaria),
			"motivo_extraordinaria": motivos.get(a.name),
			"equipo": equipo,
			"acciones": acciones_de(a.estado, bool(equipo), a.name in con_lista) if puede else [],
		})
	return {
		"puede": puede,
		"hoy": str(getdate(today())),
		"dias_aviso": dias_aviso(),
		"periodos": periodos,
		"estados": [{"value": e, "label": ETIQUETA_ESTADO.get(e, e)} for e in ESTADOS],
		"programas": _programas_abiertos() if puede else [],
		"auditorias": salida,
	}


@frappe.whitelist(methods=["GET"])
def opciones(programa_auditoria):
	"""De dónde se elige al programar en ese programa: procedimientos, programas-sede, sedes y auditores.

	Respuesta::

		{"programa": {"value", "label", "periodo", "estado", "auditor_obligatorio": bool},
		 "periodo": {"desde", "hasta"} | None,
		 "procedimientos": [{"value", "codigo", "titulo", "proceso", "proceso_nombre", "tipo", "macroproceso",
		                     "macroproceso_nombre", "lista": "plantilla" | "ficha" | None}],
		 "programas_sede": [{"value", "label", "sede_nombre", "facultad_nombre", "modalidad"}],
		 "sedes": [{"value", "label"}],
		 "auditores": [{"usuario", "nombre", "unidad", "total", "no_puede": [programa-sede o sede]}]}

	`lista`: de dónde saldrá su lista de verificación; None si nacerá sin ella. `total`: auditorías del auditor en el
	periodo del programa. `no_puede`: los ámbitos que no puede auditar porque pertenece a ellos.
	"""
	_exigir_coordinacion()
	prog = frappe.get_doc("Programa Auditoria", programa_auditoria)
	prog.check_permission("write")
	procs = frappe.get_list("Procedimiento", fields=["name", "codigo", "titulo", "proceso", "estado"], limit=0,
							filters={"estado": ["!=", "Obsoleto"]}, order_by="codigo asc")
	arbol = _arbol({p.proceso for p in procs})
	procedimientos = []
	for p in procs:
		lista = "plantilla" if plantilla_de(p.name) else ("ficha" if p.estado == "Publicado" else None)
		rama = arbol.get(p.proceso) or {}
		procedimientos.append({
			"value": p.name, "codigo": p.codigo, "titulo": p.titulo, "proceso": p.proceso,
			"proceso_nombre": rama.get("nombre"), "tipo": rama.get("tipo"), "macroproceso": rama.get("macroproceso"),
			"macroproceso_nombre": rama.get("macroproceso_nombre"), "lista": lista})
	ps = frappe.get_list("Programa Sede", filters={"estado": "activo"}, fields=["name", "modalidad", "sede"], limit=0)
	programas = _programas({x.name for x in ps})
	nombres = _titulos("Unidad Organica", "nombre", {p.get("sede") for p in programas.values()}
					   | {p.get("facultad") for p in programas.values()})
	programas_sede = sorted(({
		"value": x.name, "label": (programas.get(x.name) or {}).get("nombre") or x.name,
		"sede_nombre": nombres.get(x.sede) or x.sede, "modalidad": x.modalidad or None,
		"facultad_nombre": nombres.get((programas.get(x.name) or {}).get("facultad"))} for x in ps),
		key=lambda x: (x["label"], x["sede_nombre"] or ""))
	sedes = [{"value": u.name, "label": u.nombre or u.name} for u in frappe.get_list(
		"Unidad Organica", filters={"tipo": "Sede"}, fields=["name", "nombre"], order_by="nombre asc", limit=0)]
	fechas = frappe.db.get_value("Periodo Academico", prog.periodo_academico, ["fecha_inicio", "fecha_fin"],
								 as_dict=True) if prog.periodo_academico else None
	return {
		"programa": {"value": prog.name, "label": prog.titulo or prog.name, "periodo": prog.periodo_academico,
					 "estado": prog.estado, "auditor_obligatorio": prog.estado in ("Aprobado", "En ejecucion")},
		"periodo": {"desde": str(fechas.fecha_inicio), "hasta": str(fechas.fecha_fin)}
		if fechas and fechas.fecha_inicio and fechas.fecha_fin else None,
		"procedimientos": procedimientos,
		"programas_sede": programas_sede,
		"sedes": sedes,
		"auditores": _auditores_disponibles(prog.periodo_academico, [x["value"] for x in programas_sede],
											[s["value"] for s in sedes]),
	}


@frappe.whitelist(methods=["GET"])
def auditores(auditoria):
	"""Quién puede hacerse cargo de esta auditoría: [{"usuario", "nombre", "unidad", "total", "impedimento"}].

	Los auditores activos que no están ya en su equipo, con su carga en el periodo y, si no pueden auditarla, por qué.
	"""
	_exigir_coordinacion()
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("read")
	campo = "programa_sede" if aud.programa_sede else "unidad_organica"
	ya = {m.usuario for m in aud.equipo}
	return [{**{k: a[k] for k in ("usuario", "nombre", "unidad", "total")},
			 "impedimento": impedimento(a["usuario"], campo, aud.get(campo), aud.proceso)}
			for a in _auditores_disponibles(aud.periodo_academico, [], []) if a["usuario"] not in ya]


@frappe.whitelist(methods=["GET"])
def alcance(procedimientos, por="programa"):
	"""Qué se puede evaluar de cada procedimiento al programarlo por programa o por sede.

	Respuesta: [{"id": procedimiento, "titulo", "origen": "plantilla" | "ficha" | None, "puntos": [punto]}]; cada
	`punto`: {"clave", "tipo", "codigo", "nombre", "evalua": bool, "evidencia_obligatoria": bool, "valor_meta",
	"sentido", "origen": {"evidencia_obligatoria", "valor_meta", "sentido"}}. `origen` es lo que dice la ficha o la
	plantilla; los valores del punto, lo que rige en la auditoría.
	"""
	_exigir_coordinacion()
	procedimientos = frappe.parse_json(procedimientos) if isinstance(procedimientos, str) else procedimientos
	salida = []
	for codigo in procedimientos:
		proc = frappe.get_doc("Procedimiento", codigo)
		proc.check_permission("read")
		de = puntos_por_evaluar(codigo, "Sede" if por == "sede" else "Programa")
		salida.append({"id": codigo, "titulo": f"{proc.codigo} · {proc.titulo}", "origen": de["origen"],
					   "puntos": _puntos_de_alcance(de["puntos"], de["puntos"])})
	return salida


@frappe.whitelist(methods=["GET"])
def alcance_de(auditoria):
	"""Qué se evalúa en una auditoría que aún no empieza: como `alcance`, con un grupo por lista (`id` es la lista).

	Trae los puntos de la ficha o la plantilla de la que salió la lista, con `evalua` falso en los que quedaron fuera.
	"""
	_exigir_coordinacion()
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("read")
	salida = []
	for nombre in frappe.get_all(LISTA, filters={"auditoria": aud.name}, order_by="creation asc", pluck="name", limit=0):
		lista = frappe.get_doc(LISTA, nombre)
		origen, fuente = _fuente(aud, lista)
		salida.append({"id": lista.name, "titulo": lista.titulo, "origen": origen,
					   "puntos": _puntos_de_alcance(fuente, lista.estructura())})
	return salida


# --------------------------------------------------------------------------------------------- escrituras
@frappe.whitelist(methods=["POST"])
def programar(programa_auditoria, procedimientos, programas_sede=None, sedes=None, auditores=None, fecha_inicio=None,
			  fecha_limite=None, extraordinaria=0, motivo_extraordinaria=None, simular=1, alcance=None):
	"""Programa una auditoría por procedimiento y ámbito. Con `simular`, solo dice qué se crearía.

	`alcance` (1.28.0): `{procedimiento: [{"clave", "evalua", "evidencia_obligatoria", "valor_meta", "sentido"}]}`, qué
	se evalúa en las auditorías que se crean; lo que no se menciona queda como en la ficha o la plantilla.

	Con varios `auditores` las reparte entre ellos. Respuesta: la de `Programa Auditoria.programar_auditorias` y,
	en cada fila, el nombre de su auditor; al simular, además, "avisos" (fechas fuera del periodo).
	"""
	_exigir_coordinacion()
	prog = frappe.get_doc("Programa Auditoria", programa_auditoria)
	r = prog.programar_auditorias(
		procedimientos, programas_sede=programas_sede, sedes=sedes, auditores=auditores, fecha_inicio=fecha_inicio,
		fecha_limite=fecha_limite, extraordinaria=extraordinaria, motivo_extraordinaria=motivo_extraordinaria,
		simular=simular, alcance=alcance)
	filas = r.get("filas") or (r["creadas"] + r["omitidas"])
	nombres = _nombres({f["auditor"] for f in filas if f["auditor"]})
	for f in filas:
		f["auditor_nombre"] = nombres.get(f["auditor"])
	if cint(simular):
		r["avisos"] = _avisos_de_fechas(prog.periodo_academico, fecha_inicio, fecha_limite)
	else:
		for usuario in {f["auditor"] for f in r["creadas"] if f["auditor"]}:
			suyas = [f["auditoria"] for f in r["creadas"] if f["auditor"] == usuario]
			_avisar([usuario], suyas[0], _("Se le asignó la auditoría {0}").format(suyas[0]) if len(suyas) == 1 else _(
				"Se le asignaron {0} auditorías: {1}").format(len(suyas), ", ".join(suyas[:5]) + (" …" if len(suyas) > 5 else "")))
	return r


@frappe.whitelist(methods=["POST"])
def asignar(auditoria, auditor, motivo=None):
	"""Asigna el auditor líder o, si ya hay uno, lo reasigna (que exige el motivo). Avisa a quien entra y a quien sale."""
	_exigir_coordinacion()
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("write")
	actual = next((m.usuario for m in aud.equipo if m.rol == "Auditor lider"), None) or (
		aud.equipo[0].usuario if aud.equipo else None)
	if actual:
		aud.reasignar_auditor(actual, auditor, motivo)
		_avisar([actual], aud.name, _("La auditoría {0} pasó a otro auditor: {1}").format(aud.name, motivo))
	else:
		if aud.estado not in ABIERTAS:
			frappe.throw(_("Solo se asigna una auditoría planificada o en ejecución."))
		aud.append("equipo", {"usuario": auditor, "rol": "Auditor lider", "independiente_del_area": 1})
		aud.save()
		for lista in frappe.get_all("Lista Verificacion", pluck="name",
									filters={"auditoria": aud.name, "auditor": ["is", "not set"]}):
			frappe.db.set_value("Lista Verificacion", lista, "auditor", auditor)
		if (motivo or "").strip():
			aud.add_comment("Comment", _("Auditor asignado: {0}. {1}").format(auditor, motivo.strip()))
	_avisar([auditor], aud.name, _("Se le asignó la auditoría {0}").format(aud.name))
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def cambiar_alcance(auditoria, alcance):
	"""Cambia qué se evalúa en una auditoría que aún no empieza: `{lista: [punto]}`, como en `programar`.

	Reescribe los puntos de sus listas desde la ficha o la plantilla de la que salieron, conservando los que alguien
	añadió a mano. El cambio queda en el historial; la ficha no se toca.
	"""
	_exigir_coordinacion()
	alcance = frappe.parse_json(alcance) if isinstance(alcance, str) else alcance
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("write")
	if aud.estado != SIN_EMPEZAR:
		frappe.throw(_("La auditoría {0} ya empezó: lo que se evalúa quedó fijado.").format(aud.name),
					 title=_("Lista congelada"))
	for nombre, pedido in alcance.items():
		lista = frappe.get_doc(LISTA, nombre)
		if lista.auditoria != aud.name:
			frappe.throw(_("La lista {0} no es de esta auditoría.").format(nombre))
		_origen, fuente = _fuente(aud, lista)
		puntos, fuera, metas = acotar(fuente, pedido)
		lista.set("items", [])
		for n, p in enumerate(puntos, 1):
			lista.append("items", {**p, "orden": p.get("orden") or n})
		lista.save()
		anotar_alcance(aud.name, len(fuente), fuera, metas)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def cambiar_fechas(auditoria, motivo, fecha_inicio=None, fecha_limite=None):
	"""Cambia las fechas de una auditoría abierta; el motivo y los valores anteriores quedan en su historial.

	Con la auditoría ya en ejecución solo cambia la fecha límite: la de inicio prevista ya pasó.
	"""
	_exigir_coordinacion()
	_exigir_motivo(motivo)
	aud = frappe.get_doc("Auditoria", auditoria)
	aud.check_permission("write")
	if aud.estado not in ABIERTAS:
		frappe.throw(_("Solo se cambian las fechas de una auditoría planificada o en ejecución."))
	antes = (aud.fecha_plan, aud.fecha_compromiso)
	if aud.estado == "Planificada" and fecha_inicio:
		aud.fecha_plan = getdate(fecha_inicio)
	if fecha_limite:
		aud.fecha_compromiso = getdate(fecha_limite)
	if aud.fecha_plan and aud.fecha_compromiso and getdate(aud.fecha_compromiso) < getdate(aud.fecha_plan):
		frappe.throw(_("La fecha límite no puede ser anterior a la fecha de inicio."))
	aud.save()

	def rango(par):
		return " → ".join(formatdate(d) if d else _("sin fecha") for d in par)

	texto = _("Fechas cambiadas: {0} (antes {1}). Motivo: {2}").format(
		rango((aud.fecha_plan, aud.fecha_compromiso)), rango(antes), motivo.strip())
	aud.add_comment("Comment", texto)
	_avisar([m.usuario for m in aud.equipo], aud.name, _("Cambió el plazo de la auditoría {0}: hasta el {1}").format(
		aud.name, formatdate(aud.fecha_compromiso) if aud.fecha_compromiso else "—"))
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def anular(auditoria, motivo):
	"""Anula una auditoría abierta por su flujo, que exige el motivo y sella quién y cuándo."""
	_exigir_coordinacion()
	_exigir_motivo(motivo)
	doc = frappe.get_doc("Auditoria", auditoria)
	if ANULAR not in {t.action for t in get_transitions(doc)}:
		frappe.throw(_("La auditoría {0} ya no se puede anular.").format(doc.name))
	doc.motivo_anulacion = motivo.strip()
	doc.save()
	apply_workflow(frappe.get_doc("Auditoria", auditoria), ANULAR)
	_avisar([m.usuario for m in doc.equipo], doc.name, _("Se anuló la auditoría {0}: {1}").format(doc.name, motivo.strip()))
	return {"ok": True}


# ------------------------------------------------------------------------------------------------- lecturas
def _coordina():
	return "dpgc" in perfiles(frappe.get_roles())


def _exigir_coordinacion():
	if not _coordina():
		frappe.throw(_("Programar las auditorías es de la dirección de calidad."), frappe.PermissionError)


def _fuente(aud, lista):
	"""(origen, puntos) entre los que se elige en una lista ya creada: los de su plantilla o ficha y, al final, los que
	alguien añadió a mano en ella."""
	actuales = lista.estructura()
	origen, puntos = None, []
	if lista.plantilla_origen and frappe.db.exists(LISTA, lista.plantilla_origen):
		origen, puntos = "plantilla", frappe.get_doc(LISTA, lista.plantilla_origen).estructura()
	elif lista.procedimiento:
		de = puntos_por_evaluar(lista.procedimiento, aud._ambito())
		if de["origen"] == "ficha":
			origen, puntos = "ficha", de["puntos"]
	conocidas = set(auditoria_alcance.claves(puntos))
	return origen, puntos + [p for c, p in zip(auditoria_alcance.claves(actuales), actuales, strict=True)
							 if c not in conocidas]


def _puntos_de_alcance(fuente, actuales):
	vigentes = dict(zip(auditoria_alcance.claves(actuales), actuales, strict=True))
	salida = []
	for clave, p in zip(auditoria_alcance.claves(fuente), fuente, strict=True):
		rige = vigentes.get(clave)
		es_indicador = p.get("tipo") == ap.INDICADOR

		def valores(x, es_indicador=es_indicador):
			return {"evidencia_obligatoria": bool(cint(x.get("evidencia_obligatoria"))),
					"valor_meta": x.get("valor_meta") if es_indicador else None,
					"sentido": x.get("sentido") if es_indicador else None}

		datos = registro(p.get("pregunta"), p.get("orden"), p.get("codigo"))
		salida.append({
			"clave": clave, "tipo": p.get("tipo") or ap.PREGUNTA, "codigo": datos["codigo"],
			"nombre": datos["nombre"].split(": ¿alcanza la meta", 1)[0], "evalua": bool(rige),
			**valores(rige or p), "origen": valores(p)})
	return salida


def _exigir_motivo(motivo):
	if len((motivo or "").strip()) < MINIMO_MOTIVO:
		frappe.throw(_("Escriba el motivo (mínimo {0} caracteres).").format(MINIMO_MOTIVO), title=_("Falta el motivo"))


def _programas_abiertos():
	return [{"value": p.name, "label": p.titulo or p.name, "periodo": p.periodo_academico, "estado": p.estado}
			for p in frappe.get_list("Programa Auditoria", filters={"estado": ["!=", PROGRAMA_CERRADO]}, limit=0,
									 fields=["name", "titulo", "periodo_academico", "estado"], order_by="creation desc")]


def _equipos(auditorias):
	filas = frappe.get_all("Equipo Auditoria", limit=0, order_by="parent asc, idx asc", fields=["parent", "usuario", "rol"],
						   filters={"parenttype": "Auditoria", "parent": ["in", auditorias or [""]], "usuario": ["is", "set"]})
	nombres = _nombres({m.usuario for m in filas})
	salida = {}
	for m in filas:
		salida.setdefault(m.parent, []).append(
			{"usuario": m.usuario, "nombre": nombres.get(m.usuario) or m.usuario, "rol": m.rol})
	return salida


def _auditores_disponibles(periodo, programas_sede, sedes):
	"""Los usuarios activos con el rol de auditor, con su carga en el periodo y los ámbitos que no pueden auditar."""
	con_rol = frappe.get_all("Has Role", pluck="parent", limit=0, filters={"parenttype": "User", "role": ROL_AUDITOR})
	usuarios = frappe.get_all("User", filters={"name": ["in", con_rol or [""]], "enabled": 1}, limit=0,
							  fields=["name", "full_name", "sgc_unidad_organica"], order_by="full_name asc")
	carga = carga_de([u.name for u in usuarios], periodo)
	unidades = _titulos("Unidad Organica", "nombre", {u.sgc_unidad_organica for u in usuarios})
	salida = []
	for u in usuarios:
		no_puede = []
		if u.sgc_unidad_organica:  # sin unidad declarada no hay nada que comprobar
			no_puede = [p for p in programas_sede if impedimento(u.name, "programa_sede", p, None)] + [
				s for s in sedes if impedimento(u.name, "unidad_organica", s, None)]
		salida.append({"usuario": u.name, "nombre": u.full_name or u.name, "total": carga.get(u.name, 0),
					   "unidad": unidades.get(u.sgc_unidad_organica) or u.sgc_unidad_organica, "no_puede": no_puede})
	return salida


def _avisos_de_fechas(periodo, inicio, limite):
	fechas = frappe.db.get_value("Periodo Academico", periodo, ["fecha_inicio", "fecha_fin"], as_dict=True) if periodo else None
	if not fechas or not fechas.fecha_inicio or not fechas.fecha_fin:
		return []
	fuera = [d for d in (inicio, limite) if d and not fechas.fecha_inicio <= getdate(d) <= fechas.fecha_fin]
	if not fuera:
		return []
	return [_("Hay fechas fuera del periodo {0} ({1} al {2}). Se puede programar igual.").format(
		periodo, formatdate(fechas.fecha_inicio), formatdate(fechas.fecha_fin))]


def _avisar(usuarios, auditoria, asunto):
	"""La campana del Desk de los auditores afectados (sin correo: esos los mandan las reglas de aviso)."""
	usuarios = sorted({u for u in usuarios if u and u != frappe.session.user})
	if usuarios:
		enqueue_create_notification(usuarios, {
			"type": "Alert", "document_type": "Auditoria", "document_name": auditoria, "subject": asunto,
			"from_user": frappe.session.user})

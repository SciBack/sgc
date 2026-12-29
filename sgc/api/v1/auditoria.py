"""Tablero de auditoría interna para la capa de presentación (`/sgc/auditoria`). Solo lectura.

Todo sale de las listas de verificación (`Lista Verificacion` y sus puntos), los hallazgos y su camino hasta la
mejora. El puntaje y los cortes los decide el servidor (`sgc.auditoria_puntaje`): la capa solo los pinta. Cada
lectura va con los permisos del usuario (`frappe.get_list`): quien no puede leer una auditoría no la ve.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import re

import frappe
from frappe.utils import cint, getdate, today

from sgc import auditoria_puntaje as ap
from sgc.sgc_acreditacion.report.avance_de_autoevaluaciones.avance_de_autoevaluaciones import _programas

ESTADOS = ["Planificada", "En ejecucion", "Ejecutada", "Verificada", "Informe emitido", "Cerrada", "Anulada"]
POR_EMPEZAR = ("Planificada", "En ejecucion")
TERMINADAS = ("Ejecutada", "Verificada", "Informe emitido", "Cerrada")
ANULADA = "Anulada"
VENCIDO = "Vencido"
INFORME_OFICIAL = ("Aprobado", "Distribuido")
NC_EFICAZ = "Cerrada eficaz"
ETIQUETA_ESTADO = {"En ejecucion": "En ejecución", "Ejecutada": "Ejecutada (por verificar)"}
PENDIENTE = "Pendiente"

# «PM07-02-01-01-PR-R01 · Nombre del registro (responsable: …). ¿Pregunta?» → código, nombre y procedimiento.
_CODIGO = re.compile(r"^\s*(?P<codigo>[^\s·]+)\s*·\s*(?P<resto>.+)$", re.S)
_REGISTRO = re.compile(r"^(?P<proc>.+)-R\d+$")


def registro(pregunta, orden, codigo=None, procedimiento=None):
	"""{codigo, nombre, procedimiento} de un punto. Sin código delante, «P<orden>» y la pregunta entera.

	Desde la 1.18.0 los puntos generados desde la ficha traen `codigo` y la lista su `procedimiento`: mandan
	sobre lo que se lea del texto de la pregunta.
	"""
	pregunta = (pregunta or "").strip()
	m = _CODIGO.match(pregunta)
	if not m:
		return {"codigo": codigo or f"P{orden or 0:02d}", "nombre": pregunta, "procedimiento": procedimiento or ""}
	nombre = re.split(r"\s+\(responsable:|\.\s+¿", m["resto"], maxsplit=1)[0].strip().rstrip(".")
	proc = _REGISTRO.match(m["codigo"])
	return {"codigo": codigo or m["codigo"], "nombre": nombre,
			"procedimiento": procedimiento or (proc["proc"] if proc else "")}


@frappe.whitelist(methods=["GET"])
def tablero(programa_auditoria=None, proceso=None, sede=None, facultad=None, estado=None, modalidad=None):
	"""Las auditorías que el usuario puede leer, con su puntaje, y lo que se deriva de ellas.

	Respuesta::

		{"umbrales": {"alto", "medio"},
		 "programa_auditoria": {"codigo", "titulo", "periodo", "estado"} | None,
		 "resumen": {"auditorias", <cada estado>, "vencidas", "evaluadas", "puntos", "posibles", "cumplimiento",
		             "hallazgos", "hallazgos_abiertos", "nc_sin_escalar", "sin_hallazgo", "sin_evidencia",
		             "conformes", "parciales", "no_conformes", "no_aplica", "pendientes"},
		 "auditorias": [fila],
		 "registros": [{"codigo", "procedimiento", "nombre", "tipo", "conformes", "observaciones", "parciales",
		                "no_conformes", "no_aplica", "pendientes"}],
		 "hallazgos": {"por_tipo", "total", "no_conformidades", "escalados", "acciones", "eficaces", "cerrados"},
		 "auditores": [{"usuario", "nombre", "asignadas", "planificadas", "en_ejecucion", "terminadas", "vencidas"}],
		 "por_dependencia": [{"dependencia", "nombre", "auditorias", "evaluadas", "oficiales", "puntos", "posibles",
		                      "cumplimiento", "indicadores_con_dato", "indicadores_en_meta"}],
		 "filtros": {"programas_auditoria", "procesos", "sedes", "facultades", "modalidades",
		             "estados": [{"value", "label"}]}}

	1.18.0: `vencida` es el estado del plazo de la auditoría («Vencido» con su fecha límite; sin fecha límite,
	la regla anterior). Las anuladas no suman al cumplimiento. Los puntos de tipo indicador no suman puntos:
	cuentan en `indicadores_con_dato` / `indicadores_en_meta`. `por_dependencia` agrupa por la unidad dueña del
	proceso auditado. Cada fila añade "modalidad", "dependencia", "dependencia_nombre", "fecha_limite",
	"estado_plazo", "indicadores_con_dato" e "indicadores_en_meta".

	1.24.0: cada registro trae su "tipo" y sus "observaciones" (incluidas en "conformes"), y una auditoría sin
	programa toma la sede de su unidad orgánica cuando esta es una sede (las que se auditan por campus).

	Cada `fila`: {"auditoria", "titulo", "programa", "programa_sede", "sede", "sede_nombre", "facultad",
	"facultad_nombre", "proceso", "estado", "fecha_plan", "vencida", "lider", "lider_usuario", "puntos", "posibles",
	"cumplimiento", "conformes", "parciales", "no_conformes", "no_aplica", "pendientes", "hallazgos", "sin_hallazgo",
	"sin_evidencia", "oficial", "por_registro": {codigo: resultado}}. `cumplimiento` es None sin puntos evaluados;
	`oficial`, si la auditoría está cerrada o su informe aprobado. `vencida`: planificada o en ejecución con la fecha
	(fin o, si no, plan) ya pasada. `resumen.cumplimiento` suma los puntos de todas: no promedia porcentajes.
	Los filtros `sede` y `facultad` miran el programa y sede de la auditoría.
	"""
	filtros = {}
	if programa_auditoria:
		filtros["programa_auditoria"] = programa_auditoria
	if proceso:
		filtros["proceso"] = proceso
	todas = _auditorias({})
	programas = _programas({a.programa_sede for a in todas if a.programa_sede})
	campus = _campus(todas)
	elegidas = [
		a for a in todas
		if all(a.get(k) == v for k, v in filtros.items())
		and (not estado or a.estado == estado)
		and (not sede or ((programas.get(a.programa_sede) or {}).get("sede") or campus.get(a.name)) == sede)
		and (not facultad or (programas.get(a.programa_sede) or {}).get("facultad") == facultad)
		and (not modalidad or a.modalidad == modalidad)
	]
	filas, puntos_de, hallazgos = _filas(elegidas, programas)
	registros = _registros(puntos_de)

	todos_h = [h for hs in hallazgos.values() for h in hs]
	resumen = {"auditorias": len(filas), **{e: sum(f["estado"] == e for f in filas) for e in ESTADOS}}
	vigentes = [f for f in filas if f["estado"] != ANULADA]
	puntos = sum(f["puntos"] for f in vigentes)
	posibles = sum(f["posibles"] for f in vigentes)
	resumen.update({
		"vencidas": sum(f["vencida"] for f in filas),
		"evaluadas": sum(1 for f in vigentes if f["posibles"]),
		"indicadores_con_dato": sum(f["indicadores_con_dato"] for f in vigentes),
		"indicadores_en_meta": sum(f["indicadores_en_meta"] for f in vigentes),
		"puntos": puntos,
		"posibles": posibles,
		"cumplimiento": ap.cumplimiento(puntos, posibles),
		"hallazgos": len(todos_h),
		"hallazgos_abiertos": sum(1 for h in todos_h if h.estado == "Abierto"),
		"nc_sin_escalar": sum(1 for h in todos_h if _es_nc(h) and not h.no_conformidad and h.estado != "Cerrado"),
		**{k: sum(f[k] for f in filas) for k in (
			"sin_hallazgo", "sin_evidencia", "conformes", "parciales", "no_conformes", "no_aplica", "pendientes")},
	})
	return {
		"umbrales": ap.umbrales(),
		"programa_auditoria": _programa_auditoria(programa_auditoria, elegidas),
		"resumen": resumen,
		"auditorias": filas,
		"registros": registros,
		"hallazgos": _embudo(todos_h),
		"auditores": _auditores(filas),
		"por_dependencia": _por_dependencia(vigentes),
		"filtros": _filtros(todas, programas, campus),
	}


@frappe.whitelist(methods=["GET"])
def detalle(auditoria):
	"""Una auditoría con cada punto de su lista. Sin permiso de lectura, PermissionError.

	Respuesta: la `fila` del tablero (sin `por_registro`) más {"nivel", "umbrales", "periodo", "programa_auditoria",
	"equipo": [{"nombre", "rol"}], "registros": [{"orden", "codigo", "procedimiento", "nombre", "pregunta",
	"resultado", "observacion", "evidencia", "hallazgo", "lista"}], "hallazgos_lista": [{"hallazgo", "tipo",
	"registro", "estado", "no_conformidad"}]}. `nivel` es «Alto», «Medio», «Bajo» o None.
	"""
	doc = frappe.get_doc("Auditoria", auditoria)
	doc.check_permission("read")
	fila_a = _auditorias({"name": doc.name})
	programas = _programas({doc.programa_sede} if doc.programa_sede else set())
	filas, puntos_de, hallazgos = _filas(fila_a, programas)
	fila = filas[0]
	fila.pop("por_registro")
	puntos = puntos_de.get(doc.name, [])
	registro_de_hallazgo = {p["hallazgo"]: p["codigo"] for p in puntos if p["hallazgo"]}
	nombres = _nombres({m.usuario for m in doc.equipo if m.usuario})
	cortes = ap.umbrales()
	return {
		**fila,
		"nivel": ap.nivel(fila["cumplimiento"], cortes),
		"umbrales": cortes,
		"periodo": doc.periodo_academico,
		"programa_auditoria": (frappe.db.get_value("Programa Auditoria", doc.programa_auditoria, "titulo")
							   if doc.programa_auditoria else None),
		"equipo": [{"nombre": nombres.get(m.usuario) or m.usuario, "rol": m.rol} for m in doc.equipo if m.usuario],
		"registros": puntos,
		"hallazgos_lista": [
			{"hallazgo": h.name, "tipo": h.tipo, "registro": registro_de_hallazgo.get(h.name), "estado": h.estado,
			 "no_conformidad": h.no_conformidad}
			for h in hallazgos.get(doc.name, [])
		],
	}


# ------------------------------------------------------------------- inicio por perfil y bandeja (1.20.0)
# El inicio de la auditoría como lo usa la DPGC: un panel por perfil (DPGC, auditor, responsable de calidad),
# alertas de plazo y una bandeja con grupos. Todo con los permisos del usuario: la API no amplía lo que ve.
ROLES_DPGC = ("DPGC", "System Manager")
ROL_AUDITOR = "Auditor Interno"
ROL_CALIDAD = "Miembro de Comité de Calidad"
ABIERTAS = ("Planificada", "En ejecucion")
VERIFICADAS = ("Verificada", "Informe emitido", "Cerrada")
GRUPOS = {
	"atender": ("Planificada", "En ejecucion"),
	"verificacion": ("Ejecutada", "Verificada", "Informe emitido"),
	"cerradas": ("Cerrada",),
}
MAX_ALERTAS = 8


def dias_aviso():
	"""Días antes de la fecha límite en que una auditoría abierta avisa «por vencer» (`sgc_auditoria_dias_aviso`)."""
	return int((frappe.conf or {}).get("sgc_auditoria_dias_aviso") or 3)


def grupo_de(fila):
	"""«atender», «verificacion», «cerradas» u «otras» (anuladas): los grupos de la bandeja."""
	if fila["vencida"] and fila["estado"] in ABIERTAS:
		return "atender"
	return next((g for g, estados in GRUPOS.items() if fila["estado"] in estados), "otras")


def accion_de(fila, mia):
	"""El verbo del botón de la fila: el auditor del equipo inicia o continúa; los demás, ven."""
	if mia and fila["estado"] == "Planificada":
		return "Iniciar"
	if mia and fila["estado"] == "En ejecucion":
		return "Continuar"
	return "Ver"


def perfiles(roles):
	"""Los paneles del inicio, en el orden de la DPGC: DPGC > Auditor > Responsable de calidad."""
	salida = []
	if any(r in roles for r in ROLES_DPGC):
		salida.append("dpgc")
	if ROL_AUDITOR in roles:
		salida.append("auditor")
	if ROL_CALIDAD in roles:
		salida.append("calidad")
	return salida


@frappe.whitelist(methods=["GET"])
def inicio(periodo=None, programa=None, modalidad=None):
	"""El inicio de Auditoría según los perfiles de quien entra. Los filtros solo afectan al panel de la DPGC.

	Respuesta::

		{"usuario": {"nombre", "perfiles": ["dpgc" | "auditor" | "calidad"]}, "hoy", "dias_aviso", "umbrales",
		 "alertas": [{"tipo", "auditoria", "texto"}],
		 "dpgc": {"por_estado": {estado: n}, "vencidas", "devueltas", "por_vencer": [fila],
		          "verificacion": [{"usuario", "nombre", "finalizadas", "verificadas"}],
		          "resultados": resultados, "seguimiento": seguimiento,
		          "filtros": {"periodos", "programas", "modalidades"}} | None,
		 "auditor": {"asignadas", "en_ejecucion", "devueltas", "vencidas", "plazos": [fila]} | None,
		 "calidad": {"informes": [{"informe", "auditoria", "titulo", "estado", "fecha"}],
		             "resultados": resultados, "seguimiento": seguimiento} | None}

	`resultados` cuenta solo las auditorías con resultado oficial (cerradas o con el informe aprobado), igual
	que los informes: {"auditorias", "puntos", "posibles", "cumplimiento", "indicadores_con_dato",
	"indicadores_en_meta", "no_conformes", "por_programa", "por_tipo", "por_modalidad"}; cada grupo
	{"nombre", "auditorias", "puntos", "posibles", "cumplimiento", "indicadores_con_dato", "indicadores_en_meta"}.
	Cada `fila` es la del tablero más "accion" y "grupo".
	"""
	usuario = frappe.session.user
	mis_perfiles = perfiles(frappe.get_roles(usuario))
	todas = _auditorias({})
	programas = _programas({a.programa_sede for a in todas if a.programa_sede})
	filas, _puntos_de, _hallazgos_de = _filas(todas, programas)
	mias = _mias(usuario, [f["auditoria"] for f in filas])
	for f in filas:
		f["accion"] = accion_de(f, f["auditoria"] in mias)
		f["grupo"] = grupo_de(f)
	niveles = _niveles({f["proceso"] for f in filas})
	aviso = dias_aviso()

	dpgc = auditor = calidad = None
	if "dpgc" in mis_perfiles:
		elegidas = [
			f for f in filas
			if (not periodo or f["periodo"] == periodo)
			and (not programa or f["programa"] == programa)
			and (not modalidad or f["modalidad"] == modalidad)
		]
		dpgc = {
			"por_estado": {e: sum(f["estado"] == e for f in elegidas) for e in ESTADOS},
			"vencidas": sum(f["vencida"] for f in elegidas),
			"devueltas": sum(f["devuelta"] for f in elegidas),
			"por_vencer": _por_vencer(elegidas, aviso),
			"verificacion": _verificacion(elegidas),
			"resultados": _resultados(elegidas, niveles),
			"seguimiento": _seguimiento([f["auditoria"] for f in elegidas]),
			"filtros": {
				"periodos": sorted({f["periodo"] for f in filas if f["periodo"]}, reverse=True),
				"programas": sorted({f["programa"] for f in filas if f["programa"]}),
				"modalidades": sorted({f["modalidad"] for f in filas if f["modalidad"]}),
			},
		}
	if "auditor" in mis_perfiles:
		propias = [f for f in filas if f["auditoria"] in mias and f["estado"] != ANULADA]
		auditor = {
			"asignadas": len(propias),
			"en_ejecucion": sum(f["estado"] == "En ejecucion" for f in propias),
			"devueltas": sum(f["devuelta"] for f in propias),
			"vencidas": sum(f["vencida"] for f in propias),
			"plazos": sorted((f for f in propias if f["estado"] in ABIERTAS),
							 key=lambda f: (f["dias"] is None, f["dias"] or 0, f["auditoria"])),
		}
	if "calidad" in mis_perfiles:
		calidad = {
			"informes": _informes_publicados([f["auditoria"] for f in filas]),
			"resultados": _resultados(filas, niveles),
			"seguimiento": _seguimiento([f["auditoria"] for f in filas]),
		}
	return {
		"usuario": {"nombre": _nombres({usuario}).get(usuario) or usuario, "perfiles": mis_perfiles},
		"hoy": str(getdate(today())),
		"dias_aviso": aviso,
		"umbrales": ap.umbrales(),
		"alertas": _alertas(filas, mias, mis_perfiles, aviso),
		"dpgc": dpgc,
		"auditor": auditor,
		"calidad": calidad,
	}


@frappe.whitelist(methods=["GET"])
def bandeja(solo_mias=None):
	"""Las auditorías que el usuario puede leer, con su grupo, su plazo y el verbo de su botón.

	Respuesta: {"hoy", "dias_aviso", "dpgc": bool, "solo_mias": bool, "auditorias": [fila]}; cada `fila` es la del
	tablero (sin `por_registro`) más "accion", "grupo" y "mia". Con `solo_mias`, o si quien llama es auditor sin el
	perfil de la DPGC, solo aquellas en cuyo equipo está.
	"""
	usuario = frappe.session.user
	mis_perfiles = perfiles(frappe.get_roles(usuario))
	# Como en el sistema de la DPGC, el auditor ve en su bandeja solo las suyas aunque su rol lea todas.
	solo = cint(solo_mias) or ("auditor" in mis_perfiles and "dpgc" not in mis_perfiles)
	todas = _auditorias({})
	programas = _programas({a.programa_sede for a in todas if a.programa_sede})
	filas, _p, _h = _filas(todas, programas)
	mias = _mias(usuario, [f["auditoria"] for f in filas])
	salida = []
	for f in filas:
		mia = f["auditoria"] in mias
		if solo and not mia:
			continue
		f.pop("por_registro", None)
		salida.append({**f, "mia": mia, "accion": accion_de(f, mia), "grupo": grupo_de(f)})
	return {"hoy": str(getdate(today())), "dias_aviso": dias_aviso(), "dpgc": "dpgc" in mis_perfiles,
			"solo_mias": bool(solo), "auditorias": salida}


def _mias(usuario, auditorias):
	"""Las auditorías en cuyo equipo está el usuario."""
	if not auditorias:
		return set()
	return set(frappe.get_all("Equipo Auditoria", pluck="parent", limit=0, filters={
		"parenttype": "Auditoria", "parent": ["in", auditorias], "usuario": usuario}))


def _niveles(procesos):
	"""{proceso: nivel} (Estratégico, Clave, Soporte): el «tipo de proceso» de los resultados."""
	return _titulos("Proceso", "nivel", procesos)


def _arbol(procesos):
	"""{proceso: {nombre, tipo, macroproceso, macroproceso_nombre}}: dónde cae cada proceso en el mapa (1.26.0).

	El macroproceso es el antepasado más alto del árbol; un proceso sin padre es su propio macroproceso.
	"""
	procesos = {p for p in procesos if p}
	if not procesos:
		return {}
	todos = {p.name: p for p in frappe.get_all(
		"Proceso", fields=["name", "proceso", "nivel", "parent_proceso"], limit=0)}
	salida = {}
	for codigo in procesos & set(todos):
		raiz, vistos = codigo, set()
		while todos[raiz].parent_proceso in todos and raiz not in vistos:
			vistos.add(raiz)
			raiz = todos[raiz].parent_proceso
		salida[codigo] = {"nombre": todos[codigo].proceso or codigo, "tipo": todos[codigo].nivel or todos[raiz].nivel,
						  "macroproceso": raiz, "macroproceso_nombre": todos[raiz].proceso or raiz}
	return salida


def _por_vencer(filas, aviso):
	return sorted((f for f in filas if f["estado"] in ABIERTAS and f["dias"] is not None and 0 <= f["dias"] <= aviso),
				  key=lambda f: (f["dias"], f["auditoria"]))


def _verificacion(filas):
	"""Por auditor líder: cuántas finalizó y cuántas ya verificó la DPGC."""
	salida = {}
	for f in filas:
		if not f["lider_usuario"] or f["estado"] not in TERMINADAS:
			continue
		u = salida.setdefault(f["lider_usuario"], {"usuario": f["lider_usuario"], "nombre": f["lider"],
												   "finalizadas": 0, "verificadas": 0})
		u["finalizadas"] += 1
		u["verificadas"] += f["estado"] in VERIFICADAS
	return sorted(salida.values(), key=lambda u: (u["nombre"] or ""))


def _grupo(nombre, filas):
	puntos = sum(f["puntos"] for f in filas)
	posibles = sum(f["posibles"] for f in filas)
	return {"nombre": nombre, "auditorias": len(filas), "puntos": puntos, "posibles": posibles,
			"cumplimiento": ap.cumplimiento(puntos, posibles),
			"indicadores_con_dato": sum(f["indicadores_con_dato"] for f in filas),
			"indicadores_en_meta": sum(f["indicadores_en_meta"] for f in filas)}


def _agrupar(filas, clave, sin):
	grupos = {}
	for f in filas:
		grupos.setdefault(clave(f) or sin, []).append(f)
	return sorted((_grupo(n, fs) for n, fs in grupos.items()),
				  key=lambda g: (g["cumplimiento"] is None, -(g["cumplimiento"] or 0), g["nombre"]))


def _resultados(filas, niveles):
	"""Solo lo oficial (cerradas o con el informe aprobado): suma de puntos, nunca promedio de porcentajes."""
	oficiales = [f for f in filas if f["oficial"] and f["estado"] != ANULADA]
	return {
		**_grupo("Total", oficiales),
		"no_conformes": sum(f["no_conformes"] for f in oficiales),
		"por_programa": _agrupar(oficiales, lambda f: f["programa"], "Sin programa"),
		"por_tipo": _agrupar(oficiales, lambda f: niveles.get(f["proceso"]), "Sin tipo"),
		"por_modalidad": _agrupar(oficiales, lambda f: f["modalidad"], "Sin modalidad"),
	}


def _seguimiento(auditorias):
	"""Los hallazgos de esas auditorías por estado, y las no conformidades a las que escalaron sin cerrar."""
	hallazgos = [h for hs in _hallazgos(auditorias).values() for h in hs]
	por_estado = {}
	for h in hallazgos:
		por_estado[h.estado] = por_estado.get(h.estado, 0) + 1
	return {"total": len(hallazgos), "por_estado": por_estado,
			"nc_abiertas": sum(1 for h in hallazgos if h.no_conformidad and h.estado != "Cerrado")}


def _informes_publicados(auditorias):
	if not auditorias:
		return []
	try:
		filas = frappe.get_list(
			"Informe Auditoria", limit=0, order_by="fecha_aprobacion desc",
			filters={"auditoria": ["in", auditorias], "estado": ["in", INFORME_OFICIAL]},
			fields=["name", "auditoria", "estado", "fecha_aprobacion", "fecha_distribucion"])
	except frappe.PermissionError:
		return []
	titulos = _titulos("Auditoria", "titulo", {i.auditoria for i in filas})
	return [{"informe": i.name, "auditoria": i.auditoria, "titulo": titulos.get(i.auditoria) or i.auditoria,
			 "estado": i.estado, "fecha": str(i.fecha_distribucion or i.fecha_aprobacion or "") or None}
			for i in filas]


def _por_confirmar(auditorias):
	"""De esas auditorías, las que tienen un informe que espera la confirmación de quien llama."""
	if not auditorias:
		return []
	return frappe.get_all("Informe Auditoria", limit=0, order_by="fecha_emision asc", pluck="auditoria", filters={
		"auditoria": ["in", list(auditorias)], "estado": "Por confirmar", "emitido_por": ["!=", frappe.session.user]})


def _alertas(filas, mias, mis_perfiles, aviso):
	"""Lo que pide atención hoy, como las alertas del sistema de la DPGC; desaparece al atenderse."""
	salida = []
	dpgc = "dpgc" in mis_perfiles
	por_nombre = {f["auditoria"]: f for f in filas}
	for auditoria in _por_confirmar(mias):  # 1.28.0: el informe de una auditoría suya espera su confirmación
		if auditoria in por_nombre:
			salida.append({"tipo": "Por confirmar", "auditoria": auditoria,
						   "texto": f"{auditoria} · {por_nombre[auditoria]['programa']}: confirme su informe"})
	for f in sorted(filas, key=lambda f: (f["dias"] is None, f["dias"] or 0)):
		if f["auditoria"] not in mias and not dpgc:
			continue
		nombre = f"{f['auditoria']} · {f['programa']}"
		if f["devuelta"] and f["auditoria"] in mias:
			salida.append({"tipo": "Devuelta", "auditoria": f["auditoria"],
						   "texto": f"{nombre} fue devuelta: {f['motivo_devolucion']}"})
		elif f["estado"] in ABIERTAS and f["vencida"]:
			salida.append({"tipo": "Vencida", "auditoria": f["auditoria"],
						   "texto": f"{nombre} venció hace {-(f['dias'] or 0)} día(s)"})
		elif f["estado"] in ABIERTAS and f["dias"] is not None and 0 <= f["dias"] <= aviso:
			salida.append({"tipo": "Por vencer", "auditoria": f["auditoria"],
						   "texto": f"{nombre} vence hoy" if f["dias"] == 0 else f"{nombre} vence en {f['dias']} día(s)"})
		elif dpgc and f["estado"] == "Ejecutada":
			salida.append({"tipo": "Finalizada", "auditoria": f["auditoria"],
						   "texto": f"{nombre} fue finalizada y espera verificación"})
	return salida[:MAX_ALERTAS]


# ----------------------------------------------------------------------------------------------------- lecturas
def _auditorias(filtros):
	return frappe.get_list(
		"Auditoria", filters=filtros, limit=0, order_by="fecha_plan asc, name asc",
		fields=["name", "titulo", "estado", "programa_auditoria", "proceso", "programa_sede", "fecha_plan",
				"fecha_fin", "informe", "periodo_academico", "modalidad", "fecha_compromiso", "estado_plazo",
				"devoluciones", "motivo_devolucion", "procedimiento", "unidad_organica", "extraordinaria"])


def _campus(auditorias):
	"""{auditoría: sede} de las que se auditan por campus: sin programa y con una sede como unidad."""
	unidades = {a.get("unidad_organica") for a in auditorias if not a.programa_sede and a.get("unidad_organica")}
	if not unidades:
		return {}
	sedes = set(frappe.get_all("Unidad Organica", filters={"name": ["in", list(unidades)], "tipo": "Sede"},
							   pluck="name", limit=0))
	return {a.name: a.unidad_organica for a in auditorias if not a.programa_sede and a.get("unidad_organica") in sedes}


def _filas(auditorias, programas):
	"""(filas del tablero, {auditoría: [puntos]}, {auditoría: [hallazgos]})."""
	nombres = [a.name for a in auditorias]
	puntos_de = _puntos(nombres)
	hallazgos = _hallazgos(nombres)
	informes = _informes_oficiales(nombres)
	lideres = _lideres(nombres)
	dependencias = _dependencias({a.proceso for a in auditorias})
	campus = _campus(auditorias)
	sedes = _titulos("Unidad Organica", "nombre", {p.get("sede") for p in programas.values()} | set(campus.values()))
	facultades = _titulos("Unidad Organica", "nombre", {p.get("facultad") for p in programas.values()})
	hoy = getdate(today())
	filas = []
	for a in auditorias:
		p = programas.get(a.programa_sede) or {}
		sede = p.get("sede") or campus.get(a.name)
		puntos = puntos_de.get(a.name, [])
		resultados = [x["resultado"] for x in puntos if x["tipo"] != ap.INDICADOR]
		pts, posibles = ap.puntaje(resultados)
		con_dato, en_meta = ap.indicadores((x["tipo"], x["resultado"]) for x in puntos)
		fecha_limite = a.fecha_compromiso or a.fecha_fin or a.fecha_plan
		vencida = (a.estado_plazo == VENCIDO) if a.fecha_compromiso else bool(
			a.estado in POR_EMPEZAR and fecha_limite and getdate(fecha_limite) < hoy)
		dep = dependencias.get(a.proceso) or {}
		lider = lideres.get(a.name) or {}
		filas.append({
			"auditoria": a.name,
			"titulo": a.titulo or a.name,
			"programa": p.get("nombre") or a.titulo or a.name,
			"programa_sede": a.programa_sede,
			"sede": sede,
			"sede_nombre": sedes.get(sede) or sede,
			"facultad": p.get("facultad"),
			"facultad_nombre": facultades.get(p.get("facultad")) or p.get("facultad"),
			"proceso": a.proceso,
			"estado": a.estado,
			"fecha_plan": str(a.fecha_plan) if a.fecha_plan else None,
			"vencida": vencida,
			"fecha_limite": str(fecha_limite) if fecha_limite else None,
			"estado_plazo": a.estado_plazo,
			"modalidad": a.modalidad,
			"dependencia": dep.get("unidad"),
			"dependencia_nombre": dep.get("nombre"),
			"indicadores_con_dato": con_dato,
			"indicadores_en_meta": en_meta,
			"lider": lider.get("nombre"),
			"lider_usuario": lider.get("usuario"),
			"puntos": pts,
			"posibles": posibles,
			"cumplimiento": ap.cumplimiento(pts, posibles),
			"conformes": sum(r in (ap.CONFORME, ap.OBSERVACION) for r in resultados),
			"parciales": resultados.count(ap.PARCIAL),
			"no_conformes": resultados.count(ap.NO_CONFORME),
			"no_aplica": resultados.count(ap.NO_APLICA),
			"pendientes": resultados.count(PENDIENTE),
			"hallazgos": len(hallazgos.get(a.name, [])),
			"sin_hallazgo": sum(1 for x in puntos if x["resultado"] == ap.NO_CONFORME and not x["hallazgo"]),
			"sin_evidencia": sum(1 for x in puntos if x["sin_evidencia"]),
			"oficial": a.estado == "Cerrada" or a.name in informes,
			"por_registro": {x["codigo"]: x["resultado"] for x in puntos},
			# 1.20.0 (inicio por perfil y bandeja).
			"periodo": a.periodo_academico,
			"dias": (getdate(fecha_limite) - hoy).days if fecha_limite else None,
			"devuelta": a.estado == "En ejecucion" and bool(a.devoluciones),
			"motivo_devolucion": a.motivo_devolucion if a.estado == "En ejecucion" and a.devoluciones else None,
			"procedimientos": sorted({x["procedimiento"] for x in puntos if x["procedimiento"]}
									 or ({a.procedimiento} if a.procedimiento else set())),
		})
	return filas, puntos_de, hallazgos


def _puntos(auditorias):
	"""{auditoría: [punto]} de sus listas de verificación, en orden. Los puntos de varias listas se suman."""
	if not auditorias:
		return {}
	listas = frappe.get_list("Lista Verificacion", filters={"auditoria": ["in", auditorias]},
							 fields=["name", "auditoria", "procedimiento"], limit=0, order_by="creation asc")
	de_lista = {l.name: l.auditoria for l in listas}
	proc_de = {l.name: l.procedimiento for l in listas}
	if not de_lista:
		return {}
	# Los puntos son filas hijas de listas que el usuario YA puede leer (get_list de arriba).
	items = frappe.get_all(
		"Item Verificacion", filters={"parenttype": "Lista Verificacion", "parent": ["in", list(de_lista)]},
		fields=["parent", "idx", "orden", "pregunta", "resultado", "notas", "evidencia", "evidencia_vista",
				"hallazgo", "tipo", "codigo", "valor_obtenido", "valor_meta", "sensible"],
		order_by="parent asc, idx asc", limit=0)
	salida = {}
	for i in items:
		reg = registro(i.pregunta, i.orden or i.idx, i.codigo, proc_de.get(i.parent))
		resultado = i.resultado or PENDIENTE
		salida.setdefault(de_lista[i.parent], []).append({
			"orden": i.orden or i.idx,
			**reg,
			"pregunta": i.pregunta,
			"resultado": resultado,
			"observacion": i.notas or None,
			"evidencia": bool(i.evidencia or (i.evidencia_vista or "").strip()),
			"sin_evidencia": ap.sin_evidencia(resultado, i.evidencia, i.evidencia_vista),
			"hallazgo": i.hallazgo or None,
			"lista": i.parent,
			"tipo": i.tipo or ap.PREGUNTA,
			"valor_obtenido": i.valor_obtenido if i.tipo == ap.INDICADOR else None,
			"meta": i.valor_meta if i.tipo == ap.INDICADOR else None,
			"sensible": bool(i.sensible),
		})
	return salida


def _hallazgos(auditorias):
	if not auditorias:
		return {}
	try:
		filas = frappe.get_list("Hallazgo Auditoria", filters={"auditoria": ["in", auditorias]}, limit=0,
								fields=["name", "auditoria", "tipo", "estado", "no_conformidad"])
	except frappe.PermissionError:
		return {}
	salida = {}
	for h in filas:
		salida.setdefault(h.auditoria, []).append(h)
	return salida


def _informes_oficiales(auditorias):
	if not auditorias:
		return set()
	try:
		return {i.auditoria for i in frappe.get_list(
			"Informe Auditoria", filters={"auditoria": ["in", auditorias], "estado": ["in", INFORME_OFICIAL]},
			fields=["auditoria"], limit=0)}
	except frappe.PermissionError:
		return set()


def _lideres(auditorias):
	"""{auditoría: {usuario, nombre}}: el auditor líder del equipo, o el primero si no hay líder."""
	if not auditorias:
		return {}
	equipo = frappe.get_all("Equipo Auditoria", limit=0, order_by="parent asc, idx asc",
							filters={"parenttype": "Auditoria", "parent": ["in", auditorias]},
							fields=["parent", "usuario", "rol"])
	elegido = {}
	for m in equipo:
		if not m.usuario:
			continue
		if m.parent not in elegido or (m.rol == "Auditor lider" and elegido[m.parent].rol != "Auditor lider"):
			elegido[m.parent] = m
	nombres = _nombres({m.usuario for m in elegido.values()})
	return {a: {"usuario": m.usuario, "nombre": nombres.get(m.usuario) or m.usuario} for a, m in elegido.items()}


def _dependencias(procesos):
	"""{proceso: {unidad, nombre}}: la unidad dueña de cada proceso (`Proceso.propietario_unidad`)."""
	procesos = {p for p in procesos if p}
	if not procesos:
		return {}
	try:
		filas = frappe.get_list("Proceso", filters={"name": ["in", list(procesos)]},
								fields=["name", "propietario_unidad"], limit=0)
	except frappe.PermissionError:
		return {}
	nombres = _titulos("Unidad Organica", "nombre", {f.propietario_unidad for f in filas})
	return {f.name: {"unidad": f.propietario_unidad, "nombre": nombres.get(f.propietario_unidad)}
			for f in filas if f.propietario_unidad}


def _por_dependencia(filas):
	"""Cumplimiento por dependencia dueña del proceso: suma de puntos, nunca promedio de porcentajes."""
	grupos = {}
	for f in filas:
		clave = f["dependencia"] or ""
		g = grupos.setdefault(clave, {
			"dependencia": f["dependencia"], "nombre": f["dependencia_nombre"] or f["dependencia"] or "Sin dependencia",
			"auditorias": 0, "evaluadas": 0, "oficiales": 0, "puntos": 0.0, "posibles": 0.0,
			"indicadores_con_dato": 0, "indicadores_en_meta": 0})
		g["auditorias"] += 1
		g["evaluadas"] += bool(f["posibles"])
		g["oficiales"] += bool(f["oficial"])
		for k in ("puntos", "posibles", "indicadores_con_dato", "indicadores_en_meta"):
			g[k] += f[k]
	for g in grupos.values():
		g["cumplimiento"] = ap.cumplimiento(g["puntos"], g["posibles"])
	return sorted(grupos.values(), key=lambda g: (g["cumplimiento"] is None, g["cumplimiento"] or 0, g["nombre"]))


def _nombres(usuarios):
	if not usuarios:
		return {}
	return {u.name: u.full_name for u in frappe.get_all(
		"User", filters={"name": ["in", list(usuarios)]}, fields=["name", "full_name"], limit=0)}


def _titulos(doctype, campo, nombres):
	nombres = {n for n in nombres if n}
	if not nombres:
		return {}
	try:
		filas = frappe.get_list(doctype, filters={"name": ["in", list(nombres)]}, fields=["name", campo], limit=0)
	except frappe.PermissionError:
		return {}
	return {r.name: r.get(campo) for r in filas}


# ------------------------------------------------------------------------------------------------- agregados
def _registros(puntos_de):
	"""Cada registro (punto de la lista), en su orden, con cuántas auditorías lo tienen en cada resultado."""
	orden, salida = [], {}
	for puntos in puntos_de.values():
		for x in puntos:
			if x["codigo"] not in salida:
				orden.append((x["orden"], x["codigo"]))
				salida[x["codigo"]] = {"codigo": x["codigo"], "procedimiento": x["procedimiento"], "nombre": x["nombre"],
									   "tipo": x["tipo"], "conformes": 0, "observaciones": 0, "parciales": 0, "no_conformes": 0, "no_aplica": 0, "pendientes": 0}
			clave = {ap.CONFORME: "conformes", ap.OBSERVACION: "conformes", ap.PARCIAL: "parciales",
					 ap.NO_CONFORME: "no_conformes", ap.NO_APLICA: "no_aplica"}.get(x["resultado"], "pendientes")
			salida[x["codigo"]][clave] += 1
			# 1.24.0: una observación es un punto conforme (vale 1), pero se cuenta aparte: es donde se puede mejorar.
			salida[x["codigo"]]["observaciones"] += x["resultado"] == ap.OBSERVACION
	return [salida[c] for _o, c in sorted(orden)]


def _es_nc(h):
	return (h.tipo or "").startswith("No conformidad")


def _embudo(hallazgos):
	"""Del hallazgo a la mejora: cuántos llegan a no conformidad, a acción y a eficacia verificada."""
	ncs = [h.no_conformidad for h in hallazgos if h.no_conformidad]
	con_accion = eficaces = 0
	if hallazgos:
		# 1.26.0: la acción cuelga del hallazgo (pantalla de seguimiento) o de la no conformidad a la que escaló.
		try:
			acciones = frappe.get_list("Accion Mejora", limit=0, fields=["no_conformidad", "hallazgo_auditoria"], or_filters={
				"hallazgo_auditoria": ["in", [h.name for h in hallazgos]], "no_conformidad": ["in", ncs or [""]]})
		except frappe.PermissionError:
			acciones = []
		de_hallazgo = {a.hallazgo_auditoria for a in acciones if a.hallazgo_auditoria}
		de_nc = {a.no_conformidad for a in acciones if a.no_conformidad}
		con_accion = sum(1 for h in hallazgos if h.name in de_hallazgo or (h.no_conformidad and h.no_conformidad in de_nc))
	if ncs:
		try:
			eficaces = len(frappe.get_list("No Conformidad", filters={"name": ["in", ncs], "estado": NC_EFICAZ},
										   pluck="name", limit=0))
		except frappe.PermissionError:
			eficaces = 0
	por_tipo = {}
	for h in hallazgos:
		por_tipo[h.tipo] = por_tipo.get(h.tipo, 0) + 1
	return {
		"por_tipo": por_tipo,
		"total": len(hallazgos),
		"no_conformidades": sum(1 for h in hallazgos if _es_nc(h)),
		"escalados": len(ncs),
		"acciones": con_accion,
		"eficaces": eficaces,
		"cerrados": sum(1 for h in hallazgos if h.estado == "Cerrado"),
	}


def _auditores(filas):
	salida = {}
	for f in filas:
		if not f["lider_usuario"]:
			continue
		u = salida.setdefault(f["lider_usuario"], {
			"usuario": f["lider_usuario"], "nombre": f["lider"], "asignadas": 0, "planificadas": 0,
			"en_ejecucion": 0, "terminadas": 0, "vencidas": 0})
		u["asignadas"] += 1
		u["planificadas"] += f["estado"] == "Planificada"
		u["en_ejecucion"] += f["estado"] == "En ejecucion"
		u["terminadas"] += f["estado"] in TERMINADAS
		u["vencidas"] += f["vencida"]
	return sorted(salida.values(), key=lambda u: (-u["asignadas"], u["nombre"] or ""))


def _programa_auditoria(elegido, auditorias):
	nombre = elegido or next(iter({a.programa_auditoria for a in auditorias if a.programa_auditoria}), None)
	if not nombre or (not elegido and len({a.programa_auditoria for a in auditorias}) > 1):
		return None
	try:
		p = frappe.get_list("Programa Auditoria", filters={"name": nombre}, limit=1,
							fields=["name", "titulo", "periodo_academico", "estado"])
	except frappe.PermissionError:
		return None
	return {"codigo": p[0].name, "titulo": p[0].titulo or p[0].name, "periodo": p[0].periodo_academico,
			"estado": p[0].estado} if p else None


def _filtros(auditorias, programas, campus):
	def opciones(titulos):
		return sorted(({"value": k, "label": v or k} for k, v in titulos.items() if k), key=lambda x: x["label"])

	return {
		"programas_auditoria": opciones(_titulos("Programa Auditoria", "titulo",
												 {a.programa_auditoria for a in auditorias})),
		"procesos": opciones(_titulos("Proceso", "proceso", {a.proceso for a in auditorias})),
		"sedes": opciones(_titulos("Unidad Organica", "nombre",
								   {p.get("sede") for p in programas.values()} | set(campus.values()))),
		"facultades": opciones(_titulos("Unidad Organica", "nombre", {p.get("facultad") for p in programas.values()})),
		"modalidades": [{"value": m, "label": m} for m in sorted({a.modalidad for a in auditorias if a.modalidad})],
		"estados": [{"value": e, "label": ETIQUETA_ESTADO.get(e, e)} for e in ESTADOS],
	}

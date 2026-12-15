"""Tablero de acreditación para la capa de presentación (`/sgc/acreditacion`). Solo lectura.

Los datos salen de los mismos cálculos que los informes «Avance de Autoevaluaciones» y «Avance por
Estándar», así que la capa y el Desk dicen lo mismo. Los umbrales y el estado de cada cifra los decide el
servidor: la capa solo los pinta.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import re

import frappe
from frappe import _

from sgc import responsables as sgc_responsables
from sgc import scoring
from sgc.sgc_acreditacion.report.avance_de_autoevaluaciones import avance_de_autoevaluaciones
from sgc.sgc_acreditacion.report.avance_por_estandar import avance_por_estandar

PLANIFICADA = "Planificada"


@frappe.whitelist(methods=["GET"])
def tablero(marco_normativo=None, sede=None, estandar=None, facultad=None, periodo=None):
	"""Avance de cada autoevaluación que el usuario puede leer.

	Respuesta::

		{"umbral": 75.0, "umbrales": {"logrado": 75.0, "en_proceso": 25.0},
		 "resumen": {"autoevaluaciones", "iniciadas", "promedio", "valoracion", "listas", "estandares", "criterios",
		             "logrados", "en_proceso", "no_logrados", "pendientes"},
		 "programas": [{"autoevaluacion", "titulo", "programa", "programa_sede", "sede", "sede_nombre", "facultad",
		                "facultad_nombre", "estado", "iniciada", "avance", "valoracion", "lista",
		                "mas_bajo": {"codigo", "avance", "valoracion"} | None, "logrados", "en_proceso",
		                "no_logrados", "pendientes",
		                "por_estandar": [{"estandar", "codigo", "avance", "valoracion"}],
		                "por_criterio": {criterio: juicio}}],
		 "estandares": [{"estandar", "codigo", "denominacion", "avance", "valoracion"}],
		 "criterios": [{"criterio", "codigo", "estandar", "estandar_codigo", "denominacion", "logrados",
		                "en_proceso", "no_logrados", "pendientes"}],
		 "filtros": {"sedes", "facultades", "estandares", "periodos": [{"value", "label"}]},
		 "evolucion": {programa_sede: [{"autoevaluacion", "titulo", "periodo", "tipo", "avance", "fase"}]}}

	`valoracion` es «Logrado», «En proceso», «No logrado» o «Sin empezar» (planificada); `umbrales` son los
	cortes de esa valoración en la instancia (para pintar las zonas, no para recalcularla). En `resumen`,
	`estandares` y `criterios` son los del modelo (o del estándar filtrado) y los juicios suman los criterios
	de las iniciadas. `estandares` (raíz) es el avance promedio de cada estándar entre las iniciadas.
	`criterios` son los del modelo (o del estándar filtrado) con cuántos programas en curso lo tienen en
	cada juicio; `por_criterio` es el juicio de cada criterio en ese programa: «Logrado», «En proceso»,
	«No logrado», «No aplica» o «Sin valorar». `periodo` acota a las autoevaluaciones de ese periodo académico;
	`filtros.periodos` son los periodos con alguna autoevaluación que el usuario puede leer, del más reciente al
	más antiguo, y no dependen del periodo elegido (para poder cambiar de uno a otro). `evolucion` da, por
	programa y sede, sus autoevaluaciones iniciadas de la más antigua a la más reciente: respeta los demás filtros,
	pero no el de periodo, porque muestra las vueltas del ciclo.
	"""
	filtros = frappe._dict(marco_normativo=marco_normativo, sede=sede, estandar=estandar, facultad=facultad,
						   periodo_academico=periodo)
	umbral = scoring.umbrales()["evaluacion_externa"]
	filas = avance_de_autoevaluaciones.filas(filtros)
	titulos = _titulos("Autoevaluacion", "titulo", {f["autoevaluacion"] for f in filas})
	sedes = _titulos("Unidad Organica", "nombre", {f["sede"] for f in filas if f["sede"]})
	facultades = _titulos("Unidad Organica", "nombre", {f["facultad"] for f in filas if f.get("facultad")})
	marcos = {f["marco_normativo"] for f in filas if f.get("marco_normativo")}
	opciones_estandar = _estandares(marcos)
	criterios = _criterios(marcos, opciones_estandar, estandar)
	de_cada_marco = {}
	for c in criterios:
		de_cada_marco.setdefault(c.pop("marco_normativo"), []).append(c["criterio"])

	programas = []
	for f in filas:
		iniciada = f["estado"] != PLANIFICADA
		mas_bajo = f["mas_bajo"]
		programas.append({
			"autoevaluacion": f["autoevaluacion"],
			"titulo": titulos.get(f["autoevaluacion"]) or f["autoevaluacion"],
			"programa": f["programa"],
			"programa_sede": f["programa_sede"],
			"sede": f["sede"],
			"sede_nombre": sedes.get(f["sede"]) or f["sede"],
			"facultad": f.get("facultad"),
			"facultad_nombre": facultades.get(f.get("facultad")) or f.get("facultad"),
			"estado": f["estado"],
			"iniciada": iniciada,
			"avance": _avance(f["avance"]),
			"valoracion": scoring.valoracion_por_avance(f["avance"]) if iniciada else _("Sin empezar"),
			"lista": f["lista"],
			"fase": f["fase"],
			"tipo": f["tipo"],
			"periodo": f["periodo"],
			"mas_bajo": {
				"codigo": mas_bajo["codigo"],
				"avance": _avance(mas_bajo["avance"]),
				"valoracion": scoring.valoracion_por_avance(mas_bajo["avance"]),
			} if mas_bajo else None,
			"logrados": f["logrados"],
			"en_proceso": f["en_proceso"],
			"no_logrados": f["no_logrados"],
			"pendientes": f["pendientes"],
			"por_estandar": [{
				"estandar": e["estandar"], "codigo": e["codigo"], "avance": _avance(e["avance"]),
				"valoracion": scoring.valoracion_por_avance(e["avance"]),
			} for e in f.get("por_estandar") or []],
			"por_criterio": {
				c: JUICIO_DE.get(f["juicios"].get(c) or "", SIN_VALORAR)
				for c in de_cada_marco.get(f.get("marco_normativo"), [])
			} if iniciada else {},
		})

	iniciadas = [p for p in programas if p["iniciada"]]
	promedio = _avance(sum(p["avance"] for p in iniciadas) / len(iniciadas)) if iniciadas else 0.0
	n_estandares, n_criterios = _tamano_del_modelo(marcos, estandar)
	return {
		"umbral": umbral,
		"umbrales": _cortes(),
		"modelos": _modelos(marcos),
		"resumen": {
			"autoevaluaciones": len(programas),
			"iniciadas": len(iniciadas),
			"promedio": promedio,
			"valoracion": scoring.valoracion_por_avance(promedio) if iniciadas else _("Sin empezar"),
			"listas": sum(1 for p in programas if p["lista"]),
			"brecha_superada": sum(1 for p in programas if p["fase"] == scoring.BRECHA_SUPERADA),
			"estandares": n_estandares,
			"criterios": n_criterios,
			**{k: sum(p[k] for p in iniciadas) for k in ("logrados", "en_proceso", "no_logrados", "pendientes")},
		},
		"programas": programas,
		"estandares": _promedio_por_estandar(iniciadas, opciones_estandar),
		"criterios": _conteo_por_criterio(criterios, iniciadas),
		"filtros": {
			"sedes": _opciones(sedes),
			"facultades": _opciones(facultades),
			"estandares": opciones_estandar,
			"periodos": _periodos(marco_normativo),
		},
		"evolucion": _evolucion(filas if not periodo else avance_de_autoevaluaciones.filas({**filtros, "periodo_academico": None})),
	}


SIN_VALORAR = "Sin valorar"
JUICIO_DE = {"Cumple": "Logrado", "Cumple parcial": "En proceso", "No cumple": "No logrado", "No aplica": "No aplica"}
CLAVE_DE = {"Logrado": "logrados", "En proceso": "en_proceso", "No logrado": "no_logrados", SIN_VALORAR: "pendientes"}


def _criterios(marcos, opciones_estandar, estandar=None):
	"""Criterios del modelo en su orden, con código corto «E1-C1» y su estándar."""
	if not marcos:
		return []
	cortos = {o["value"]: o["label"].partition(". ")[0] for o in opciones_estandar}
	filtro = {"marco_normativo": ["in", list(marcos)], "tipo": "Criterio"}
	if estandar:
		filtro["parent_elemento_marco"] = estandar
	try:
		filas = frappe.get_list(
			"Elemento Marco", filters=filtro, order_by="lft asc", limit=0,
			fields=["name", "codigo", "denominacion", "parent_elemento_marco", "marco_normativo"])
	except frappe.PermissionError:
		return []
	salida = []
	for c in filas:
		corto_est = cortos.get(c.parent_elemento_marco, "")
		corto = (c.codigo or c.name).rsplit("-", 1)[-1]
		# «CONEAU-1.1» → «E1-C1»; «…-E1-C1» → «E1-C1»; otro formato, tal cual
		numero = re.fullmatch(r"\d+\.(\d+)|C(\d+)", corto)
		salida.append({
			"criterio": c.name,
			"codigo": f"{corto_est}-C{numero.group(1) or numero.group(2)}" if numero and corto_est else corto,
			"estandar": c.parent_elemento_marco,
			"estandar_codigo": corto_est,
			"denominacion": c.denominacion or "",
			"marco_normativo": c.marco_normativo,
		})
	return salida


def _conteo_por_criterio(criterios, iniciadas):
	"""Cuántos programas en curso tienen cada criterio logrado, en proceso, no logrado o sin valorar."""
	salida = []
	for c in criterios:
		cuenta = dict.fromkeys(CLAVE_DE.values(), 0)
		for p in iniciadas:
			juicio = p["por_criterio"].get(c["criterio"])
			if juicio in CLAVE_DE:
				cuenta[CLAVE_DE[juicio]] += 1
		salida.append({**c, **cuenta})
	return salida


def _opciones(titulos):
	return sorted(({"value": k, "label": v or k} for k, v in titulos.items()), key=lambda x: x["label"])


def _promedio_por_estandar(iniciadas, opciones_estandar):
	"""Avance promedio de cada estándar entre las autoevaluaciones iniciadas, en el orden del modelo."""
	denominaciones = {o["value"]: o["label"].partition(". ")[2] or o["label"] for o in opciones_estandar}
	acumulado = {}
	for p in iniciadas:
		for e in p["por_estandar"]:
			acumulado.setdefault(e["estandar"], (e["codigo"], []))[1].append(e["avance"])
	salida = []
	for nombre, (codigo, avances) in acumulado.items():
		avance = sum(avances) / len(avances)
		salida.append({"estandar": nombre, "codigo": codigo, "denominacion": denominaciones.get(nombre, ""),
					   "avance": _avance(avance), "valoracion": scoring.valoracion_por_avance(avance)})
	orden = list(denominaciones)
	salida.sort(key=lambda e: orden.index(e["estandar"]) if e["estandar"] in orden else len(orden))
	return salida


def _tamano_del_modelo(marcos, estandar=None):
	"""(n.º de estándares, n.º de criterios) de los modelos, o del estándar filtrado."""
	if not marcos:
		return 0, 0
	def contar(filtro):
		return len(frappe.get_list("Elemento Marco", filters=filtro, pluck="name", limit=0))

	try:
		if estandar:
			lft, rgt = frappe.db.get_value("Elemento Marco", estandar, ["lft", "rgt"]) or (0, 0)
			return 1, contar({"tipo": "Criterio", "lft": [">", lft], "rgt": ["<", rgt]})
		filtro = {"marco_normativo": ["in", list(marcos)]}
		return contar({**filtro, "tipo": "Estandar"}), contar({**filtro, "tipo": "Criterio"})
	except frappe.PermissionError:
		return 0, 0


@frappe.whitelist(methods=["GET"])
def detalle(autoevaluacion):
	"""Avance por estándar de UNA autoevaluación. Sin permiso de lectura, PermissionError.

	Respuesta::

		{"autoevaluacion", "titulo", "estado", "programa_sede", "avance", "valoracion", "umbral", "umbrales",
		 "estandares": [{"estandar", "codigo", "denominacion", "avance", "valoracion", "criterios",
		                 "logrados", "en_proceso", "no_logrados", "pendientes", "nivel_propuesto",
		                 "nivel"}],
		 "responsable_calidad"}

	`responsable_calidad` es el nombre del responsable de calidad vigente del programa en su sede (el presidente de
	su comité de autoevaluación, `sgc.responsables`), o None si no lo hay.
	"""
	ae = frappe.get_doc("Autoevaluacion", autoevaluacion)
	ae.check_permission("read")
	filas, total = avance_por_estandar.estandares_de(ae)
	iniciada = ae.estado != PLANIFICADA
	estandares = []
	for f in filas:
		codigo, _sep, denominacion = f["denominacion"].partition(". ")
		estandares.append({
			"estandar": f["estandar"],
			"codigo": codigo,
			"denominacion": denominacion or f["denominacion"],
			"avance": _avance(f["avance"]),
			"valoracion": f["semaforo"],
			"criterios": f["criterios"],
			"logrados": f["logrados"],
			"en_proceso": f["en_proceso"],
			"no_logrados": f["no_logrados"],
			"pendientes": f["pendientes"],
			"nivel_propuesto": f["nivel_propuesto"],
			"nivel": f["nivel"],
		})
	return {
		"autoevaluacion": ae.name,
		"titulo": ae.titulo,
		"estado": ae.estado,
		"programa_sede": ae.programa_sede,
		"avance": _avance(total),
		"valoracion": scoring.valoracion_por_avance(total) if iniciada else _("Sin empezar"),
		"umbral": scoring.umbrales()["evaluacion_externa"],
		"umbrales": _cortes(),
		"estandares": estandares,
		"responsable_calidad": (sgc_responsables.de_programa(ae.programa_sede) or {}).get("nombre"),
	}


def _evolucion(filas):
	"""Las autoevaluaciones iniciadas de cada programa y sede, de la más antigua a la más reciente: por periodo
	(«2026-I» antes que «2026-II») y, dentro de él, por fecha de inicio. Las vueltas del ciclo de acreditación
	(acta del 3-dic-2026 con la DPGC): si el avance sube de un semestre a otro."""
	iniciadas = [f for f in filas if f["estado"] != PLANIFICADA and f.get("programa_sede")]
	titulos = _titulos("Autoevaluacion", "titulo", {f["autoevaluacion"] for f in iniciadas})
	evolucion = {}
	for f in sorted(iniciadas, key=lambda f: (f["periodo"] or "~", str(f.get("fecha_inicio") or ""), f["autoevaluacion"])):
		evolucion.setdefault(f["programa_sede"], []).append({
			"autoevaluacion": f["autoevaluacion"],
			"titulo": titulos.get(f["autoevaluacion"]) or f["autoevaluacion"],
			"periodo": f["periodo"],
			"tipo": f["tipo"],
			"avance": _avance(f["avance"]),
			"fase": f["fase"],
		})
	return evolucion


def _periodos(marco_normativo=None):
	"""Los periodos académicos con alguna autoevaluación que el usuario puede leer, del más reciente al más antiguo
	(«2027-I», «2026-II», «2026-I»: el código ordena bien así). Con la DPGC el ciclo va por semestres (3-dic-2026)."""
	filtros = {"periodo_academico": ["is", "set"]}
	if marco_normativo:
		filtros["marco_normativo"] = marco_normativo
	nombres = {r.periodo_academico for r in frappe.get_list(
		"Autoevaluacion", filters=filtros, fields=["periodo_academico"], limit=0)}
	return [{"value": n, "label": n} for n in sorted(nombres, reverse=True)]


def _avance(valor):
	"""El avance tal cual, con 4 decimales: la pantalla decide cómo mostrarlo. Redondear aquí a uno subía 49,96 a
	50,0, la cifra exacta del corte de la brecha básica, en un programa que no lo alcanza."""
	return round(valor, 4)


def _cortes():
	u = scoring.umbrales()
	return {"logrado": u["logrado"], "en_proceso": u["en_proceso"], "brecha_basica": u["brecha_basica"],
			"evaluacion_externa": u["evaluacion_externa"]}


def _modelos(marcos):
	"""El modelo de cada marco en pantalla (ente, nombre y versión), para nombrarlo en el título: un tablero de
	un ente no debe confundirse con el de otro (3-dic-2026, con la DPGC)."""
	if not marcos:
		return []
	return [
		{"marco": m.name, "ente": m.ente, "nombre": m.nombre or m.codigo or m.name, "version": m.version}
		for m in frappe.get_all("Marco Normativo", filters={"name": ["in", list(marcos)]},
								fields=["name", "codigo", "nombre", "ente", "version"], order_by="name asc")
	]


def _titulos(doctype, campo, nombres):
	"""{name: título} de lo que el usuario puede leer."""
	if not nombres:
		return {}
	try:
		filas = frappe.get_list(doctype, filters={"name": ["in", list(nombres)]}, fields=["name", campo], limit=0)
	except frappe.PermissionError:
		return {}  # quien no puede leer el título ve el código: no se salta el permiso
	return {r.name: r.get(campo) for r in filas}


def _estandares(marcos):
	if not marcos:
		return []
	try:
		estandares = frappe.get_list(
			"Elemento Marco", filters={"marco_normativo": ["in", list(marcos)], "tipo": "Estandar"},
			fields=["name", "codigo", "denominacion"], order_by="lft asc", limit=0)
	except frappe.PermissionError:
		return []
	return [{"value": e.name, "label": f"{(e.codigo or e.name).rsplit('-', 1)[-1]}. {e.denominacion}"}
			for e in estandares]

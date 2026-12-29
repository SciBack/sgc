# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""M06 — Auditoría interna de calidad.

Cada auditoría concreta cuelga (opcionalmente) de un Programa Auditoria y
recorre el ciclo de vida del Select `estado`:

    Planificada -> En ejecucion -> Ejecutada -> Verificada -> Informe emitido -> Cerrada
                 (Planificada / En ejecucion) -> Anulada

Desde la 1.18.0 (acta de la DPGC del 15-dic-2026):

- **Verificación del trabajo de campo.** «Ejecutada» es «pendiente de verificar»: la DPGC
  revisa cinco puntos y la da por «Verificada» (no puede verificar quien la auditó), o la
  devuelve al auditor con un motivo y los puntos de la lista que debe corregir.
- **Anulada**, con motivo: no se ejecuta ni cuenta en los resultados.
- **Plazo**: `fecha_compromiso` (fecha límite) y el estado del plazo de `sgc/plazos.py`;
  «Vencido» si pasa sin ejecutarse. La tarea diaria lo recalcula.
- **Auditor obligatorio** en las auditorías de un programa aprobado, y **independencia por
  escuela**: nadie audita la escuela (o la unidad) a la que pertenece.
- **Reasignar** el auditor (DPGC), con motivo en el historial.
- **Lista desde la ficha del procedimiento** (`generar_lista_desde_procedimiento`).

El código lo genera Frappe de forma nativa (autoname `format:AUD-{YYYY}-{###}`),
así que aquí NO se autogenera.

Validaciones INCREMENTALES por etapa (mismo patrón que M05 No Conformidad):
  En ejecucion  -> exige equipo auditor, criterios y evidencia de independencia
                   (ISO 19011 / ISO 21001 cl. 9.2.2 e); autocompleta fecha_inicio.
  Ejecutada     -> autocompleta fecha_fin.
  Informe emitido -> exige el Informe Auditoria vinculado y que ese informe
                     pertenezca a esta auditoría.
  Cerrada       -> no se cierra una auditoría sin informe emitido.

Y una que no depende del estado: el responsable del proceso auditado no puede
estar en el equipo auditor (`_validar_independencia_real`). El Check
`independiente_del_area` lo marca el propio interesado, así que por sí solo no
prueba nada.

Plan de actividades (#35): cada actividad con responsable le deja a esa persona
una tarea en su lista de pendientes (`sgc/tareas.py`), una por persona y no por
actividad, con la próxima actividad pendiente como vencimiento. Quién marcó una
actividad como realizada lo sella el sistema (`_sellar_actividades`).
"""
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import formatdate, getdate, nowdate

from sgc import auditoria_alcance, auditoria_puntaje, competencias, plazos, tareas
from sgc.sgc_auditoria.doctype.informe_auditoria.informe_auditoria import (
    POR_CONFIRMAR,
    auditores_de,
    informe_aprobado,
)

# Orden del ciclo de vida (coincide con el Workflow "Auditoria SGC").
ORDEN = {
    "Planificada": 0,
    "En ejecucion": 1,
    "Ejecutada": 2,
    "Verificada": 3,
    "Informe emitido": 4,
    "Cerrada": 5,
}
ANULADA = "Anulada"
# Lo que la DPGC revisa antes de dar la auditoría por verificada.
PUNTOS_VERIFICACION = ("verif_evaluaciones", "verif_observaciones", "verif_evidencias",
                       "verif_indicadores", "verif_hallazgos")
ROLES_COORDINACION = ("DPGC", "System Manager")
PROGRAMA_EN_MARCHA = ("Aprobado", "En ejecucion")


class Auditoria(Document):
    def validate(self):
        self._criterio_del_procedimiento()
        self._validar_requisitos_por_estado()
        self._validar_transicion()
        self._validar_auditor_obligatorio()
        self._validar_independencia_real()
        self._validar_independencia_escuela()
        self._sellar_actividades()
        plazos.aplicar(self)

    def on_update(self):
        self._sincronizar_tareas()
        if self.flags.get("devuelta"):
            self._reabrir_listas()
        if self.flags.get("sin_verificacion"):
            self.flags.sin_verificacion = False
            self.add_comment("Comment", _("Cerrada sin verificación: la cierra quien la auditó."))

    # ------------------------------------------------ plan de actividades (#35)
    def _sellar_actividades(self):
        """Marcar una actividad como realizada ES el acto: lo firma quien lo hace.

        `realizada_por` y `realizada_el` son read_only y los pone el sistema al
        pasar la casilla de 0 a 1. Mientras sigue marcada se conserva lo sellado,
        no lo que alguien teclee por API; al desmarcarla se borra, porque la
        actividad vuelve a estar pendiente.
        """
        anterior = self.get_doc_before_save()
        previas = {f.name: f for f in (anterior.actividades if anterior else [])}
        for fila in self.actividades:
            antes = previas.get(fila.name)
            if not fila.realizada:
                fila.realizada_por = None
                fila.realizada_el = None
            elif antes and antes.realizada:
                fila.realizada_por = antes.realizada_por
                fila.realizada_el = antes.realizada_el
            else:
                fila.realizada_por = frappe.session.user
                fila.realizada_el = nowdate()

    def _sincronizar_tareas(self):
        """Una tarea por responsable con actividades pendientes.

        Vence en la próxima de sus actividades pendientes. Cuando las ha hecho
        todas, su tarea se cierra; si deja de tener actividades, se cancela. Al
        cerrar la auditoría no queda nada pendiente: lo que alguien no llegó a
        hacer se cancela, no se da por hecho.
        """
        cerrada = self.estado == "Cerrada"
        por_usuario = {}
        for fila in self.actividades:
            if fila.responsable:
                por_usuario.setdefault(fila.responsable, []).append(fila)

        pendientes = {}
        terminados = set()
        for usuario, filas in por_usuario.items():
            abiertas = sorted((f for f in filas if not f.realizada), key=lambda f: getdate(f.fecha))
            if not abiertas:
                terminados.add(usuario)
            elif not cerrada:
                pendientes[usuario] = (abiertas[0].fecha, self._descripcion_tarea(abiertas))

        tareas.sincronizar_por_responsable(self, pendientes, terminados)

    def _descripcion_tarea(self, abiertas):
        proxima = abiertas[0]
        return _("Auditoría {0} ({1}): {2} actividad(es) pendiente(s). Próxima, {3}: {4}").format(
            self.name,
            self.titulo,
            len(abiertas),
            formatdate(proxima.fecha),
            (proxima.actividad or "").strip()[:200],
        )

    # ------------------------------------------------------------ validaciones
    def _estado_anterior(self):
        anterior = None if self.is_new() else self.get_doc_before_save()
        return anterior.estado if anterior else None

    def _criterio_del_procedimiento(self):
        """Quien audita un procedimiento lo audita contra ese procedimiento: es su criterio (ISO 19011 §3.7).

        Sin esto, una auditoría programada en bloque nacía sin criterios y el auditor no podía iniciarla (1.28.0).
        """
        if self.criterios or not self.procedimiento or self.estado not in ("Planificada", "En ejecucion"):
            return
        proc = frappe.db.get_value("Procedimiento", self.procedimiento, ["codigo", "titulo", "version"], as_dict=True)
        if proc:
            version = _(", versión {0}").format(proc.version) if proc.version else ""
            self.append("criterios", {"tipo_criterio": "Documento controlado",
                                      "referencia": f"{proc.codigo} · {proc.titulo}"[:120] + version})

    def _validar_requisitos_por_estado(self):
        if self.estado == ANULADA:
            return
        nivel = ORDEN.get(self.estado, 0)

        # A partir de "En ejecucion": equipo auditor + criterios + independencia.
        if nivel >= 1:
            if not self.equipo:
                frappe.throw(
                    _("Defina el equipo auditor antes de iniciar la ejecución.")
                )
            if not self.criterios:
                frappe.throw(
                    _("Defina los criterios de auditoría antes de iniciar la ejecución.")
                )
            # Evidencia de independencia (cl. 9.2.2 e): al menos un miembro del
            # equipo debe ser independiente del área auditada.
            if not any(m.independiente_del_area for m in self.equipo):
                frappe.throw(
                    _("El equipo auditor debe tener al menos un miembro independiente "
                      "del área auditada (evidencia de independencia).")
                )
            # Competencia del equipo (ISO 19011 §7): solo al ENTRAR en ejecución, para no bloquear
            # una auditoría en curso si después vence una calificación.
            if self.estado == "En ejecucion" and self._estado_anterior() != "En ejecucion":
                faltan = competencias.sin_calificacion(self.equipo)
                if faltan:
                    frappe.throw(competencias.mensaje_sin_calificacion(faltan),
                                 title=_("Equipo auditor sin calificar"))
            if not self.fecha_inicio:
                self.fecha_inicio = nowdate()

        # A partir de "Ejecutada": queda registrada la fecha de fin.
        if nivel >= 2 and not self.fecha_fin:
            self.fecha_fin = nowdate()

        # A partir de "Informe emitido": debe existir el informe vinculado y ser
        # de esta misma auditoría (el informe consolida los hallazgos).
        if nivel >= ORDEN["Informe emitido"]:
            if not self.informe:
                frappe.throw(
                    _("Vincule el informe de auditoría antes de darlo por emitido.")
                )
            informe_auditoria = frappe.db.get_value(
                "Informe Auditoria", self.informe, "auditoria"
            )
            if informe_auditoria != self.name:
                frappe.throw(
                    _("El informe {0} no pertenece a esta auditoría.").format(self.informe)
                )

        # "Cerrada": no se cierra una auditoría sin informe emitido.
        if nivel >= ORDEN["Cerrada"] and not self.informe:
            frappe.throw(_("No se puede cerrar una auditoría sin informe emitido."))

        # ...ni con el informe sin aprobar (#37, ISO 19011 §6.5). Solo al PASAR a
        # «Cerrada»: una carga que ya aterriza cerrada no es un acto de nadie.
        if self.estado == "Cerrada":
            anterior = self.get_doc_before_save()
            if anterior and anterior.estado != "Cerrada" and not informe_aprobado(self.name):
                frappe.throw(
                    _("No se puede cerrar la auditoría: su informe todavía no está aprobado."),
                    title=_("Informe sin aprobar"),
                )

    def _validar_independencia_real(self):
        """Nadie audita su propio trabajo (ISO 9001 §9.2.2 c, ISO 19011 cl. 5.5.2).

        Hasta ahora la independencia era un Check que marcaba el propio
        interesado. Comprobado en el recorrido del 2026-08-23: el responsable
        de un proceso creó la auditoría a ESE proceso, se puso a sí mismo como
        auditor líder, marcó su propia casilla de «independiente del área» y el
        sistema le dejó iniciar la ejecución. La casilla es una declaración, no
        una comprobación.

        Aquí no se puede comprobar todo —el sistema no sabe a qué área pertenece
        cada persona—, pero sí el caso más claro y el único que tiene dato:
        quien figura como `responsable` del proceso auditado no puede estar en
        el equipo que lo audita. Lo que no se puede comprobar sigue siendo
        declarado; lo que sí, deja de serlo.

        Se comprueba en cada guardado, no solo al iniciar: si no, bastaría con
        añadirse al equipo después de arrancar.
        """
        if not self.proceso or not self.equipo:
            return

        responsable = frappe.db.get_value("Proceso", self.proceso, "responsable")
        if not responsable:
            return

        if any(m.usuario == responsable for m in self.equipo):
            frappe.throw(
                _("{0} es responsable del proceso auditado ({1}): no puede formar "
                  "parte del equipo que lo audita.").format(responsable, self.proceso),
                title=_("El equipo no es independiente"),
            )

    # ---------------------------------------- verificación, devolución y anulación
    def _validar_transicion(self):
        """Lo que exige cada paso nuevo del flujo (1.18.0). Solo al cambiar de estado."""
        antes = self._estado_anterior()
        if antes == self.estado:
            return
        if antes == "En ejecucion" and self.estado == "Ejecutada":
            self._validar_listas_completadas()
            self.motivo_devolucion = None
            for campo in PUNTOS_VERIFICACION:
                self.set(campo, 0)
        elif antes == "Ejecutada" and self.estado == "Verificada":
            self._validar_verificacion()
        elif antes == "Ejecutada" and self.estado == "En ejecucion":
            self._validar_devolucion()
        elif antes and self.estado == "Cerrada":
            self._validar_quien_cierra(antes)
        elif antes == "Informe emitido" and self.estado == "Ejecutada":
            self._retirar_informe()
        elif self.estado == ANULADA:
            self._validar_anulacion()

    def _validar_listas_completadas(self):
        abiertas = frappe.get_all(
            "Lista Verificacion",
            filters={"auditoria": self.name, "estado": ["!=", "Completada"]},
            pluck="name",
        )
        if abiertas:
            frappe.throw(
                _("Complete las listas de verificación antes de darla por ejecutada: {0}.").format(
                    ", ".join(abiertas)),
                title=_("Listas sin completar"),
            )

    def _validar_verificacion(self):
        faltan = [self.meta.get_label(c) for c in PUNTOS_VERIFICACION if not self.get(c)]
        if faltan:
            frappe.throw(
                _("Para verificarla revise y marque los {0} puntos de la verificación. Faltan: {1}.").format(
                    len(PUNTOS_VERIFICACION), "; ".join(faltan)),
                title=_("Verificación incompleta"),
            )
        self._exigir_ajeno(_("la verifica"))
        self.verificado_por = frappe.session.user
        self.fecha_verificacion = nowdate()

    def _validar_quien_cierra(self, antes):
        """La cierra quien no la auditó. Con el informe directo (1.28.0) también se cierra al confirmarlo su auditor, y
        quien la auditó y emite su informe la cierra sin verificación: queda escrito en el historial."""
        usuario = frappe.session.user
        if self.informe and frappe.db.get_value("Informe Auditoria", self.informe, "confirmado_por") == usuario:
            return
        if not auditoria_puntaje.informe_directo():
            if antes == "Ejecutada":
                frappe.throw(_("Verifíquela antes de cerrarla."), title=_("Auditoría sin verificar"))
            self._exigir_ajeno(_("la cierra"))
        elif antes == "Ejecutada":
            if usuario not in auditores_de(self.name):
                frappe.throw(_("La auditó otra persona: verifíquela antes de cerrarla."),
                             title=_("Auditoría sin verificar"))
            self.flags.sin_verificacion = True

    def _retirar_informe(self):
        """Reabrir deja sin efecto el informe que esperaba la confirmación: sus resultados pueden cambiar."""
        if self.informe and frappe.db.get_value("Informe Auditoria", self.informe, "estado") == POR_CONFIRMAR:
            frappe.db.set_value("Informe Auditoria", self.informe, {
                "estado": "Borrador", "observaciones_revision": _("La auditoría se reabrió antes de confirmarlo.")})

    def _exigir_ajeno(self, acto):
        """Verificar y cerrar lo hace quien no auditó: ni está en el equipo ni completó una de sus listas (sello del
        sistema: salir del equipo a última hora no lo borra). Por eso el flujo permite que lo haga quien PROGRAMÓ la
        auditoría: `allow_self_approval` solo mira quién creó el registro, y programar no es auditar (1.26.0)."""
        usuario = frappe.session.user
        if any(m.usuario == usuario for m in self.equipo) or frappe.db.exists(
                "Lista Verificacion", {"auditoria": self.name, "completada_por": usuario}):
            frappe.throw(_("Usted forma parte del equipo auditor o completó sus listas: {0} otra persona.").format(acto),
                         title=_("No puede revisar su propia auditoría"))

    def _validar_devolucion(self):
        if not (self.motivo_devolucion or "").strip():
            frappe.throw(_("Escriba el motivo de la devolución: el auditor necesita saber qué corregir."),
                         title=_("Falta el motivo"))
        self.devoluciones = (self.devoluciones or 0) + 1
        self.verificado_por = None
        self.fecha_verificacion = None
        for campo in PUNTOS_VERIFICACION:
            self.set(campo, 0)
        self.flags.devuelta = True

    def _reabrir_listas(self):
        """La devolución reabre las listas con puntos devueltos; si no se marcó ninguno, todas."""
        listas = frappe.get_all("Lista Verificacion", filters={"auditoria": self.name}, pluck="name")
        con_devueltos = set(frappe.get_all(
            "Item Verificacion",
            filters={"parenttype": "Lista Verificacion", "parent": ["in", listas or [""]], "devuelto": 1},
            pluck="parent",
        ))
        for nombre in listas:
            if con_devueltos and nombre not in con_devueltos:
                continue
            lista = frappe.get_doc("Lista Verificacion", nombre)
            if lista.estado == "Completada":
                lista.estado = "En ejecucion"
                lista.save(ignore_permissions=True)
        self.add_comment("Comment", _("Devuelta al auditor: {0}").format(self.motivo_devolucion))

    def _validar_anulacion(self):
        if not (self.motivo_anulacion or "").strip():
            frappe.throw(_("Escriba el motivo de la anulación."), title=_("Falta el motivo"))
        self.anulada_por = frappe.session.user
        self.fecha_anulacion = nowdate()

    # ---------------------------------------------------------- auditor e independencia
    def _validar_auditor_obligatorio(self):
        """La auditoría de un programa aprobado tiene auditor (acta de la DPGC, 15-dic)."""
        if self.estado == ANULADA or self.equipo or not self.programa_auditoria:
            return
        estado_programa = frappe.db.get_value("Programa Auditoria", self.programa_auditoria, "estado")
        if estado_programa in PROGRAMA_EN_MARCHA:
            frappe.throw(
                _("El programa {0} ya está aprobado: asigne el auditor en «Equipo auditor».").format(
                    self.programa_auditoria),
                title=_("Falta el auditor"),
            )

    def _unidad_auditada(self):
        """La escuela (o unidad) del ámbito auditado: la del programa-sede o la unidad orgánica."""
        if self.programa_sede:
            escuela = frappe.db.get_value("Programa Sede", self.programa_sede, "escuela")
            if escuela:
                return escuela
        return self.unidad_organica

    def _validar_independencia_escuela(self):
        """Nadie audita la escuela o unidad a la que pertenece (ISO 19011 §5.5.2; RN-25 de la DPGC).

        La pertenencia es el campo «Unidad a la que pertenece» de cada usuario (`sgc_unidad_organica`).
        Pertenecer a la unidad auditada o a una que cuelga de ella cuenta igual. Si el usuario no lo
        tiene, no hay dato que comprobar: sigue valiendo lo declarado en «Independiente del área».
        """
        if self.estado == ANULADA or not self.equipo:
            return
        unidad = self._unidad_auditada()
        if not unidad:
            return
        rango = frappe.db.get_value("Unidad Organica", unidad, ["lft", "rgt"], as_dict=True)
        if not rango:
            return
        for miembro in self.equipo:
            propia = frappe.db.get_value("User", miembro.usuario, "sgc_unidad_organica") if miembro.usuario else None
            if not propia:
                continue
            suya = frappe.db.get_value("Unidad Organica", propia, ["lft", "rgt"], as_dict=True)
            if suya and rango.lft <= suya.lft and suya.rgt <= rango.rgt:
                frappe.throw(
                    _("{0} pertenece a {1}, que es la unidad auditada: no puede auditarla.").format(
                        miembro.usuario, propia),
                    title=_("El equipo no es independiente"),
                )

    @frappe.whitelist()
    def reasignar_auditor(self, actual, nuevo, motivo):
        """Cambia un auditor por otro (DPGC). Queda en el historial con su motivo."""
        if not set(frappe.get_roles()) & set(ROLES_COORDINACION):
            frappe.throw(_("Reasignar auditores es de la DPGC."), frappe.PermissionError)
        if self.estado not in ("Planificada", "En ejecucion"):
            frappe.throw(_("Solo se reasigna una auditoría planificada o en ejecución."))
        if not (motivo or "").strip():
            frappe.throw(_("Escriba el motivo de la reasignación."), title=_("Falta el motivo"))
        if not frappe.db.exists("User", nuevo):
            frappe.throw(_("El usuario {0} no existe.").format(nuevo))
        filas = [m for m in self.equipo if m.usuario == actual]
        if not filas:
            frappe.throw(_("{0} no está en el equipo auditor.").format(actual))
        for fila in filas:
            fila.usuario = nuevo
        self.save()
        for lista in frappe.get_all("Lista Verificacion",
                                    filters={"auditoria": self.name, "auditor": actual}, pluck="name"):
            frappe.db.set_value("Lista Verificacion", lista, "auditor", nuevo)
        self.add_comment("Comment", _("Auditor reasignado: {0} → {1}. Motivo: {2}").format(actual, nuevo, motivo))
        return self.name

    # ------------------------------------------------- lista desde la ficha del procedimiento
    def _ambito(self):
        if self.programa_sede:
            return "Programa"
        if self.unidad_organica and frappe.db.get_value("Unidad Organica", self.unidad_organica, "tipo") == "Sede":
            return "Sede"
        return "Institucional"

    @frappe.whitelist()
    def generar_lista_desde_procedimiento(self):
        """Crea la lista de verificación con los registros e indicadores de la ficha del procedimiento.

        Toma los registros del nivel de aplicación de esta auditoría (programa, sede o institucional) y
        los indicadores del mismo nivel, con la versión de la ficha. La lista queda congelada al iniciar.
        """
        self.check_permission("write")
        return crear_lista_desde_ficha(self)



def puntos_de_ficha(proc, ambito):
    """Los registros e indicadores de la ficha de un procedimiento que tocan a ese ámbito, como puntos de lista."""
    items = []
    for r in proc.registros:
        if (r.nivel_aplicacion or "Programa") != ambito:
            continue
        pregunta = f"{r.codigo} · {r.registro}"
        if r.responsable:
            pregunta += f" (responsable: {r.responsable})"
        pregunta += ". " + _("¿Existe el registro y cumple lo que establece el procedimiento?")
        items.append({"tipo": auditoria_puntaje.REGISTRO, "codigo": r.codigo, "pregunta": pregunta,
                      "evidencia_obligatoria": r.evidencia_obligatoria, "sensible": r.sensible})
    for i in proc.indicadores:
        if (i.nivel_aplicacion or "Programa") != ambito:
            continue
        nombre = frappe.db.get_value("Indicador", i.indicador, "nombre")
        meta = f"{i.sentido.lower()} {frappe.format(i.valor_meta, {'fieldtype': 'Float'})}{(' ' + i.unidad) if i.unidad else ''}"
        items.append({"tipo": auditoria_puntaje.INDICADOR, "codigo": i.indicador,
                      "pregunta": _("{0}: ¿alcanza la meta ({1})?").format(nombre or i.indicador, meta),
                      "indicador": i.indicador, "sentido": i.sentido, "valor_meta": i.valor_meta,
                      "calculo": i.calculo or auditoria_puntaje.VALOR_DIRECTO,
                      "variable_1": i.variable_1, "variable_2": i.variable_2})
    return items


def acotar(puntos, alcance):
    """`auditoria_alcance.aplicar` con el error dicho a quien programa."""
    try:
        return auditoria_alcance.aplicar(puntos, alcance)
    except auditoria_alcance.AlcanceInvalido as e:
        frappe.throw(_(str(e)), title=_("Qué se evalúa"))


def anotar_alcance(auditoria, total, fuera, metas):
    """Deja en el historial de la auditoría qué se dejó fuera y qué metas cambian solo en ella."""
    texto = auditoria_alcance.resumen(total, fuera, metas)
    if texto:
        frappe.get_doc("Auditoria", auditoria).add_comment("Comment", texto)


def crear_lista_desde_ficha(aud, alcance=None):
    """La lista de verificación de una auditoría desde la ficha de su procedimiento (sin comprobar permisos).

    `alcance` (1.28.0) deja fuera puntos o cambia su exigencia o su meta solo en esta auditoría."""
    if not aud.procedimiento:
        frappe.throw(_("Indique el procedimiento que se audita."), title=_("Falta el procedimiento"))
    if aud.estado != "Planificada":
        frappe.throw(_("La lista se genera antes de iniciar la auditoría: después queda congelada."))
    proc = frappe.get_doc("Procedimiento", aud.procedimiento)
    if proc.estado != "Publicado":
        frappe.throw(_("La ficha del procedimiento {0} no está publicada ({1}): se audita la versión "
                       "vigente.").format(proc.name, proc.estado), title=_("Ficha sin publicar"))
    ya = frappe.db.exists("Lista Verificacion", {"auditoria": aud.name, "procedimiento": proc.name})
    if ya:
        frappe.throw(_("Esta auditoría ya tiene la lista {0} de ese procedimiento.").format(ya))

    ambito = aud._ambito()
    puntos = puntos_de_ficha(proc, ambito)
    if not puntos:
        frappe.throw(_("La ficha de {0} no tiene registros de nivel «{1}» ni indicadores.").format(
            proc.name, ambito), title=_("Ficha vacía para este ámbito"))
    items, fuera, metas = acotar(puntos, alcance)
    for n, item in enumerate(items, 1):
        item["orden"] = n

    auditor = next((m.usuario for m in aud.equipo if m.rol == "Auditor lider"), None) or (
        aud.equipo[0].usuario if aud.equipo else None)
    lista = frappe.get_doc({
        "doctype": "Lista Verificacion",
        "titulo": f"{proc.codigo} · {proc.titulo}"[:140],
        "auditoria": aud.name,
        "estado": "Borrador",
        "proceso": aud.proceso or proc.proceso,
        "unidad_organica": aud.unidad_organica,
        "auditor": auditor,
        "procedimiento": proc.name,
        "version_procedimiento": proc.version or "1",
        "items": items,
    }).insert()
    anotar_alcance(aud.name, len(puntos), fuera, metas)
    return lista.name

# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Lista de verificación de auditoría — ISO 19011:2018 §6.3.4 (#32).

Es el documento de trabajo del auditor: recorre los puntos, marca cada uno como
conforme, no conforme, observación o no aplica, y anota la evidencia que vio.
De ahí salen los hallazgos. Hasta #32 ese trabajo ocurría fuera del sistema y
solo entraba el resultado.

Dos usos del mismo DocType:

- **Plantilla**: una lista SIN auditoría. Guarda las preguntas que se repiten
  cada año y siempre está en Borrador.
- **Lista aplicada**: una lista CON auditoría. Se crea desde una plantilla (o
  desde la lista de un año anterior) con `usar_en_auditoria`, que copia los
  puntos y deja los resultados vacíos.

Reglas:

1. Completar exige al menos un punto y que todos tengan resultado; si falta
   alguno, se dice cuántos.
2. Quién la completó y cuándo lo sella el sistema al entrar en «Completada».
3. Una lista de una auditoría cerrada no admite cambios: la auditoría ya
   concluyó y su expediente no se reescribe.
4. `generar_hallazgos` crea un `Hallazgo Auditoria` por cada punto «No
   conforme», «Conforme parcialmente» u «Observación», una sola vez por punto
   (`Item Verificacion.hallazgo`).
5. Desde la 1.17.0 la lista lleva su puntaje (`sgc.auditoria_puntaje`): puntos,
   puntos posibles y cumplimiento, calculados en cada guardado. Completarla exige
   una nota en cada punto parcial, no conforme o no aplica (1.18.0): es lo que
   sustenta la nota o la exclusión.

Desde la 1.18.0 (acta de la DPGC del 15-dic):

6. La lista puede generarse desde la ficha de un procedimiento
   (`Auditoria.generar_lista_desde_procedimiento`): puntos de tipo Registro e
   Indicador con la versión de la ficha. Los indicadores no suman al puntaje: su
   resultado sale de comparar el valor obtenido con la meta, y la lista dice
   cuántos están en meta. Si el procedimiento tiene plantilla propia (`plantilla_de`,
   1.24.0), «Programar auditorías» usa la plantilla: es el instrumento con el que audita
   la institución.
7. Congelado: desde que la auditoría está en ejecución, los puntos (qué se
   verifica, de dónde sale, su meta) no cambian ni se añaden o quitan; solo se
   anotan resultados.
8. Devolución: los puntos que la DPGC marca como devueltos son los únicos que se
   pueden corregir; al completarla de nuevo, la marca se limpia.
9. Un punto con «evidencia obligatoria» que se da por cumplido exige la evidencia
   registrada.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate

from sgc import auditoria_puntaje

AUDITORIA_CERRADA = "Cerrada"
AUDITORIA_ANULADA = "Anulada"
# Estados de la auditoría en los que la lista ya está congelada.
AUDITORIA_SIN_CONGELAR = ("Planificada", None, "")

# Lo que define un punto: congelado desde que la auditoría se ejecuta.
CAMPOS_ESTRUCTURA = ("tipo", "codigo", "pregunta", "criterio", "documento_controlado",
                     "evidencia_obligatoria", "sensible", "indicador", "sentido", "valor_meta",
                     "calculo", "variable_1", "variable_2")
# Lo que el auditor anota: lo único que se corrige en un punto devuelto.
CAMPOS_TRABAJO = ("resultado", "valor_obtenido", "valor_v1", "valor_v2", "evidencia_vista", "evidencia",
                  "notas")

# Resultado del punto -> tipo del hallazgo generado. «No conforme» nace como no
# conformidad MENOR: la gravedad la decide el auditor al completar el hallazgo,
# no la lista, que solo sabe que el punto no se cumple.
# Un punto que se cumple solo en parte deja una observación, como en la práctica de
# la DPGC piloto (no cumple → no conformidad, parcial → observación).
RESULTADO_A_TIPO = {
    "No conforme": "No conformidad menor",
    "Conforme parcialmente": "Observacion",
    "Observacion": "Observacion",
}


def plantilla_de(procedimiento):
    """La plantilla con la que se audita un procedimiento (1.24.0), o None si se audita con su ficha.

    Es la lista sin auditoría que declara ese procedimiento; si hay varias, la última creada.
    """
    return frappe.db.get_value("Lista Verificacion", {"auditoria": ["is", "not set"], "procedimiento": procedimiento},
                               "name", order_by="creation desc")


class ListaVerificacion(Document):
    def validate(self):
        self._completar_cabecera()
        self._validar_auditoria_abierta()
        self._validar_plantilla()
        self._validar_items()
        self._validar_congelada()
        self._validar_devueltos()
        self._resultado_de_indicadores()
        self._calcular_puntaje()
        self._sellar_cierre()
        self._validar_cierre()

    def on_trash(self):
        self._validar_auditoria_abierta()

    # ---------------------------------------------------------------- helpers
    def _estado_anterior(self):
        anterior = self.get_doc_before_save()
        return anterior.estado if anterior else None

    def _es_plantilla(self):
        return not self.auditoria

    # ------------------------------------------------------------ validaciones
    def _completar_cabecera(self):
        if not self.auditor and self.is_new():
            self.auditor = frappe.session.user
        if self.estado == "En ejecucion" and not self.fecha_aplicacion:
            self.fecha_aplicacion = nowdate()
        # Lo que la lista no declara lo toma de su auditoría: es el mismo ámbito,
        # y así los hallazgos que genere nacen con proceso y unidad.
        if self.auditoria and not (self.proceso and self.unidad_organica):
            datos = frappe.db.get_value(
                "Auditoria", self.auditoria, ["proceso", "unidad_organica"], as_dict=True
            ) or {}
            self.proceso = self.proceso or datos.get("proceso")
            self.unidad_organica = self.unidad_organica or datos.get("unidad_organica")

    def _estado_auditoria(self):
        return frappe.db.get_value("Auditoria", self.auditoria, "estado") if self.auditoria else None

    def _validar_auditoria_abierta(self):
        if not self.auditoria:
            return
        estado = self._estado_auditoria()
        if estado in (AUDITORIA_CERRADA, AUDITORIA_ANULADA):
            frappe.throw(
                _("La auditoría {0} está {1}: su lista de verificación ya no admite "
                  "cambios.").format(self.auditoria, _("cerrada") if estado == AUDITORIA_CERRADA else _("anulada")),
                title=_("Auditoría cerrada"),
            )

    def _validar_plantilla(self):
        if self._es_plantilla() and self.estado != "Borrador":
            frappe.throw(
                _("Una lista sin auditoría es una plantilla y se queda en Borrador. "
                  "Para aplicarla, úsela en una auditoría."),
                title=_("Plantilla"),
            )

    def _validar_items(self):
        for item in self.items:
            if not (item.pregunta or "").strip():
                frappe.throw(
                    _("El punto {0} no tiene qué verificar: escriba la pregunta.").format(item.idx),
                    title=_("Punto sin pregunta"),
                )
            if not item.orden:
                item.orden = item.idx
            if not item.tipo:
                item.tipo = auditoria_puntaje.PREGUNTA

    def _validar_congelada(self):
        """Desde que la auditoría está en ejecución, qué se verifica ya no cambia (1.18.0)."""
        if self.is_new() or self._es_plantilla() or self._estado_auditoria() in AUDITORIA_SIN_CONGELAR:
            return
        anterior = self.get_doc_before_save()
        if not anterior:
            return
        antes = {f.name: f for f in anterior.items}
        ahora = {f.name: f for f in self.items}
        if set(antes) != set(ahora):
            frappe.throw(
                _("La auditoría ya está en ejecución: no se pueden añadir ni quitar puntos de su lista. "
                  "Lo que se verifica quedó fijado al iniciarla."),
                title=_("Lista congelada"),
            )
        for nombre, item in ahora.items():
            cambiado = [c for c in CAMPOS_ESTRUCTURA if (item.get(c) or "") != (antes[nombre].get(c) or "")]
            if cambiado:
                frappe.throw(
                    _("El punto {0} quedó fijado al iniciar la auditoría: no se puede cambiar {1}. "
                      "Solo se anotan resultados.").format(item.idx, ", ".join(cambiado)),
                    title=_("Lista congelada"),
                )

    def _validar_devueltos(self):
        """Si la DPGC devolvió puntos, solo esos se corrigen (1.18.0)."""
        anterior = None if self.is_new() else self.get_doc_before_save()
        if not anterior or not any(i.devuelto for i in anterior.items):
            return
        if self._estado_auditoria() != "En ejecucion":
            # Mientras la DPGC verifica (auditoría «Ejecutada») marca los puntos a devolver; la
            # restricción es para la corrección del auditor, con la auditoría de vuelta en ejecución.
            return
        antes = {f.name: f for f in anterior.items}
        for item in self.items:
            previo = antes.get(item.name)
            if not previo or previo.devuelto:
                continue
            if any((item.get(c) or "") != (previo.get(c) or "") for c in CAMPOS_TRABAJO):
                frappe.throw(
                    _("El punto {0} no fue devuelto: en esta corrección solo se cambian los puntos "
                      "marcados como devueltos.").format(item.idx),
                    title=_("Punto no devuelto"),
                )

    def _resultado_de_indicadores(self):
        """El resultado de un indicador sale de su valor frente a la meta.

        Un campo numérico vacío vale 0 en Frappe, así que un indicador solo se calcula si el
        auditor anotó un valor distinto de 0 o ya le dio un resultado (para un 0 real basta con
        marcar cualquier resultado: se recalcula con el valor). «No aplica» se respeta.
        """
        for item in self.items:
            if item.tipo != auditoria_puntaje.INDICADOR or item.resultado == auditoria_puntaje.NO_APLICA:
                continue
            # 1.19.0: «Porcentaje (V1/V2)» se calcula de V1 y V2, como la ficha. Sin V2 (0) no hay dato: el
            # resultado lo pone el auditor (p. ej. «No aplica» con su nota).
            if item.calculo == auditoria_puntaje.COCIENTE:
                valor = auditoria_puntaje.valor_de_cociente(item.calculo, item.valor_v1, item.valor_v2)
                if valor is not None:
                    item.valor_obtenido = valor
                    item.resultado = auditoria_puntaje.resultado_de_indicador(valor, item.valor_meta, item.sentido)
                continue
            if not item.valor_obtenido and not item.resultado:
                continue
            item.resultado = auditoria_puntaje.resultado_de_indicador(
                item.valor_obtenido or 0, item.valor_meta, item.sentido)

    def _calcular_puntaje(self):
        puntos, posibles = auditoria_puntaje.puntaje(
            item.resultado for item in self.items if item.tipo != auditoria_puntaje.INDICADOR)
        self.puntos = puntos
        self.puntos_posibles = posibles
        self.cumplimiento = auditoria_puntaje.cumplimiento(puntos, posibles) or 0
        con_dato, en_meta = auditoria_puntaje.indicadores((i.tipo, i.resultado) for i in self.items)
        self.indicadores_con_dato = con_dato
        self.indicadores_en_meta = en_meta
        self.cumplimiento_indicadores = auditoria_puntaje.cumplimiento(en_meta, con_dato) or 0

    def _sellar_cierre(self):
        """Completar la lista ES el acto: lo firma quien lo ejecuta."""
        if self.estado == "Completada" and self._estado_anterior() != "Completada":
            self.completada_por = frappe.session.user
            self.fecha_completada = nowdate()
            # Corregido lo devuelto, la marca ya no tiene objeto.
            for item in self.items:
                item.devuelto = 0
        elif self.estado != "Completada":
            self.completada_por = None
            self.fecha_completada = None

    def _validar_cierre(self):
        if self.estado != "Completada":
            return
        if not self.items:
            frappe.throw(_("Una lista sin puntos no se puede completar."), title=_("Lista vacía"))
        faltan = [item.idx for item in self.items if not item.resultado]
        if faltan:
            frappe.throw(
                _("Faltan {0} punto(s) sin resultado (filas {1}). Marque cada uno como "
                  "conforme, conforme parcialmente, no conforme, observación o no aplica.").format(
                    len(faltan), ", ".join(str(n) for n in faltan)),
                title=_("Lista incompleta"),
            )
        minimo = auditoria_puntaje.nota_minima()
        sin_nota = [
            item.idx for item in self.items
            if item.resultado in auditoria_puntaje.EXIGEN_NOTA and len((item.notas or "").strip()) < max(minimo, 1)
        ]
        if sin_nota:
            frappe.throw(
                _("Escriba en «Notas» por qué en {0} punto(s) parcial(es), no conforme(s) o que no "
                  "aplican (filas {1}){2}.").format(
                    len(sin_nota), ", ".join(str(n) for n in sin_nota),
                    _(": al menos {0} caracteres").format(minimo) if minimo > 1 else ""),
                title=_("Falta la nota del auditor"),
            )
        sin_evidencia = [
            item.idx for item in self.items
            if item.evidencia_obligatoria and item.resultado in auditoria_puntaje.AFIRMAN and not item.evidencia
        ]
        if sin_evidencia:
            frappe.throw(
                _("{0} punto(s) exigen la evidencia registrada para darse por cumplidos (filas {1}). "
                  "Enlace la evidencia en «Evidencia registrada».").format(
                    len(sin_evidencia), ", ".join(str(n) for n in sin_evidencia)),
                title=_("Falta la evidencia"),
            )

    # ------------------------------------------------------------- plantillas
    @frappe.whitelist()
    def usar_en_auditoria(self, auditoria, alcance=None):
        """Crea una lista para `auditoria` con los puntos de esta, sin resultados.

        Sirve tanto desde una plantilla como desde la lista de otra auditoría: lo
        que se reutiliza son las preguntas, nunca lo que se encontró. `alcance`
        (1.28.0) deja fuera puntos o cambia su exigencia o su meta solo en la nueva.
        """
        from sgc.sgc_auditoria.doctype.auditoria.auditoria import acotar, anotar_alcance

        if not frappe.db.exists("Auditoria", auditoria):
            frappe.throw(_("La auditoría {0} no existe.").format(auditoria))
        alcance = frappe.parse_json(alcance) if isinstance(alcance, str) else alcance
        puntos = self.estructura()
        items, fuera, metas = acotar(puntos, alcance) if puntos else ([], [], [])

        datos = frappe.db.get_value("Auditoria", auditoria, ["proceso", "unidad_organica"], as_dict=True)
        # La lista es de quien audita, no de quien la prepara (1.24.0): el líder del equipo, si ya hay equipo.
        equipo = frappe.get_all("Equipo Auditoria", filters={"parenttype": "Auditoria", "parent": auditoria},
                                fields=["usuario", "rol"], order_by="idx asc", limit=0)
        auditor = next((m.usuario for m in equipo if m.rol == "Auditor lider"), None) or (
            equipo[0].usuario if equipo else None)
        nueva = frappe.get_doc({
            "doctype": self.doctype,
            "titulo": self.titulo,
            "auditoria": auditoria,
            "estado": "Borrador",
            "proceso": self.proceso or datos.proceso,
            "unidad_organica": self.unidad_organica or datos.unidad_organica,
            "auditor": auditor,
            "plantilla_origen": self.name,
            "procedimiento": self.procedimiento,
            "version_procedimiento": self.version_procedimiento,
            "items": items,
        })
        nueva.insert()
        anotar_alcance(auditoria, len(puntos), fuera, metas)
        return nueva.name

    def estructura(self):
        """Los puntos de la lista sin sus resultados: lo que se copia al reutilizarla."""
        return [{"orden": item.orden, **{c: item.get(c) for c in CAMPOS_ESTRUCTURA}} for item in self.items]

    # --------------------------------------------------------------- hallazgos
    @frappe.whitelist()
    def generar_hallazgos(self):
        """Crea un Hallazgo Auditoria por cada punto No conforme, parcial u Observación.

        Idempotente por punto: el que ya tiene hallazgo no genera otro, y se
        informa cuántos se saltaron. Los hallazgos se crean con los permisos de
        quien pulsa (levantar hallazgos es del auditor) y nacen para completarse:
        la descripción parte de la pregunta y de la evidencia vista.

        Devuelve {"creados": [...], "ya_existian": n}.
        """
        if self._es_plantilla():
            frappe.throw(_("Una plantilla no tiene auditoría: no puede generar hallazgos."))
        self._validar_auditoria_abierta()
        self.check_permission("write")

        auditoria = frappe.db.get_value(
            "Auditoria", self.auditoria, ["proceso", "unidad_organica"], as_dict=True
        )
        creados, ya_existian = [], 0
        for item in self.items:
            tipo = RESULTADO_A_TIPO.get(item.resultado)
            if not tipo:
                continue
            if item.hallazgo and frappe.db.exists("Hallazgo Auditoria", item.hallazgo):
                ya_existian += 1
                continue

            descripcion = item.pregunta
            if (item.notas or "").strip():
                descripcion += "\n\n" + _("Nota del auditor: {0}").format(item.notas)
            if (item.evidencia_vista or "").strip():
                descripcion += "\n\n" + _("Evidencia vista: {0}").format(item.evidencia_vista)
            hallazgo = frappe.get_doc({
                "doctype": "Hallazgo Auditoria",
                "auditoria": self.auditoria,
                "tipo": tipo,
                "criterio_incumplido": item.criterio,
                "descripcion": descripcion,
                "proceso": self.proceso or auditoria.proceso,
                "unidad_organica": self.unidad_organica or auditoria.unidad_organica,
                "evidencia": [{"evidencia": item.evidencia}] if item.evidencia else [],
            }).insert()
            item.hallazgo = hallazgo.name
            creados.append(hallazgo.name)

        if creados:
            self.save()

        if creados or ya_existian:
            frappe.msgprint(
                _("Hallazgos creados: {0}. Ya generados antes: {1}.").format(len(creados), ya_existian),
                alert=True,
            )
        return {"creados": creados, "ya_existian": ya_existian}

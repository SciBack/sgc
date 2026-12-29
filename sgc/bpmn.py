# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt

"""Exporta un workflow del sistema a BPMN 2.0 (OMG).

Por qué existe: el área de calidad trabaja con BPMN, que es la notación de la
gestión por procesos, y el motor de workflow del framework habla otro idioma
(estados, acciones, roles). Este módulo traduce de aquel a este.

**Traduce, no reimplementa.** La fuente de verdad sigue siendo la definición del
workflow en `sgc/fixtures/workflow.json`; el BPMN es una vista derivada. Si el
diagrama y el código discrepan, el que está mal es el diagrama, y se arregla
regenerándolo.

Cómo se corresponden los dos modelos:

    proceso               -> bpmn:documentation (de qué norma nace, si consta)
    estado                -> bpmn:userTask   (el documento espera a que alguien actúe)
    estado inicial        -> bpmn:startEvent + el userTask correspondiente
    estado sin salidas    -> el userTask + bpmn:endEvent
    transición            -> bpmn:sequenceFlow, con la acción como nombre
    estado con N salidas  -> bpmn:exclusiveGateway, porque son excluyentes entre sí
    rol que edita         -> bpmn:lane (el carril donde vive la tarea)

Lo que NO es estándar (qué rol ejecuta cada transición y si permite
autoaprobación) viaja en `extensionElements`, que es el mecanismo que BPMN
prevé para esto. **Ojo:** algunas herramientas de terceros descartan las
extensiones ajenas al guardar. Antes de confiar en un ida y vuelta, hay que
comprobar que sobreviven.

Límite conocido y deliberado: BPMN es más expresivo que el motor de workflow del
framework. Todo workflow se puede dibujar en BPMN, pero no todo BPMN se puede
ejecutar aquí (gateways paralelos, temporizadores, subprocesos). La traducción
inversa tiene que rechazar lo que no sea representable en vez de ignorarlo.
"""

import textwrap
import unicodedata
from itertools import pairwise
from xml.sax.saxutils import escape, quoteattr

NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
    "sgc": "https://sciback.com/schema/sgc/1.0",
}

# Geometría del lienzo. Son números elegidos para que el resultado sea legible al
# abrirlo, no una maqueta: cualquier modelador permite recolocar después.
ANCHO_TAREA, ALTO_TAREA = 120, 80
LADO_EVENTO, LADO_GATEWAY = 36, 50
PASO_X = 200          # separación entre columnas
ALTO_CARRIL = 160
X_ORIGEN, Y_ORIGEN = 200, 80
ALTO_DESTINO = 60      # pool caja negra: banda estrecha, sin interior
ANCHO_ETIQUETA = 30   # margen izquierdo del pool para el nombre vertical


# ===========================================================================
# Transiciones que el sistema hace SOLO, fuera del motor de workflow.
#
# El motor bloquea, a nivel de máquina de estados, cualquier transición que no
# esté en su grafo. Por eso estos cambios se escriben directo a la base de datos:
# son estados que pone el sistema, nunca una persona. Y por eso NO aparecen en la
# definición del workflow y hay que declararlos aquí.
#
# Sin esto, un diagrama afirma que el proceso solo avanza cuando alguien actúa, y
# es falso: una evidencia caduca sola. Es justo lo que un auditor pregunta.
#
# `disparador`: "timer" (pasa el tiempo) o "mensaje" (lo provoca otro documento).
# `origen` apunta al código que la ejecuta: si se mueve, el test lo detecta.
# ===========================================================================
TRANSICIONES_AUTOMATICAS = [
    {
        "document_type": "Evidencia",
        "desde": ("Pendiente", "Valida"),
        "hasta": "Vencida",
        "disparador": "timer",
        "etiqueta": "Vence la vigencia",
        "origen": "sgc.tasks.marcar_evidencias_vencidas",
    },
    {
        "document_type": "Documento Controlado",
        "desde": ("Publicado",),
        "hasta": "Obsoleto",
        "disparador": "mensaje",
        "etiqueta": "Otro documento lo reemplaza",
        "origen": "sgc.sgc_documental.doctype.documento_controlado.documento_controlado"
                  ".DocumentoControlado._obsoletar_reemplazado",
    },
]

# Lo que el sistema hace al ENTRAR en un estado, sin cambiar de estado.
#
# `TRANSICIONES_AUTOMATICAS` no sirve para esto: aquella va de un estado a otro,
# y aquí el documento se queda donde está — lo que cambia es OTRA cosa (se crean
# documentos, se publican valores). Sin dibujarlo, el diagrama del 04 terminaba
# en «Cerrada» y no contaba lo más importante que pasa ahí: que al cerrar, los
# resultados de la encuesta se convierten en valores de indicador que alimentan
# la acreditación. Quien lea el proceso tiene que ver ese salto.
#
# Se dibuja como `serviceTask` INTERPUESTA entre la acción y el estado: el
# efecto ocurre al cerrar, antes de que el proceso termine, y así se lee.
EFECTOS_AL_ENTRAR = [
    {
        "document_type": "Autoevaluacion",
        "estado": "Cerrada",
        "etiqueta": "Congelar marco y registrar vigencia",
        "origen": "sgc.sgc_acreditacion.doctype.autoevaluacion.autoevaluacion.Autoevaluacion.before_submit",
    },
    {
        "document_type": "Aplicacion Instrumento",
        "estado": "Cerrada",
        "etiqueta": "Publicar valores de indicador",
        "origen": "sgc.sgc_gobierno.doctype.resultado_instrumento.resultado_instrumento"
                  ".publicar_valores_indicador",
    },
]

# Controles del controlador, no nuevas acciones de workflow. Son anotaciones
# visibles fuera de los carriles: un guardado ordinario no se convierte en una
# transición humana. El origen completo se conserva en documentation del XML.
CONTROLES_OPERATIVOS = {
    "Evidencia": [
        ("Validar (desde Pendiente o Subsanada): requiere al menos una Trazabilidad "
         "hacia un elemento del marco o proceso. Sin vínculo se rechaza el guardado.",
         "sgc.sgc_acreditacion.doctype.evidencia.evidencia.Evidencia._validar_trazabilidad_si_valida"),
    ],
    "Autoevaluacion": [
        ("Al guardar una valoración de criterio: sincronizar sus evidencias con Trazabilidad. "
         "Es aditivo: quitar una evidencia del selector no borra el vínculo creado.",
         "sgc.sgc_acreditacion.doctype.valoracion_criterio.valoracion_criterio.ValoracionCriterio._sincronizar_trazabilidad"),
        ("Al guardar una valoración de criterio: recalcular el nivel propuesto del estándar. "
         "El nivel oficial requiere confirmación humana.",
         "sgc.sgc_acreditacion.doctype.valoracion_criterio.valoracion_criterio.ValoracionCriterio.on_update"),
        ("Autoevaluación enviada (docstatus=1): se rechaza crear o editar valoraciones de criterio, "
         "antes de sincronizar sus evidencias.",
         "sgc.sgc_acreditacion.doctype.valoracion_criterio.valoracion_criterio.ValoracionCriterio.validate"),
        ("Cerrar: exige todos los estándares confirmados. El mismo submit congela el marco y "
         "registra la vigencia; si faltan confirmaciones, no se persiste el cierre.",
         "sgc.sgc_acreditacion.doctype.autoevaluacion.autoevaluacion.Autoevaluacion.before_submit"),
    ],
    "No Conformidad": [
        ("Analizar causa: requiere responsable. Tratar: exige análisis de causa redactado cuando "
         "corresponde; una NC mayor siempre lo requiere. Controles acumulativos en cada guardado.",
         "sgc.sgc_nucleo.doctype.no_conformidad.no_conformidad.NoConformidad.validate"),
        ("Enviar a verificación: exige fecha de compromiso y plan de mejora o corrección inmediata. "
         "Ambos cierres requieren evidencia. Estos requisitos se mantienen en etapas posteriores.",
         "sgc.sgc_nucleo.doctype.no_conformidad.no_conformidad.NoConformidad.validate"),
    ],
    "Accion Mejora": [
        ("Al guardar: Planificada fija avance 0; Ejecutada y Verificada eficaz, 100. "
         "Al cambiar a otro estado, un avance heredado de 100 se reinicia a 0; "
         "un avance manual menor se conserva.",
         "sgc.sgc_nucleo.doctype.accion_mejora.accion_mejora.AccionMejora._fijar_avance"),
        ("Al guardar o borrar una acción: recalcular avance y semáforo del plan vinculado. "
         "Al borrar, excluir esta acción del cálculo. No depende solo de cambiar de estado.",
         "sgc.sgc_nucleo.doctype.accion_mejora.accion_mejora.AccionMejora._recalcular_plan"),
    ],
}

# Lo que un proceso le manda a OTRO proceso.
#
# Cada fichero dibuja un proceso aislado, y eso deja fuera lo que más cuesta
# reconstruir a quien audita: que un riesgo materializado se convierte en una no
# conformidad, o que un hallazgo de auditoría escala a esa misma cadena. Verlo
# exigía leer el código, porque ningún diagrama lo decía.
#
# BPMN lo resuelve con un participante «caja negra» —un pool sin proceso dentro,
# que representa al otro sin pretender describirlo— y un `messageFlow` hacia él.
# Es la construcción estándar para esto y cualquier modelador la abre.
#
# Regla de admisión, como con la documentación normativa: solo entra lo que
# ocurre DE VERDAD en el código, con la función que lo hace anotada al lado. Un
# salto que solo está en la cabeza de alguien no se dibuja.
SALTOS_ENTRE_PROCESOS = [
    {
        "document_type": "Riesgo",
        "accion": "Materializar",
        "hacia": "No Conformidad",
        "etiqueta": "Escalar a no conformidad",
        "origen": "sgc.sgc_riesgos.doctype.riesgo.riesgo.Riesgo.escalar_a_no_conformidad",
    },
    {
        # El único sin acción de workflow: escalar un hallazgo de autoevaluación
        # NO cambia su estado —solo marca `escalado_a_nc` y el vínculo—, así que
        # puede ocurrir desde cualquier punto del ciclo. Con `accion: None` el
        # mensaje sale del pool entero, que es lo que BPMN reserva para «este
        # proceso, en algún momento, manda esto».
        "document_type": "Hallazgo",
        "accion": None,
        "hacia": "No Conformidad",
        "etiqueta": "Escalar a no conformidad",
        "origen": "sgc.capa.escalar_a_no_conformidad",
    },
    {
        "document_type": "Hallazgo Auditoria",
        "accion": "Escalar a NC",
        "hacia": "No Conformidad",
        "etiqueta": "Escalar a no conformidad",
        "origen": "sgc.sgc_auditoria.doctype.hallazgo_auditoria.hallazgo_auditoria"
                  ".HallazgoAuditoria.escalar_a_no_conformidad",
    },
    {
        # Como el Hallazgo: escalar es un botón, no una transición, y se puede
        # hacer desde cualquier estado si la salida revela un fallo del sistema.
        "document_type": "Salida No Conforme",
        "accion": None,
        "hacia": "No Conformidad",
        "etiqueta": "Escalar a no conformidad",
        "origen": "sgc.sgc_nucleo.doctype.salida_no_conforme.salida_no_conforme"
                  ".SalidaNoConforme.escalar_a_no_conformidad",
    },
    {
        "document_type": "Evento Riesgo",
        "accion": "Confirmar",
        "hacia": "No Conformidad",
        "etiqueta": "Abrir no conformidad",
        "origen": "sgc.sgc_riesgos.doctype.evento_riesgo.evento_riesgo"
                  ".EventoRiesgo._abrir_no_conformidad",
    },
]

CARRIL_SISTEMA = "Sistema (automático)"


def automaticas_de(document_type):
    """Transiciones automáticas declaradas para un DocType."""
    return [a for a in TRANSICIONES_AUTOMATICAS if a["document_type"] == document_type]


def efectos_de(document_type):
    """Efectos automáticos al entrar en un estado, declarados para un DocType."""
    return [e for e in EFECTOS_AL_ENTRAR if e["document_type"] == document_type]


def saltos_de(document_type):
    """Mensajes declarados de este proceso hacia otros."""
    return [x for x in SALTOS_ENTRE_PROCESOS if x["document_type"] == document_type]


# ===========================================================================
# De qué norma nace cada proceso.
#
# Un diagrama dice quién hace qué y en qué orden, pero no por qué el proceso
# existe. Sin eso, quien lo audita no puede contrastarlo contra nada y quien lo
# quiere cambiar no sabe qué margen tiene: hay pasos que están ahí porque una
# norma los exige y otros que son criterio de la casa, y a simple vista se ven
# igual. BPMN 2.0 reserva `bpmn:documentation` justo para esto, así que el texto
# viaja DENTRO del fichero y llega a cualquier modelador que lo abra.
#
# Regla de admisión, deliberadamente estrecha: solo entra aquí lo contrastado
# contra fuente primaria (la norma en `sciback/biblioteca/`) o ya citado en el
# código del proceso. **Un proceso sin fuente se queda sin documentación**, y eso
# es información: dice que su base normativa está por verificar, no que no la
# tenga. Rellenarlo "por completar la tabla" convertiría el diagrama en algo peor
# que mudo, porque una cita falsa se cita.
#
# Se escribe en un solo párrafo por proceso: es como lo muestran los modeladores
# (un cuadro de texto), y los saltos de línea dentro del XML se pierden o se
# reindentan según la herramienta.
# ===========================================================================
DOCUMENTACION_NORMATIVA = {
    "Documento Controlado": (
        "Control de la información documentada. ISO 21001 cl. 7.5 fija el ciclo "
        "elaboración → revisión → aprobación → publicación y, en 7.5.3.2.g, la "
        "prevención del uso involuntario de documentos obsoletos: de ahí que "
        "publicar un documento marque como obsoleto al que reemplaza, sin que "
        "nadie lo haga a mano. El reparto entre quien elabora, quien revisa y la "
        "autoridad que aprueba es la segregación de funciones que pide esa misma "
        "cláusula: nadie aprueba su propio documento. Ninguna norma de la Sunedu "
        "—el organismo que otorga el permiso para operar— se cita aquí, porque el "
        "procedimiento interno que el código mencionaba no está verificado contra "
        "fuente publicada."
    ),
    "Evidencia": (
        "Base probatoria de todo lo demás: sin evidencia validada, una valoración "
        "o un diagnóstico no se sostiene ante nadie. Los modelos de acreditación "
        "del Coneau —el órgano que acredita, dentro del Sineace— enumeran la "
        "evidencia esperada criterio por criterio: 52 evidencias en el modelo de "
        "programas de estudios (Tabla 8) y 84 en el institucional. Para el "
        "licenciamiento, en cambio, qué medio de verificación admite la Sunedu por "
        "indicador NO está verificado contra fuente primaria y por tanto no se "
        "afirma aquí."
    ),
    "Autoevaluacion": (
        "Autoevaluación con fines de acreditación, el sello voluntario de calidad "
        "que otorga el Coneau (el órgano que acredita, dentro del Sineace). Se "
        "califica contra uno de sus dos modelos: el de programas de estudios —10 "
        "estándares, 53 criterios, 29 indicadores, según la Tabla 8 del modelo— o "
        "el institucional —9 estándares, 68 criterios, 37 indicadores—, con la "
        "escala NL (no logrado) / L (logrado) / LP (logrado plenamente). El "
        "desenlace lo fija la Tabla 9 de ambos modelos: un solo estándar NL deja el "
        "programa «en proceso» de acreditación; todo L, o una combinación de L y "
        "LP, dan 3 años de vigencia; todo LP, 6 años; y todo LP más el umbral de la "
        "Tabla 10 (criterios de excelencia), 8 años —16 puntos en el modelo de "
        "programas, 20 en el institucional—. No sirve para el licenciamiento: son "
        "marcos que la norma mantiene separados, y el propio Modelo de Acreditación "
        "Institucional del Coneau (2026) lo dice en su §4.2."
    ),
    "Informe Cumplimiento": (
        "Diagnóstico anual de las 8 condiciones básicas de calidad del Modelo de "
        "Licenciamiento Institucional de la Sunedu, aprobado por la RCD "
        "006-2015-SUNEDU/CD y complementado por la RS 054-2017. Ese es el modelo "
        "que aplica a una universidad ya licenciada: el de universidades nuevas "
        "(RCD 043-2020, 6 condiciones) no le corresponde, y el de renovación de "
        "licencia (RCD 091-2021, 4 condiciones) quedó derogado por la Ley 32105. La "
        "base legal del informe está en el artículo 13 de la Ley 30220, Ley "
        "Universitaria, en la redacción que le dio esa misma ley: el 13.4 hace la "
        "licencia permanente «siempre y cuando las universidades demuestren el "
        "cumplimiento continuo de las condiciones básicas de calidad», y el 13.5 "
        "nombra «la presentación de informes anuales de cumplimiento» "
        "entre las herramientas de la Sunedu. Con la renovación periódica derogada, "
        "lo que se demuestra es cumplimiento continuo — por eso este informe es "
        "anual y no un trámite que se abre cada varios años."
    ),
    "Programa Auditoria": (
        "El programa de auditorías internas del periodo. ISO 9001:2015 §9.2 exige "
        "planificar, establecer, implementar y mantener un programa de auditoría "
        "interna; ISO 19011 (cl. 5) desarrolla cómo se gestiona ese programa, e ISO "
        "21001 lo traslada al sector educativo. Que el programa lo apruebe un rol "
        "distinto del auditor que lo redacta es lo que mantiene separada la "
        "planificación de su propia ejecución."
    ),
    "Auditoria": (
        "Ejecución de una auditoría interna dentro del programa del periodo. La "
        "exige ISO 9001:2015 §9.2 («a intervalos planificados») y su conducción se "
        "rige por ISO 19011, recogida para el sector educativo en ISO 21001 cl. "
        "9.2.2 e). La independencia del equipo auditor —nadie audita su propio "
        "trabajo— es la razón de que el inicio de la ejecución esté condicionado y "
        "de que el cierre no lo firme quien auditó."
    ),
    "Hallazgo Auditoria": (
        "Lo que la auditoría encuentra, clasificado por tipo: no conformidad mayor "
        "o menor, observación, oportunidad de mejora, conformidad o fortaleza. El "
        "hallazgo es la salida propia de la auditoría interna que rige ISO 19011. "
        "Cuando constituye una no conformidad, escala a un documento «No "
        "Conformidad», que es donde ISO 9001:2015 §10.2 sitúa la reacción y la "
        "acción correctiva. Quien levanta el hallazgo no lo cierra."
    ),
    "Hallazgo": (
        "Hallazgo de autoevaluación: lo que la valoración de un criterio deja por "
        "debajo de lo esperado. Es una de las entradas al ciclo de mejora que ISO "
        "9001:2015 §10 gobierna como motor único —el mismo para lo que detecta una "
        "autoevaluación, una auditoría o un riesgo que se materializa—. Confirmado, "
        "escala a «No Conformidad» (§10.2). Quien trata el hallazgo no verifica su "
        "eficacia."
    ),
    "No Conformidad": (
        "El incumplimiento confirmado, venga de una autoevaluación, de una "
        "auditoría o de un riesgo materializado. ISO 9001:2015 §10.2 marca el "
        "recorrido que este flujo reproduce: reaccionar ante la no conformidad, "
        "evaluar la necesidad de actuar sobre su causa, implementar la acción y "
        "revisar su eficacia. De ahí que el proceso distinga «Cerrada eficaz» de "
        "«Cerrada no eficaz» en lugar de un único cierre: cerrar sin resolver la "
        "causa es un desenlace real y la norma obliga a poder decirlo."
    ),
    "Plan Mejora": (
        "La respuesta planificada a lo detectado. ISO 9001:2015 §10.2 exige "
        "implementar la acción necesaria y revisar después su eficacia; el plan es "
        "el contenedor de esas acciones y de sus compromisos de fecha. Aprobarlo y "
        "cerrarlo corresponde a un rol distinto del que lo redacta."
    ),
    "Accion Mejora": (
        "Cada acción concreta de un plan de mejora. Los dos desenlaces verificados "
        "—eficaz y no eficaz— son lo que ISO 9001:2015 §10.2 llama revisar la "
        "eficacia de la acción correctiva: una acción que se ejecutó pero no "
        "eliminó la causa no cierra el ciclo, y el proceso tiene que poder "
        "registrarlo."
    ),
    "Aplicacion Instrumento": (
        "Aplicación de un instrumento de medición —una encuesta, casi siempre— a "
        "un grupo de interés en un periodo y un ámbito concretos. Existe porque "
        "hay indicadores que no se pueden medir de otro modo: los modelos del "
        "Coneau incluyen varios que se evalúan «en opinión de los estudiantes» "
        "(el ID19 del modelo de programas mide el porcentaje de docentes con "
        "desempeño satisfactorio según ellos), y esa opinión solo se obtiene "
        "preguntando. Para los programas en modalidad a distancia hay además una "
        "exigencia legal explícita: el artículo 47.4.2, literal d), de la Ley "
        "30220 —en la redacción que le dio la Ley 32105— pide «encuestas "
        "periódicas a estudiantes y docentes para evaluar la satisfacción y "
        "efectividad» de esa modalidad, «con mecanismos para implementar mejoras "
        "basadas en los resultados»; nótese que ese mandato es solo para esa "
        "modalidad, no para toda la oferta.\n\n"
        "Por eso el ciclo de campo se gobierna y no se deja al criterio de cada "
        "quien: cerrar la aplicación FIJA los resultados, y al hacerlo el sistema "
        "los publica como valores de indicador que alimentan la acreditación. Ese "
        "paso lo ejecuta el sistema solo, al cerrar, y este diagrama todavía no lo "
        "dibuja: vive en "
        "`resultado_instrumento.publicar_valores_indicador`. Quien cierra no es "
        "quien hizo el campo, precisamente porque a partir de ahí el dato deja de "
        "ser de la encuesta y pasa a ser del expediente de acreditación."
    ),
    "Riesgo": (
        "Inventario de riesgos. ISO 9001:2015 §6.1 obliga a determinar y abordar "
        "los riesgos y oportunidades capaces de afectar al sistema de gestión; "
        "identificarlos, analizarlos y valorarlos es el proceso de ISO 31000 "
        "(§6.4.2 para la identificación). Un riesgo que se materializa no se "
        "cierra: entra al ciclo de mejora como no conformidad (ISO 9001:2015 "
        "§10.2), y por eso confirmar la materialización es un control y no un "
        "avance más del propio dueño del riesgo."
    ),
    "Tratamiento Riesgo": (
        "Lo que se hace con un riesgo ya valorado. En ISO 31000 el tratamiento es "
        "lo que modifica el riesgo, y lo que queda después es el riesgo residual: "
        "el nivel que este proceso registra y sobre el que se decide si el riesgo "
        "puede darse por cerrado. Quien implementa el tratamiento no verifica su "
        "resultado."
    ),
    "Revision Direccion": (
        "La revisión por la dirección cierra el ciclo. ISO 9001:2015 §9.3 —recogida "
        "también en ISO 21001 §9.3— la asigna a la alta dirección «a intervalos "
        "planificados», enumera en §9.3.2 las entradas que debe considerar y en "
        "§9.3.3 las salidas que debe producir: decisiones sobre oportunidades de "
        "mejora, sobre los cambios necesarios en el sistema y sobre los recursos. "
        "Que el cierre lo ejecute la alta dirección y no la unidad de calidad no es "
        "un formalismo: es la alta dirección quien responde de la eficacia del "
        "sistema de gestión (§5.1.1), y esa responsabilidad no se delega en el área "
        "que lo administra."
    ),
    "Informe Auditoria": (
        "El informe de una auditoría interna. ISO 19011 §6.5 rige su preparación y "
        "distribución, y §6.5.1 exige revisarlo y aprobarlo antes de distribuirlo: "
        "por eso no lo aprueba quien lo emitió, quien lo creó ni nadie del equipo "
        "auditor, y lo aprobado queda congelado — se distribuye lo que se aprobó. "
        "Es además una entrada de la revisión por la dirección (ISO 9001:2015 "
        "§9.3). Que un hallazgo o la auditoría no se cierren sin el informe "
        "aprobado es regla de la casa, no de la norma. ISO 19011 es una guía: la "
        "institución que no tiene quien lo apruebe puede apagar ese paso, y entonces "
        "lo emite la dirección de calidad y lo confirma, o lo observa, quien auditó."
    ),
    "Salida No Conforme": (
        "El producto o servicio concreto que salió mal —un acta con notas mal "
        "cargadas, un certificado con un error—. ISO 9001:2015 §8.7 obliga a "
        "identificarlo y controlarlo para que no se use ni se entregue sin "
        "intención, y §8.7.2 a conservar cuatro cosas: la no conformidad, las "
        "acciones tomadas, las concesiones obtenidas y la autoridad que decide. No "
        "es una «No Conformidad» del sistema: un incidente aislado se queda aquí, y "
        "solo si revela un fallo del sistema se escala. La concesión no la "
        "autoriza quien detectó ni quien registró la salida."
    ),
    # «Evento Riesgo» no tiene entrada a propósito: su código cita el pliego,
    # no una norma, y la regla de admisión de arriba manda dejarlo mudo.
}


def documentacion_de(document_type):
    """Texto normativo del proceso, o `None` si su base no está verificada.

    Devolver `None` es una respuesta legítima, no un hueco por rellenar: ver la
    regla de admisión de `DOCUMENTACION_NORMATIVA`.
    """
    return DOCUMENTACION_NORMATIVA.get(document_type)


def specs_de_workflows():
    """Las definiciones de workflow del SGC, leídas de `sgc/fixtures/workflow.json`.

    Desde la 1.2.0 los workflows son un fixture que Frappe importa en cada `migrate`; es la
    misma fuente que usa el sitio, así que el BPMN no puede describir otro circuito. Se lee el
    JSON sin importar `frappe`, para que el generador y su control funcionen fuera de un bench.

    Devuelve [(nombre_workflow, spec)], sin duplicados por DocType, con los estados como
    (estado, doc_status, rol que edita) y las transiciones como
    (desde, acción, hacia, rol, autoaprobación).
    """
    import json
    import pathlib

    fixture = pathlib.Path(__file__).parent / "fixtures" / "workflow.json"
    vistos, encontradas = set(), []
    for wf in json.loads(fixture.read_text(encoding="utf-8")):
        if wf["document_type"] in vistos:
            continue
        vistos.add(wf["document_type"])
        spec = {
            "name": wf["name"],
            "document_type": wf["document_type"],
            "states": [(e["state"], e.get("doc_status") or "0", e.get("allow_edit")) for e in wf["states"]],
            "transitions": [
                (t["state"], t["action"], t["next_state"], t["allowed"], int(t.get("allow_self_approval") or 0))
                for t in wf["transitions"]
            ],
        }
        encontradas.append((wf["name"], spec))
    return encontradas


# Un flujo con dos modos se lee mal en un solo dibujo. Aquí se dice qué transiciones tiene cada uno; el manual usa
# estos dibujos parciales y `docs/diagramas/bpmn/` conserva el flujo entero. (estado de partida, acción).
PARCIALES = {
    "informe-con-aprobacion": ("Informe Auditoria", (
        ("Borrador", "Enviar a revision"), ("En revision", "Aprobar"), ("En revision", "Devolver a borrador"),
        ("Aprobado", "Distribuir"))),
    "informe-directo": ("Informe Auditoria", (
        ("Borrador", "Enviar al auditor"), ("Borrador", "Hacer oficial"), ("Por confirmar", "Confirmar"),
        ("Por confirmar", "Observar"), ("Por confirmar", "Hacer oficial"), ("Aprobado", "Distribuir"))),
}


def spec_parcial(nombre):
    """El spec de un flujo con solo las transiciones de uno de sus modos (`PARCIALES`)."""
    document_type, elegidas = PARCIALES[nombre]
    spec = next(s for _, s in specs_de_workflows() if s["document_type"] == document_type)
    transiciones = [t for t in spec["transitions"] if (t[0], t[1]) in elegidas]
    if len(transiciones) != len(elegidas):
        raise ValueError(f"{nombre}: hay transiciones que ya no existen en el flujo de {document_type}")
    estados = {e for t in transiciones for e in (t[0], t[2])}
    return {**spec, "states": [e for e in spec["states"] if e[0] in estados], "transitions": transiciones}


# Orden en que se recorre el sistema. No es alfabético ni caprichoso: sigue las
# DEPENDENCIAS REALES entre flujos, de modo que al validarlos en secuencia cada
# uno encuentre hecho lo que necesita.
#
#   01-02  la base documental: sin documento controlado ni evidencia no hay nada
#          que sustente una valoración (Evidencia enlaza a Documento Controlado).
#   03-05  acreditación, el núcleo: la autoevaluación consume esa evidencia, las
#          encuestas publican los indicadores que ella usa, y el diagnóstico CBC
#          es el otro entregable regulatorio.
#   06-08  verificación independiente: el programa anual gobierna las auditorías
#          y estas producen hallazgos.
#   09-12  la cadena CAPA, donde desembocan los hallazgos de todo lo anterior.
#   13-14  riesgos: gestión preventiva que, al materializarse, también entra a CAPA.
#   15     la revisión por la dirección cierra el ciclo (ISO 9001 §9.3): consume
#          las salidas de todos los demás.
#   16-20  llegados después (#37, #33, reporte de eventos, aprobación de fichas y
#          procedimientos en 1.5.0). Van AL FINAL y no en
#          su sitio lógico (el 16 tras el 08, el 17 antes del 10, el 18 tras el
#          14) para no renumerar los quince que Calidad ya usa como referencia.
ORDEN_RECORRIDO = (
    "Documento Controlado",
    "Evidencia",
    "Autoevaluacion",
    "Aplicacion Instrumento",
    "Informe Cumplimiento",
    "Programa Auditoria",
    "Auditoria",
    "Hallazgo Auditoria",
    "Hallazgo",
    "No Conformidad",
    "Plan Mejora",
    "Accion Mejora",
    "Riesgo",
    "Tratamiento Riesgo",
    "Revision Direccion",
    "Informe Auditoria",
    "Salida No Conforme",
    "Evento Riesgo",
    "Ficha Caracterizacion Proceso",
    "Procedimiento",
)


def orden_de(document_type):
    """Posición en el recorrido. Un workflow no listado va al final (99).

    Se elige 99 y no un error para que un workflow nuevo NUNCA desaparezca por
    olvidarse de ordenarlo: aparece el último y el prefijo repetido canta que
    falta colocarlo.
    """
    try:
        return ORDEN_RECORRIDO.index(document_type) + 1
    except ValueError:
        return 99


def nombre_archivo(document_type):
    """`No Conformidad` -> `10-no-conformidad.bpmn`.

    El prefijo numérico ordena los ficheros por el recorrido del sistema (ver
    `ORDEN_RECORRIDO`), no por alfabeto: quien abre la carpeta ve por dónde
    empezar y en qué secuencia seguir, sin tener que conocer el SGC de antemano.
    """
    limpio = "".join(c.lower() if c.isalnum() else "-" for c in document_type)
    while "--" in limpio:
        limpio = limpio.replace("--", "-")
    return "{0:02d}-{1}.bpmn".format(orden_de(document_type), limpio.strip("-"))


def layout_de(xml):
    """Extrae las posiciones de un `.bpmn` ya existente: {id: (x, y, w, h)}.

    Sirve para NO pisar el trabajo de quien recolocó el diagrama a mano. Un
    generador que reimpone su propio layout en cada corrida obliga a repetir esa
    edición cada vez que cambia el proceso, y entonces nadie la hace.
    """
    import re

    posiciones = {}
    patron = re.compile(
        r'bpmnElement="([^"]+)"[^>]*>\s*<dc:Bounds\s+x="([-\d.]+)"\s+y="([-\d.]+)"'
        r'\s+width="([\d.]+)"\s+height="([\d.]+)"')
    for m in patron.finditer(xml or ""):
        posiciones[m.group(1)] = tuple(float(v) for v in m.groups()[1:])
    # Las flechas también: si alguien las ordenó a mano (Camunda), se conservan
    # mientras sigan siendo válidas (ver `_ruta_valida`). Van con clave
    # «ruta:<id del flujo>» para no mezclarse con las cajas.
    bloque = re.compile(r'<bpmndi:BPMNEdge\b[^>]*bpmnElement="([^"]+)"[^>]*>(.*?)</bpmndi:BPMNEdge>', re.S)
    punto = re.compile(r'<di:waypoint\s+x="([-\d.]+)"\s+y="([-\d.]+)"')
    for m in bloque.finditer(xml or ""):
        puntos = [(float(x), float(y)) for x, y in punto.findall(m.group(2))]
        if len(puntos) >= 2:
            posiciones[f"ruta:{m.group(1)}"] = tuple(puntos)
    return posiciones


def exportar_todos(destino, preservar_layout=True):
    """Escribe un `.bpmn` por cada workflow declarado. Devuelve el informe.

    Con `preservar_layout`, se conservan las posiciones si el inventario de
    nodos sigue completo y no hay solapes ni nodos fuera de sus carriles.
    Un nodo nuevo obliga a recalcular el conjunto para evitar mezclar posiciones
    incompatibles. Las anotaciones se distribuyen siempre debajo de los pools.
    """
    import pathlib

    dir_destino = pathlib.Path(destino)
    dir_destino.mkdir(parents=True, exist_ok=True)
    informe = []
    for modulo, spec in specs_de_workflows():
        ruta = dir_destino / nombre_archivo(spec["document_type"])
        previo = {}
        if preservar_layout and ruta.exists():
            previo = layout_de(ruta.read_text(encoding="utf-8"))
        xml = construir(spec, layout_previo=previo)
        ruta.write_text(xml, encoding="utf-8")
        informe.append({
            "document_type": spec["document_type"],
            "estados": len(spec["states"]),
            "transiciones": len(spec["transitions"]),
            "modulo": modulo,
            "archivo": ruta.name,
            "posiciones_conservadas": len(previo),
        })
    return informe


def _id(prefijo, texto, usados=None):
    """Identificador XML estable y legible a partir de un nombre de negocio.

    `xs:ID` exige unicidad en todo el documento. Si se pasa `usados`, el
    identificador se sufija hasta ser único: hay workflows con DOS transiciones
    del mismo estado, con la misma acción y distinto rol autorizado (el patrón de
    doble aprobación), y sin esto ambas colisionarían en el mismo id y el fichero
    dejaría de validar.
    """
    # Los identificadores tienen que ser ASCII PURO. El XSD de la OMG acepta
    # `ñ` y tildes (XML permite letras Unicode en un NCName), pero bpmn-moddle
    # —la librería que usan bpmn-js, Camunda Modeler y casi todo el ecosistema—
    # los rechaza con "illegal ID" y descarta el elemento entero. Ojo con el
    # atajo `str.isalnum()`: en Python "ñ".isalnum() es True.
    # Solo se transliteran los IDs; el `name` visible conserva sus tildes.
    normal = unicodedata.normalize("NFKD", str(texto))
    sin_tildes = "".join(c for c in normal if not unicodedata.combining(c))
    limpio = "".join(c if (c.isascii() and c.isalnum()) else "_" for c in sin_tildes)
    base = f"{prefijo}_{limpio}"
    if usados is None:
        return base
    candidato, n = base, 2
    while candidato in usados:
        candidato, n = f"{base}_{n}", n + 1
    usados.add(candidato)
    return candidato


def _centro(x, y, ancho, alto):
    return x + ancho / 2, y + alto / 2


def _segmento_libre(a, b, cajas):
    """Segmento ortogonal que no entra en el interior de ninguna caja (bordes sí)."""
    x1, y1 = a
    x2, y2 = b
    if x1 != x2 and y1 != y2:
        return False
    for x, y, w, h in cajas:
        if x1 == x2:
            if x < x1 < x + w and max(min(y1, y2), y) < min(max(y1, y2), y + h):
                return False
        elif y < y1 < y + h and max(min(x1, x2), x) < min(max(x1, x2), x + w):
            return False
    return True


def _en_el_borde(punto, caja, tolerancia=1):
    px, py = punto
    x, y, w, h = caja
    dentro = x - tolerancia <= px <= x + w + tolerancia and y - tolerancia <= py <= y + h + tolerancia
    en_borde = (min(abs(px - x), abs(px - x - w)) <= tolerancia
                or min(abs(py - y), abs(py - y - h)) <= tolerancia)
    return dentro and en_borde


def _ruta_valida(puntos, origen, destino, cajas):
    """¿Se puede conservar una flecha dibujada a mano?

    Sí, si sale del borde de su origen, llega al borde de su destino, va en
    tramos horizontales y verticales, y no atraviesa ninguna caja (tampoco las
    suyas). Es la misma regla que cumple `_ruta_flujo`; si el nodo se movió y la
    flecha ya no le llega, se recalcula.
    """
    if len(puntos) < 2 or not _en_el_borde(puntos[0], origen) or not _en_el_borde(puntos[-1], destino):
        return False
    return all(_segmento_libre(a, b, cajas) for a, b in pairwise(puntos))


def _ruta_flujo(origen, destino, cajas):
    """Ruta ortogonal borde a borde, sin atravesar interiores de ningún nodo.

    Preferir conexiones directas; si una caja interrumpe el trayecto, buscar
    codos en franjas libres a 20 px de los nodos. No se mueve ninguna actividad.
    Las cajas de origen/destino también son obstáculos: evita volver a entrar
    en la propia tarea al cambiar de carril o compartir columna.
    """
    def puertos(caja):
        x, y, w, h = caja
        return [(int(x + w), int(y + h / 2)), (int(x), int(y + h / 2)),
                (int(x + w / 2), int(y)), (int(x + w / 2), int(y + h))]

    def libre(a, b):
        x1, y1 = a
        x2, y2 = b
        if x1 != x2 and y1 != y2:
            return False
        for x, y, w, h in cajas:
            if x1 == x2:
                if x < x1 < x + w and max(min(y1, y2), y) < min(max(y1, y2), y + h):
                    return False
            elif y < y1 < y + h and max(min(x1, x2), x) < min(max(x1, x2), x + w):
                return False
        return True

    rutas = []
    xs = sorted({int(v) for x, _y, w, _h in cajas for v in (x - 20, x + w + 20)})
    ys = sorted({int(v) for _x, y, _w, h in cajas for v in (y - 20, y + h + 20)})

    def aceptar(puntos):
        puntos = [p for i, p in enumerate(puntos) if i == 0 or p != puntos[i - 1]]
        if all(libre(a, b) for a, b in pairwise(puntos)):
            distancia = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in pairwise(puntos))
            rutas.append((distancia + 20 * (len(puntos) - 2), puntos))

    for inicio in puertos(origen):
        for fin in puertos(destino):
            aceptar([inicio, fin])
            aceptar([inicio, (inicio[0], fin[1]), fin])
            aceptar([inicio, (fin[0], inicio[1]), fin])
            for y in ys:
                aceptar([inicio, (inicio[0], y), (fin[0], y), fin])
            for x in xs:
                aceptar([inicio, (x, inicio[1]), (x, fin[1]), fin])
    if not rutas:
        raise ValueError("No hay ruta ortogonal libre entre los nodos; revisar su layout")
    return min(rutas, key=lambda r: (r[0], r[1]))[1]


class _Nodo:
    """Un elemento del diagrama, con su geometría ya resuelta."""

    TIPOS_TAREA = ("userTask", "serviceTask", "sendTask")

    def __init__(self, nid, tipo, nombre, carril, col, fila):
        self.id = nid
        self.tipo = tipo          # userTask | startEvent | endEvent | exclusiveGateway
        self.nombre = nombre
        self.carril = carril
        self.col = col
        self.fila = fila

    @property
    def ancho(self):
        if self.tipo in self.TIPOS_TAREA:
            return ANCHO_TAREA
        return LADO_GATEWAY if self.tipo == "exclusiveGateway" else LADO_EVENTO

    @property
    def alto(self):
        if self.tipo in self.TIPOS_TAREA:
            return ALTO_TAREA
        return LADO_GATEWAY if self.tipo == "exclusiveGateway" else LADO_EVENTO

    @property
    def x(self):
        return X_ORIGEN + ANCHO_ETIQUETA + self.col * PASO_X

    @property
    def y(self):
        # centrado verticalmente dentro de su carril
        base = Y_ORIGEN + self.fila * ALTO_CARRIL
        return base + (ALTO_CARRIL - self.alto) / 2


def _columnas_por_alcance(nodos_ids, flujos, inicio):
    """Columna de cada nodo = distancia en pasos desde el inicio.

    Recorrido en anchura sobre el grafo REAL de nodos (no sobre los estados):
    así los retrocesos conservan la columna de su primera aparición, que es lo
    que mantiene el diagrama legible en vez de estirarlo por cada devolución.
    """
    salidas = {}
    for _fid, src, tgt, _n, _e in flujos:
        salidas.setdefault(src, []).append(tgt)
    col = {inicio: 0}
    cola = [inicio]
    while cola:
        actual = cola.pop(0)
        for sig in salidas.get(actual, []):
            if sig not in col:
                col[sig] = col[actual] + 1
                cola.append(sig)
    for nid in nodos_ids:
        col.setdefault(nid, max(col.values(), default=0) + 1)
    return col


def construir(spec, layout_previo=None):
    """Devuelve el XML BPMN 2.0 de un workflow.

    **La tarea es la ACCIÓN, no el estado.** En BPMN una `userTask` es una
    actividad y se lee como un verbo: "Consolidar", "Enviar a revisión". Un
    estado ("En revisión") no es algo que alguien haga, es donde el documento
    espera; dibujarlo como tarea produce un diagrama que valida contra el
    esquema pero que a quien lee procesos le resulta ajeno.

    De ahí el mapeo:

        transición                 -> userTask con el nombre de la acción,
                                      en el carril de quien la EJECUTA
        estado con varias salidas  -> exclusiveGateway con el nombre del estado
                                      (es donde se decide)
        estado con una sola salida -> no se dibuja: encadena directo
        estado sin salidas         -> endEvent

    El carril es el rol AUTORIZADO a ejecutar la acción, no el que puede editar
    el documento: es lo que de verdad gobierna quién puede mover el proceso, y
    hace visible la segregación de funciones.

    `layout_previo` ({id: (x, y, w, h)}) conserva posiciones ya ajustadas a mano.
    """
    estados = [e[0] for e in spec["states"]]
    transiciones = spec["transitions"]
    inicial = estados[0]

    salidas = {}
    for t in transiciones:
        salidas.setdefault(t[0], []).append(t)

    # Carriles: el rol que ejecuta cada acción, en orden de aparición.
    carriles = []
    for t in transiciones:
        if t[3] not in carriles:
            carriles.append(t[3])
    if not carriles:
        carriles = ["Sistema"]
    automaticas = automaticas_de(spec["document_type"])
    efectos = efectos_de(spec["document_type"])
    if (automaticas or efectos) and CARRIL_SISTEMA not in carriles:
        carriles.append(CARRIL_SISTEMA)   # abajo del todo: no lo ejecuta nadie
    fila_de = {rol: i for i, rol in enumerate(carriles)}
    # (el carril del sistema ya está incluido si hay transiciones automáticas)

    usados = set()
    id_tarea = {}      # (estado_origen, accion, indice) -> id
    for i, t in enumerate(transiciones):
        id_tarea[i] = _id("Task", f"{t[0]}__{t[1]}", usados)
    id_gw = {e: _id("Gateway", e, usados) for e in estados if len(salidas.get(e, [])) > 1}
    id_fin = {e: _id("End", e, usados) for e in estados if not salidas.get(e)}

    # Un estado sin salidas humanas puede, aun así, caducar solo. "Valida" es el
    # caso: nadie actúa desde ahí, pero la vigencia se acaba. Sin esto el flujo
    # del temporizador salía DEL endEvent, y un endEvent no tiene salidas —lo
    # prohíbe BPMN 2.0 y ninguna herramienta lo abre bien—.
    #
    # Se resuelve con un rombo antes del final: el documento llega al estado y
    # ahí se bifurca —o se queda, o le ocurre lo automático—. Es lo que pasa de
    # verdad, y deja el desenlace "se quedó válida" a la vista, que es lo que se
    # perdería si el temporizador fuera la única salida.
    desde_automatico = {est for a in automaticas for est in a["desde"]}
    id_gw_espera = {e: _id("Gateway", f"{e}_espera", usados)
                    for e in id_fin if e in desde_automatico}

    def entrada_a(estado):
        """Nodo que representa 'el documento llega a este estado'."""
        if estado in id_gw:
            return id_gw[estado]
        if salidas.get(estado):
            return id_tarea[transiciones.index(salidas[estado][0])]
        if estado in id_gw_espera:
            return id_gw_espera[estado]
        return id_fin[estado]

    nodos, flujos = {}, []
    nid_inicio = "StartEvent_1"

    for i, t in enumerate(transiciones):
        rol = t[3]
        nodos[id_tarea[i]] = _Nodo(id_tarea[i], "userTask", t[1], rol, 0, fila_de[rol])
    for estado, gid in id_gw.items():
        rol = salidas[estado][0][3]          # quien decide es quien puede actuar
        nodos[gid] = _Nodo(gid, "exclusiveGateway", estado, rol, 0, fila_de[rol])
    for estado, eid in id_fin.items():
        llegan = [t for t in transiciones if t[2] == estado]
        rol = llegan[0][3] if llegan else carriles[0]
        nodos[eid] = _Nodo(eid, "endEvent", estado, rol, 0, fila_de[rol])
        if estado in id_gw_espera:
            # El rombo va en el carril de quien dejó el documento en ese estado:
            # la espera es suya, aunque el disparo no lo ejecute nadie.
            gid = id_gw_espera[estado]
            nodos[gid] = _Nodo(gid, "exclusiveGateway", estado, rol, 0, fila_de[rol])
            flujos.append((_id("Flow", f"{estado}_sigue", usados), gid, eid,
                           "Sigue vigente", None))
    rol_inicio = salidas[inicial][0][3] if salidas.get(inicial) else carriles[0]
    nodos[nid_inicio] = _Nodo(nid_inicio, "startEvent", "Inicio", rol_inicio, 0,
                              fila_de[rol_inicio])

    flujos.append((_id("Flow", "inicio", usados), nid_inicio, entrada_a(inicial), "", None))

    # --- lo que ocurre sin que nadie actúe ---
    fin_automatico = {}   # un solo final por estado destino, no uno por origen
    for auto in automaticas:
        tipo = "intermediateCatchEvent" if auto["disparador"] == "timer" else "serviceTask"
        for estado_origen in auto["desde"]:
            if estado_origen not in estados:
                continue          # el estado ya no existe: se omite, no se inventa
            nid = _id("Auto", f"{estado_origen}__{auto['hasta']}", usados)
            nodos[nid] = _Nodo(nid, tipo, auto["etiqueta"], CARRIL_SISTEMA, 0,
                               fila_de[CARRIL_SISTEMA])
            nodos[nid].disparador = auto["disparador"]
            destino = (id_fin[auto["hasta"]] if auto["hasta"] in id_fin
                       else entrada_a(auto["hasta"]) if auto["hasta"] in estados
                       else None)
            if destino is None:
                # el estado destino no está en el workflow (es el caso normal:
                # son estados que solo pone el sistema). Se dibuja su propio fin,
                # UNO por estado: "Vencida" es un estado, no uno por cada origen.
                if auto["hasta"] not in fin_automatico:
                    nid_f = _id("End", auto["hasta"], usados)
                    nodos[nid_f] = _Nodo(nid_f, "endEvent", auto["hasta"],
                                         CARRIL_SISTEMA, 0, fila_de[CARRIL_SISTEMA])
                    fin_automatico[auto["hasta"]] = nid_f
                destino = fin_automatico[auto["hasta"]]
            flujos.append((_id("Flow", f"auto_in_{estado_origen}_{auto['hasta']}", usados),
                           entrada_a(estado_origen), nid, "", None))
            flujos.append((_id("Flow", f"auto_out_{estado_origen}_{auto['hasta']}", usados),
                           nid, destino, "", None))
    for i, t in enumerate(transiciones):
        tid = id_tarea[i]
        if t[0] in id_gw:
            # el rombo reparte hacia cada acción posible
            flujos.append((_id("Flow", f"gw_{t[0]}_{t[1]}", usados), id_gw[t[0]], tid, "", None))
        flujos.append((
            _id("Flow", f"{t[0]}_{t[1]}_hacia_{t[2]}", usados), tid, entrada_a(t[2]), "",
            {"rol": t[3], "autoaprobacion": t[4] if len(t) > 4 else 0},
        ))

    # --- lo que el sistema hace AL LLEGAR, sin mover el estado ---
    # Se interpone: los flujos que ya apuntaban al estado pasan a apuntar al
    # serviceTask, y este al destino de siempre. Hacerlo aquí, con los flujos de
    # transición ya creados, evita tener que saber de antemano quién llega.
    for efecto in efectos:
        estado = efecto["estado"]
        if estado not in estados:
            continue              # el estado ya no existe: se omite, no se inventa
        destino = entrada_a(estado)
        nid = _id("Efecto", f"{estado}__{efecto['etiqueta']}", usados)
        entrantes = [k for k, f in enumerate(flujos)
                     if f[2] == destino and f[1] != nid]
        if not entrantes:
            continue              # nadie llega a ese estado: nada que interponer
        nodos[nid] = _Nodo(nid, "serviceTask", efecto["etiqueta"], CARRIL_SISTEMA, 0,
                           fila_de[CARRIL_SISTEMA])
        nodos[nid].origen = efecto["origen"]
        for k in entrantes:
            fid, origen, _dest, etiqueta, ext = flujos[k]
            flujos[k] = (fid, origen, nid, etiqueta, ext)
        flujos.append((_id("Flow", f"efecto_{estado}", usados), nid, destino, "", None))

    # --- posiciones: columna por alcance, fila por carril, sin solapes ---
    col = _columnas_por_alcance(list(nodos), flujos, nid_inicio)
    ocupadas = set()
    for nid in sorted(nodos, key=lambda n: (col[n], nodos[n].fila)):
        n = nodos[nid]
        c = col[nid]
        while (c, n.fila) in ocupadas:   # dos nodos del mismo carril y columna
            c += 1                       # se pisarían: se corre el segundo
        ocupadas.add((c, n.fila))
        n.col = c

    # --- lo que este proceso le manda a otro ---
    # El mensaje sale de la ACCIÓN que lleva al estado, no del estado: es al
    # ejecutarla cuando el otro proceso recibe el documento. Usar `entrada_a`
    # aquí daba un resultado sutilmente falso —cuando el estado tiene una sola
    # salida no se dibuja, y `entrada_a` devuelve entonces la tarea SIGUIENTE—,
    # así que el 08 decía «al cerrar un hallazgo ya escalado, avisa a No
    # Conformidad» cuando el aviso ocurre al escalarlo.
    # El emisor es la ACCIÓN declarada, no el estado al que lleva: a un mismo
    # estado se puede llegar por varias acciones y solo una manda el mensaje. Con
    # `estado` en vez de `accion`, el 08 emitía dos —«Escalar a NC» y «Reabrir
    # escalado», ambas llevan a «Escalado a NC»— y la segunda decía que reabrir
    # un hallazgo crea otra no conformidad, que es falso.
    mensajes = []
    for salto in saltos_de(spec["document_type"]):
        if salto["accion"] is None:
            mensajes.append((_id("Msg", f"pool__{salto['hacia']}", usados),
                             None, salto["hacia"], salto["etiqueta"]))
            continue
        for i, t in enumerate(transiciones):
            if t[1] == salto["accion"]:
                mensajes.append((_id("Msg", f"{t[1]}__{salto['hacia']}", usados),
                                 id_tarea[i], salto["hacia"], salto["etiqueta"]))
                break

    return _serializar(spec, carriles, nodos, flujos, layout_previo or {}, mensajes)


def _serializar(spec, carriles, nodos, flujos, layout_previo=None, mensajes=None):
    layout_previo = layout_previo or {}
    mensajes = mensajes or []

    # Bandas de los carriles: fijas, o las del fichero si alguien las agrandó a
    # mano (para que quepan sus flechas) y siguen apiladas en el mismo orden.
    fijas = {rol: (Y_ORIGEN + i * ALTO_CARRIL, ALTO_CARRIL) for i, rol in enumerate(carriles)}
    guardadas_carril = [layout_previo.get(_id("Lane", rol)) for rol in carriles]
    bandas_previas = None
    if guardadas_carril and all(guardadas_carril):
        y_esperada, ok = Y_ORIGEN, True
        for caja in guardadas_carril:
            ok = ok and abs(caja[1] - y_esperada) < 1 and caja[3] >= ALTO_TAREA + 20
            y_esperada = caja[1] + caja[3]
        if ok:
            bandas_previas = {rol: (int(c[1]), int(c[3])) for rol, c in zip(carriles, guardadas_carril, strict=True)}

    bandas = fijas

    def _cabe_en_su_carril(nodo, caja):
        _x, y, _w, alto = caja
        base, alto_banda = bandas[nodo.carril]
        return base <= y and y + alto <= base + alto_banda

    def _se_pisan(a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah

    # Todo o nada: el layout guardado se acepta entero o se descarta entero. Un
    # diagrama mitad conservado mitad recalculado se solapa —las posiciones
    # nuevas no saben qué celdas ocupan las viejas—, y eso salió en tres de los
    # quince al intentar salvar nodo a nodo.
    #
    # Y se comprueban DOS cosas, porque la primera sola no basta: que cada nodo
    # caiga en la banda de su carril, y que no haya dos pisándose. Un fichero
    # puede traer posiciones perfectamente dentro de sus carriles y aun así con
    # dos tareas dibujadas una encima de otra —pasó, y se conservaban tan
    # contentas porque cada una estaba «en su sitio»—.
    guardadas = [(n, layout_previo[n.id]) for n in nodos.values() if n.id in layout_previo]

    def _layout_valido():
        # Si aparecen nodos nuevos, recalcular TODO: una posición calculada podría
        # ocupar una caja previamente ajustada aunque las antiguas no se solapen.
        return len(guardadas) == len(nodos) and bool(guardadas) and all(
            _cabe_en_su_carril(n, caja)
            and (n.tipo not in _Nodo.TIPOS_TAREA
                 or (caja[2] >= ANCHO_TAREA and caja[3] >= ALTO_TAREA))
            for n, caja in guardadas
        ) and not any(
            _se_pisan(guardadas[i][1], guardadas[j][1])
            for i in range(len(guardadas)) for j in range(i + 1, len(guardadas))
        )

    # Primero con los carriles del fichero; si no encaja, con los fijos. Los
    # carriles a mano solo se quedan si TODO el dibujo cabe en ellos: una caja
    # recalculada no sabe nada de una banda agrandada.
    layout_valido = False
    if bandas_previas:
        bandas = bandas_previas
        layout_valido = _layout_valido()
    if not layout_valido:
        bandas = fijas
        layout_valido = _layout_valido()

    def geom(nodo):
        """Posición del nodo: la ajustada a mano si el layout guardado sigue valiendo.

        «Válida» significa que el nodo cae DENTRO de la banda de su carril. La
        posición guardada se conserva porque puede venir de un ajuste manual que
        vale la pena, pero deja de valer en cuanto cambia el reparto de carriles
        —se añade un rol, cambia el orden, aparece el carril «Sistema»—: la `y`
        vieja apunta entonces a la banda de otro, y el nodo se dibuja pisando el
        carril del vecino o directamente fuera del pool.

        Pasó de verdad: el 2026-08-23 nueve de los quince diagramas tenían nodos
        fuera de su carril, todos por este motivo. Un diagrama que coloca una
        tarea en el carril equivocado dice quién la ejecuta, y lo dice mal, así
        que aquí la posición calculada gana sin contemplaciones.
        """
        if layout_valido:
            previo = layout_previo.get(nodo.id)
            if previo:
                return previo
        return (nodo.x, nodo.y, nodo.ancho, nodo.alto)
    proc_id = _id("Process", spec["document_type"])
    part_id = _id("Participant", spec["document_type"])
    collab_id = "Collaboration_1"

    # `int`: las posiciones releídas de un fichero previo llegan como float, y sin
    # esto el pool se serializaba "1146.0" donde la primera vez puso "1146". Los
    # nodos ya se redondean al escribirlos; el pool se quedaba fuera, así que
    # regenerar sin ningún cambio de proceso ensuciaba igual los 14 ficheros y
    # hacía imposible comprobar si un diagrama está al día comparándolo.
    ancho_max = int(max((geom(n)[0] + geom(n)[2] for n in nodos.values()), default=800))
    alto_pool = sum(alto for _y, alto in bandas.values())
    ancho_pool = ancho_max - X_ORIGEN + 80

    o = []
    a = o.append
    a('<?xml version="1.0" encoding="UTF-8"?>')
    a("<bpmn:definitions " + " ".join(f'xmlns:{k}={quoteattr(v)}' for k, v in NS.items())
      + ' id="Definitions_1"'
      + f' targetNamespace={quoteattr(NS["sgc"])}'
      + ' exporter="SGC" exporterVersion="1.0">')

    # Un participante «caja negra» por cada proceso destino: pool sin processRef,
    # que es como BPMN representa a un tercero del que no se describe el interior.
    destinos = []
    for _mid, _origen, hacia, _etiqueta in mensajes:
        if hacia not in destinos:
            destinos.append(hacia)
    id_destino = {d: _id("Participant", d) for d in destinos}

    # Panel de controles fuera del pool y de los mensajes: lectura por tarjetas
    # de ancho estable, líneas cortas y espacio entre filas. No son flowNodes ni
    # se les dibujan flechas que sugieran un nuevo orden de ejecución.
    anotaciones = []
    columnas = max(1, min(3, int(ancho_pool // 460)))
    y_notas = Y_ORIGEN + alto_pool + 80 + len(destinos) * (ALTO_DESTINO + 20)
    alto_fila = 0
    for i, (texto, origen) in enumerate(CONTROLES_OPERATIVOS.get(spec["document_type"], [])):
        if i and i % columnas == 0:
            y_notas += alto_fila + 32
            alto_fila = 0
        lineas = textwrap.wrap(texto, width=52)
        alto = 24 + len(lineas) * 20
        alto_fila = max(alto_fila, alto)
        anotaciones.append((f"Control_{i + 1}", "\n".join(lineas), origen,
                            X_ORIGEN + (i % columnas) * 460, y_notas, 420, alto))

    a(f'  <bpmn:collaboration id="{collab_id}">')
    a(f'    <bpmn:participant id="{part_id}" name={quoteattr(spec["name"])} processRef="{proc_id}" />')
    for d in destinos:
        a(f'    <bpmn:participant id="{id_destino[d]}" name={quoteattr(d)} />')
    for mid, origen, hacia, etiqueta in mensajes:
        # `origen=None` = lo manda el proceso entero, no un nodo suyo: el
        # emisor es el propio pool. Es el caso del hallazgo de autoevaluación,
        # que escala sin cambiar de estado y por tanto sin tarea que lo
        # represente.
        a(f'    <bpmn:messageFlow id="{mid}" name={quoteattr(etiqueta)} '
          f'sourceRef="{origen or part_id}" targetRef="{id_destino[hacia]}" />')
    a("  </bpmn:collaboration>")

    a(f'  <bpmn:process id="{proc_id}" isExecutable="false">')
    # De qué norma nace el proceso. Va lo PRIMERO dentro de `bpmn:process` porque
    # el esquema de la OMG lo exige ahí: en `tBaseElement`, `documentation`
    # precede a `extensionElements` y a todo lo demás. Puesto después, el fichero
    # sigue pareciendo XML correcto y deja de validar contra el XSD.
    normativa = documentacion_de(spec["document_type"])
    if normativa:
        a(f"    <bpmn:documentation>{escape(normativa)}</bpmn:documentation>")
    a('    <bpmn:laneSet id="LaneSet_1">')
    for rol in carriles:
        a(f'      <bpmn:lane id="{_id("Lane", rol)}" name={quoteattr(rol)}>')
        for n in nodos.values():
            if n.carril == rol:
                a(f"        <bpmn:flowNodeRef>{n.id}</bpmn:flowNodeRef>")
        a("      </bpmn:lane>")
    a("    </bpmn:laneSet>")

    entrantes, salientes = {}, {}
    for fid, src, tgt, _nombre, _ext in flujos:
        salientes.setdefault(src, []).append(fid)
        entrantes.setdefault(tgt, []).append(fid)

    for n in nodos.values():
        etiqueta = f" name={quoteattr(n.nombre)}" if n.nombre else ""
        a(f"    <bpmn:{n.tipo} id=\"{n.id}\"{etiqueta}>")
        if getattr(n, "origen", None):
            a(f"      <bpmn:documentation>{escape(n.origen)}</bpmn:documentation>")
        for fid in entrantes.get(n.id, []):
            a(f"      <bpmn:incoming>{fid}</bpmn:incoming>")
        for fid in salientes.get(n.id, []):
            a(f"      <bpmn:outgoing>{fid}</bpmn:outgoing>")
        if getattr(n, "disparador", None) == "timer":
            # el reloj dentro del círculo: esto ocurre porque pasa el tiempo
            a(f'      <bpmn:timerEventDefinition id="Timer_{n.id}" />')
        a(f"    </bpmn:{n.tipo}>")

    for fid, src, tgt, nombre, ext in flujos:
        etiqueta = f" name={quoteattr(nombre)}" if nombre else ""
        a(f'    <bpmn:sequenceFlow id="{fid}" sourceRef="{src}" targetRef="{tgt}"{etiqueta}>')
        if ext:
            # Metadatos propios: el rol autorizado y si la transición admite que la
            # ejecute quien creó el documento. No son BPMN estándar; van aquí
            # porque es el punto de extensión que la norma reserva para esto.
            a("      <bpmn:extensionElements>")
            a(f'        <sgc:transicion rol={quoteattr(ext["rol"])} '
              f'autoaprobacion="{int(ext["autoaprobacion"] or 0)}" />')
            a("      </bpmn:extensionElements>")
        a("    </bpmn:sequenceFlow>")
    for nid, texto, origen, _x, _y, _w, _h in anotaciones:
        a(f'    <bpmn:textAnnotation id="{nid}">')
        a(f"      <bpmn:documentation>{escape(origen)}</bpmn:documentation>")
        a(f"      <bpmn:text>{escape(texto)}</bpmn:text>")
        a("    </bpmn:textAnnotation>")
    a("  </bpmn:process>")

    # --- Diagrama (posiciones). Sin esto, un modelador no tiene qué dibujar ---
    a('  <bpmndi:BPMNDiagram id="Diagram_1">')
    a(f'    <bpmndi:BPMNPlane id="Plane_1" bpmnElement="{collab_id}">')
    a(f'      <bpmndi:BPMNShape id="Shape_{part_id}" bpmnElement="{part_id}" isHorizontal="true">')
    a(f'        <dc:Bounds x="{X_ORIGEN}" y="{Y_ORIGEN}" width="{ancho_pool}" height="{alto_pool}" />')
    a("      </bpmndi:BPMNShape>")
    for rol in carriles:
        y, alto_banda = bandas[rol]
        a(f'      <bpmndi:BPMNShape id="Shape_{_id("Lane", rol)}" '
          f'bpmnElement="{_id("Lane", rol)}" isHorizontal="true">')
        a(f'        <dc:Bounds x="{X_ORIGEN + ANCHO_ETIQUETA}" y="{y}" '
          f'width="{ancho_pool - ANCHO_ETIQUETA}" height="{alto_banda}" />')
        a("      </bpmndi:BPMNShape>")
    for n in nodos.values():
        gx, gy, gw, gh = geom(n)
        a(f'      <bpmndi:BPMNShape id="Shape_{n.id}" bpmnElement="{n.id}">')
        a(f'        <dc:Bounds x="{int(gx)}" y="{int(gy)}" '
          f'width="{int(gw)}" height="{int(gh)}" />')
        a("      </bpmndi:BPMNShape>")
    for nid, _texto, _origen, x, y, w, h in anotaciones:
        a(f'      <bpmndi:BPMNShape id="Shape_{nid}" bpmnElement="{nid}">')
        a(f'        <dc:Bounds x="{x}" y="{y}" width="{w}" height="{h}" />')
        a("      </bpmndi:BPMNShape>")
    # Los pools destino van debajo del principal, uno por fila. Un pool caja
    # negra se dibuja como una banda estrecha: no tiene interior que mostrar.
    y_destino = {}
    for i, d in enumerate(destinos):
        y = Y_ORIGEN + alto_pool + 60 + i * (ALTO_DESTINO + 20)
        y_destino[d] = y
        a(f'      <bpmndi:BPMNShape id="Shape_{id_destino[d]}" '
          f'bpmnElement="{id_destino[d]}" isHorizontal="true">')
        a(f'        <dc:Bounds x="{X_ORIGEN}" y="{int(y)}" '
          f'width="{ancho_pool}" height="{ALTO_DESTINO}" />')
        a("      </bpmndi:BPMNShape>")

    for mid, origen, hacia, _etiqueta in mensajes:
        if origen is None:
            # sale del pool: del borde inferior del pool principal, centrado
            ox, oy, ow, oh = X_ORIGEN, Y_ORIGEN, ancho_pool, alto_pool
        else:
            ox, oy, ow, oh = geom(nodos[origen])
        cx, _cy = _centro(ox, oy, ow, oh)
        a(f'      <bpmndi:BPMNEdge id="Edge_{mid}" bpmnElement="{mid}">')
        a(f'        <di:waypoint x="{int(cx)}" y="{int(oy + oh)}" />')
        a(f'        <di:waypoint x="{int(cx)}" y="{int(y_destino[hacia])}" />')
        a("      </bpmndi:BPMNEdge>")

    cajas = [geom(n) for n in nodos.values()]
    for fid, src, tgt, _nombre, _ext in flujos:
        a_mano = layout_previo.get(f"ruta:{fid}") if layout_valido else None
        a_mano = [(int(x), int(y)) for x, y in a_mano] if a_mano else None
        if a_mano and _ruta_valida(a_mano, geom(nodos[src]), geom(nodos[tgt]), cajas):
            ruta = a_mano
        else:
            ruta = _ruta_flujo(geom(nodos[src]), geom(nodos[tgt]), cajas)
        a(f'      <bpmndi:BPMNEdge id="Edge_{fid}" bpmnElement="{fid}">')
        for x, y in ruta:
            a(f'        <di:waypoint x="{x}" y="{y}" />')
        a("      </bpmndi:BPMNEdge>")
    a("    </bpmndi:BPMNPlane>")
    a("  </bpmndi:BPMNDiagram>")
    a("</bpmn:definitions>")
    return "\n".join(o) + "\n"

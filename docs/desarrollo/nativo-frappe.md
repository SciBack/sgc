# Política: el SGC se construye con lo que Frappe trae

**Regla:** toda la configuración y la interfaz del SGC usa los mecanismos nativos de Frappe.
Nada construido por encima que haya que rehacer cuando sale una versión nueva de Frappe.

**Por qué.** Al subir de Frappe 16.32 a 16.51 fallaron 19 pruebas: el SGC sobrescribía una
clase de Frappe y creaba menús con un script, y Frappe había cambiado las dos cosas por
dentro. Desde la 1.2.0 la configuración es nativa, y la 16.52 entró cambiando una línea
(`deploy/frappe.version`): del cambio a producción, una hora.

## Qué es nativo

| Qué | Cómo |
|---|---|
| Pantallas y campos | DocType en su módulo (`sgc/<módulo>/doctype/`) |
| Permisos | El `permissions` del DocType. Nada de Custom DocPerm escritos por código |
| Roles, perfiles, flujos de aprobación | Fixtures (`sgc/fixtures/`, hook `fixtures`) |
| Avisos | Notification estándar en `sgc/<módulo>/notification/`, mensaje en `.html` (`message_type: HTML`) |
| Formatos de impresión | Print Format estándar; la identidad se lee al imprimir (`sgc_identidad()`) |
| Portadas, menús, cifras, gráficos | Workspace, Sidebar, Number Card y Dashboard Chart estándar en su módulo |
| Filtros guardados de una lista | List Filter estándar (`is_standard: 1`) en `sgc/<módulo>/doctype/<doctype>/list_filter/<nombre>.json` |
| Ajustes sobre DocTypes de Frappe | Property Setter / Custom Field en `sgc/<módulo>/custom/<doctype>.json` |
| Reaccionar a algo | `doc_events`, `scheduler_events`, controladores del propio DocType |
| Formularios para personas sin cuenta | Web Form estándar en `sgc/<módulo>/web_form/`, con `key_required` (la clave de `Web Form Request`: un solo uso y caducidad) y `doc_values` para lo que fija el servidor (`sgc/valoraciones.py`) |
| Añadir entradas al timeline de un formulario | Hook `additional_timeline_content`, por DocType (nunca `"*"`); el contenido se escapa en el servidor (`sgc/actividad.py`) |
| Arreglos de datos de una vez | `patches.txt` (ojo: en un sitio nuevo no corren) |

Las portadas solo usan bloques nativos de Workspace: `header`, `paragraph`, `shortcut` (con
`stats_filter`, que admite `frappe.session.user` para «lo mío»), `quick_list`, `number_card`,
`chart`, `card` y `spacer`. **No** `custom_block`: es HTML y JS propios metidos en la portada.

**Excepción (3-dic-2026, decisión de Alberto):** la portada de Acreditación incrusta el ranking de programas de la
capa de presentación (`/sgc/acreditacion/ranking`) con un Custom HTML Block (fixture «SGC - Ranking de programas»):
el gráfico nativo de Frappe no servía para lo que la dirección de calidad mira primero. El bloque solo lleva un
`iframe` del propio sitio y un script que ajusta su alto; los datos y permisos son los de la API v1. Lo vigila
`tests/test_politica_nativa.py` (solo en esa portada y solo ese bloque).

**Misma excepción en Auditoría (16-dic-2026, pedido de Alberto):** la portada de Auditoría incrusta el tablero de
auditoría completo como portada (`/sgc/auditoria/resumen`, la vista del tablero sin cabecera) con el
Custom HTML Block «SGC - Tablero de auditoría», con las mismas reglas: un `iframe` del propio sitio y el script del
alto. El test vigila los dos bloques, cada uno en su portada.

**Las pantallas de Auditoría son entradas del menú (22-dic-2026, pedido de Alberto):** tener las pantallas en pestañas
dentro de la portada parecía «un sub sistema aparte», con otro menú y nombres repetidos. Cada pantalla es ahora una
portada estándar (`SGC Auditoria Bandeja`, `… Verificacion`, `… Informes`, `… Resultados`, `… Carga` y, desde la
1.26.0, `… Programacion`, `… Seguimiento` e `… Historial`) con un solo
bloque que la incrusta, y su entrada en el Sidebar del área; las de la dirección de calidad llevan sus `roles`, y Frappe
quita la entrada a quien no los tiene. **Una pantalla nueva de la capa va así: portada, bloque y entrada en el menú;
nunca un menú propio dentro de la vista.** El test vigila que cada bloque esté solo en su portada.

**Ancho de la portada de Auditoría (22-dic-2026, pedido de Alberto):** Frappe limita las portadas a 900 px
(`--page-max-width`) y el ancho completo es una preferencia de cada usuario, no de la portada. El script del bloque de
Auditoría cambia el `max-width` de la columna que lo contiene mientras está a la vista y lo devuelve al salir, porque
todas las portadas comparten esa columna. Es lo único del Desk que toca, no carga CSS ni JS global y, si Frappe cambia
esa clase, la portada vuelve a 900 px sin romperse. Vale para todas las pantallas de Auditoría y, desde la 1.27.0, para
«Evidencias por estándar» (`SGC Acreditacion Evidencias`), que es una matriz de cinco columnas;
no se extiende a otras portadas sin decidirlo.

**Al cambiar un fichero estándar, sube su `modified`.** El `migrate` solo reimporta una portada,
un menú, una guía, una cifra o un gráfico si el `modified` del fichero es posterior al de la base;
si no, lo salta en silencio. Pasó en la 1.7.13: los DocTypes y los filtros nuevos entraron, pero
6 portadas y 3 menús siguieron como antes en producción, con el filtro que contaba fichas sin fecha
incluido. Se arregló en la 1.7.14 subiendo la fecha.

## Qué no se hace

- Sobrescribir clases de Frappe (`override_doctype_class`) ni sus métodos de API
  (`override_whitelisted_methods`).
- Parchear el JavaScript del Desk o cargar JS/CSS global para cambiar cómo se ve Frappe.
- Crear o reescribir configuración con un script en cada `migrate` (`after_migrate`). El
  orquestador `sgc/setup/f_deploy_run_all.py` queda solo para lo que depende de cada
  institución y sale de su `site_config`.

Si algo no se puede hacer con lo nativo, se discute antes y se anota abajo como deuda con su
motivo. Lo que no está en la lista no entra.

## La capa de presentación (desde el 1-dic-2026)

**Dos capas, dos reglas.** Lo de arriba vale para el **núcleo**: pantallas, flujos, permisos,
avisos, menús y portadas del Desk. Eso sigue siendo 100 % nativo y se actualiza con un `migrate`.
Para **mostrar y gestionar los datos y los documentos** (tableros, evidencias, el inicio de cada
persona) se permite una **capa de presentación propia**, mejor que lo que da el Desk, siempre que
no frene las actualizaciones de Frappe, que tienen que seguir siendo rápidas y directas (decisión
de Alberto, 1-dic-2026).

**Por qué con reglas.** La SPA Vue que se retiró en agosto de 2026 fracasó porque rehacía lo que
el Desk ya resuelve: los botones del flujo, el modo de solo lectura, los permisos y las etiquetas
de los enlaces. Cada flujo nuevo destapaba otro hueco. Estas cuatro reglas evitan repetirlo:

1. **Solo habla con el núcleo por la API.** Lee y escribe con la API REST de Frappe
   (`/api/resource`, `/api/v2`) y con métodos propios en `sgc/api/v<n>/`. Esos métodos llevan
   versión en la ruta (`sgc.api.v1.…`) y cada uno tiene su prueba de contrato. Nada de leer la
   base de datos por otro camino.
2. **No rehace flujos ni permisos.** Un cambio de estado se hace con el flujo de Frappe
   (`frappe.model.workflow.apply_workflow`), y las acciones posibles se piden al servidor
   (`get_transitions`), no se deducen en el navegador. Los métodos de `sgc/api/` corren con los
   permisos de quien llama: sin `ignore_permissions` y sin escribir `workflow_state` a mano. Si la
   capa enseña algo que la persona no puede ver, el fallo es del servidor, que es quien decide.
3. **No toca el Desk.** Vive en su propia ruta (`/sgc/`, una página `www` con `website_route_rules`)
   y no carga nada dentro del Desk: ni JS ni CSS globales, ni bloques en las portadas.
4. **El Desk funciona sin ella.** Entrar al SGC sigue llevando al Desk (`/desk/sgc`). Si la capa
   falla o se retira, nadie pierde acceso a nada: todo lo que hace la capa se puede hacer en el Desk.

**Cómo se construye.**
- **Dónde:** el código fuente va en `presentacion/`, en la raíz del repo. No se llama `frontend/`,
  que era la SPA retirada, ni `capa`, que en el SGC es el flujo de acciones correctivas
  (`sgc/capa.py`).
- **Con qué:** Vue + Vite + Nuxt UI, con los tokens `--color-*` y los iconos `reicon-vue` del
  design system de SciBack (`sciback-design-system/canonico/`, con sus verificadores
  `verificar-stack.mjs` y `verificar-iconos.mjs`). No `frappe-ui`: trae su propia estética.
  Gráficos con **Apache ECharts** (el «adaptador validado por producto» del design system): es el
  motor que usan los gráficos nuevos del propio Frappe (`frappe-ui/charts`) y Frappe Insights, pero
  directo, con todos sus tipos (velocímetro, mapa de calor) y coloreado con los tokens. Siempre en
  tema claro, como el Desk.
- **Cómo se publica:** se compila dentro de la imagen del SGC, como Helpdesk, CRM y LMS. Misma
  sesión que el Desk (y el mismo inicio con la cuenta institucional), una sola imagen y el mismo
  `actualizar.sh`. Si la compilación falla, falla el CI, no producción.
- **Lo público, sin cuenta,** no va aquí: va en su propio contenedor, como el portal de procesos
  (`sgc-portal`).

**Dónde está cada pieza** (desde la 1.9.0, con el tablero de acreditación):

| Pieza | Fichero |
|---|---|
| Código de la capa | `presentacion/` (ver su `README.md`) |
| Página que la sirve, con la sesión del Desk | `sgc/www/sgc/` + `website_route_rules` `/sgc/<path>` |
| API | `sgc/api/v1/` (solo GET); contratos en `sgc/tests/test_api_v1_*.py` |
| Compilación en la imagen | etapa `presentacion` de `deploy/Dockerfile.overlay` |
| CI | trabajo «Capa de presentación» de `.github/workflows/tests.yml` |
| Entrada desde el Desk | atajo nativo (Workspace Shortcut de tipo URL) en la portada del área |

La API reutiliza los cálculos de los informes del Desk (`filas()`, `estandares_de()`): la capa y el Desk
dicen lo mismo porque leen de lo mismo.

## Deuda conocida (se reduce, no crece)

| Qué | Por qué existe |
|---|---|
| `override_doctype_class`: `File` → `FicheroSGC` | «Solo consulta en pantalla»: cerrar la descarga por URL directa |
| `override_whitelisted_methods`: `zip_files` | La misma regla para la descarga en lote |
| `override_whitelisted_methods`: `update_password`, `test_password_strength` | Exigencia de clases de caracteres en la contraseña (B4) |
| `app_include_js`: `latido_scheduler.js`, `soporte.js` | Aviso de scheduler parado y menú «Reportar un problema» |

## Cómo se vigila

`tests/test_politica_nativa.py` (en el CI, sin Frappe) falla si:

- aparece una sobrescritura, un JS global o un `after_migrate` fuera de la lista de arriba;
- el código de la app (fuera de pruebas y parches) crea Workspace, Workflow, Notification,
  Print Format, Role, Custom DocPerm, Number Card, Dashboard Chart, Sidebar, Custom Field,
  Property Setter o List Filter;
- una portada usa un bloque que no es nativo.
- la entrada del SGC deja de ser el Desk, o una ruta web propia no es la de la capa (`/sgc/`);
- un método de `sgc/api/` no lleva versión en su ruta, admite invitados, salta permisos, escribe
  `workflow_state` o no tiene prueba de contrato;
- el código de `presentacion/` llama a un método de Frappe que no está en la lista permitida,
  escribe `workflow_state` o depende de `frappe-ui`.

Las reglas de la capa ya están en la prueba aunque la capa todavía no exista: así muerde desde el
primer fichero.

Ampliar la deuda exige cambiar esa prueba y este documento en el mismo PR, con el motivo.

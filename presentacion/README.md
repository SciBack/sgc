# Capa de presentación del SGC

Vistas para **mostrar y gestionar datos y documentos** mejor que el Desk, sin tocar el núcleo. Las reglas
están en [`docs/desarrollo/nativo-frappe.md`](../docs/desarrollo/nativo-frappe.md), sección «La capa de
presentación», y las vigila `tests/test_politica_nativa.py`:

1. **Solo la API**: REST de Frappe y `sgc.api.v<n>` (cada método con su prueba de contrato).
2. **No rehace flujos ni permisos**: los decide el servidor.
3. **Ruta propia** (`/sgc/`), sin tocar el Desk.
4. **El Desk funciona sin ella**: cada vista enlaza a su equivalente en el Desk.

## Qué hay

| Ruta | Vista | API |
|---|---|---|
| `/sgc/acreditacion` | Avance de las autoevaluaciones: barra por programa con la línea de la evaluación externa, estándar más bajo, filtros por sede y estándar | `sgc.api.v1.acreditacion.tablero` |
| `/sgc/acreditacion/<autoevaluación>` | Avance por estándar de una autoevaluación | `sgc.api.v1.acreditacion.detalle` |

## Cómo está hecha

- **Stack del design system SciBack** (`sciback-design-system/canonico/stack.md`): Vue + Vite + Nuxt UI 4,
  Tailwind 4 con los tokens `--color-*`, iconos `reicon-vue`. Sin `frappe-ui`.
- **Tokens:** `src/estilos/sciback-core.css` y `src/estilos/marca.css` son copias de
  `canonico/tokens.css` y `instituciones/sciback/tokens.css` del design system. La marca de cada
  institución no va aquí: este repositorio es público.
- **Servida por Frappe:** Vite compila en `sgc/public/presentacion/` y la página `sgc/www/sgc/` (con la sesión
  del Desk) carga el módulo leyendo su manifest. Si no está compilada, la página lleva al Desk.
- **En la imagen:** la etapa `presentacion` de `deploy/Dockerfile.overlay` instala, compila y pasa los
  verificadores; si algo falla, la imagen no se construye.

## Trabajar en local

```bash
pnpm install
pnpm exec vite --mode demo   # http://localhost:5178 con datos inventados (dev/), sin Frappe
pnpm test                    # cliente de la API
pnpm build                   # compila en ../sgc/public/presentacion
pnpm verify:design           # stack e iconos del design system
```

Los datos de `dev/` son inventados: no se ponen datos de ninguna institución.

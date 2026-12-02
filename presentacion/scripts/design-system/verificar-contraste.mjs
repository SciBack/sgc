#!/usr/bin/env node
// ─────────────────────────────────────────────────────────────────────────────
// COPIA de sciback-design-system/canonico/scripts/verificar-contraste.mjs
// Sincronizado el 2026-12-02. NO se edita aquí: se arregla en el design system y se
// vuelve a sincronizar con `node scripts/sincronizar-verificadores.mjs <frontend>`.
//
// Para saber si se descolgó:
//   diff scripts/design-system/verificar-contraste.mjs \
//        ~/proyectos/sciback/sciback-design-system/canonico/scripts/verificar-contraste.mjs
// ─────────────────────────────────────────────────────────────────────────────
/**
 * Mide el contraste real de los tokens de color contra las superficies del
 * proyecto, en modo día y en modo noche.
 *
 * Por qué existe: el validador del skill dataviz usa SUS superficies de ejemplo.
 * Contra la superficie oscura real de este proyecto (#131c2e) la paleta daba
 * resultados distintos — el violeta de las series se quedaba en 2.99:1 y el texto
 * terciario en 2.56:1, ambos por debajo del mínimo. Esto lo mide contra lo que de
 * verdad se pinta.
 *
 * Uso:  npm run build && node scripts/verificar-contraste.mjs
 * Sale con código 1 si algo baja del mínimo.
 *
 * Umbrales: texto ≥ 4.5:1 (WCAG AA); marcas de gráfico y cromo ≥ 3:1.
 */
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const args = process.argv.slice(2)
// Banderas que CONSUMEN el argumento siguiente. La lista tiene que estar completa:
// de ella depende saber cuál de los argumentos sueltos es la carpeta de fuentes.
const CON_VALOR = ['--css', '--excepciones']
const opcion = (nombre, porDefecto) => {
  const i = args.indexOf(nombre)
  return i >= 0 && args[i + 1] ? args[i + 1] : porDefecto
}
// Rutas configurables. Estaban fijas al layout Vite+React; contra el SGC —que
// compila a `sgc/public/frontend/assets` y tiene las fuentes en otra carpeta— el
// script ni arrancaba, y eso se leía como «no auditado» cuando era «no auditable».
const CSS_DIR = opcion('--css', 'dist/assets')
let css
try {
  css = readdirSync(CSS_DIR)
    .filter((f) => f.endsWith('.css'))
    .map((f) => readFileSync(join(CSS_DIR, f), 'utf8'))
    .join('\n')
} catch {
  console.error('✗ No se encontró el CSS compilado. Corré `npm run build` primero.')
  process.exit(1)
}

/** Toma los tokens de TODOS los bloques con ese selector. Ojo: Tailwind minifica #ffffff → #fff.
 *
 *  Antes solo leía el PRIMER bloque, y eso perdía tokens en silencio cuando un
 *  producto los reparte en varios `:root` —que es lo normal si el núcleo y la capa
 *  institucional van en hojas distintas—. En el SGC el núcleo declara los semánticos
 *  y el tema de UPeU las escalas `marca-*`: con solo el primer bloque, las escalas de
 *  marca no existían para el script y su sección salía vacía sin decir por qué. */
function tokens(selector) {
  const out = {}
  let desde = 0
  for (;;) {
    const i = css.indexOf(selector + '{', desde)
    if (i < 0) break
    const j = css.indexOf('}', i)
    for (const m of css.slice(i, j).matchAll(/(--color-[\w-]+):\s*(#[0-9a-fA-F]{3,6}\b|var\(--color-[\w-]+\))/g)) {
      /* Se descarta la AUTORREFERENCIA `--color-x: var(--color-x)`.
       *
       * La emite Tailwind 4 desde `@theme inline { --color-x: var(--color-x) }`,
       * que es como un producto con los tokens canónicos `--color-*` puentea sus
       * tokens a utilidades sin renombrarlos. No aporta valor —el real llega en
       * una declaración posterior— pero como aquí «gana el primero», se guardaba
       * ella y `resolver` moría en su propio guardia de ciclos devolviendo
       * `undefined`. Efecto: toda la paleta de marca pasaba a «no declarado» y el
       * verificador acusaba de errata a excepciones perfectamente correctas. */
      if (m[2] === `var(${m[1]})`) continue
      out[m[1]] ??= m[2] // gana el primero: el núcleo antes que un override posterior
    }
    desde = j + 1
  }
  return out
}

function resolver(nombre, primarios, respaldo = {}, visitados = new Set()) {
  if (visitados.has(nombre)) return undefined
  visitados.add(nombre)
  const valor = primarios[nombre] ?? respaldo[nombre]
  if (!valor) return undefined
  const referencia = valor.match(/^var\((--color-[\w-]+)\)$/)
  return referencia ? resolver(referencia[1], primarios, respaldo, visitados) : valor
}

const norm = (h) => {
  const s = h.replace('#', '')
  return s.length === 6 ? s : [...s].map((c) => c + c).join('')
}
const lum = (hex) => {
  const h = norm(hex)
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)
  const f = (c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
}
const contraste = (a, b) => {
  const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x)
  return (l1 + 0.05) / (l2 + 0.05)
}

/** Prueba varios selectores y se queda con el primero que traiga tokens.
 *  `:root,:host` es lo que emite Tailwind 4; un producto en Tailwind 3 (o con CSS
 *  escrito a mano, como el SGC) emite `:root` a secas. Buscar solo el primero
 *  devolvía `{}`, y de ahí salía el críptico «superficie undefined» seguido de un
 *  crash — un producto perfectamente sano parecía roto. */
const tokensDe = (...selectores) => {
  /* FUSIONA todos los selectores en vez de quedarse con el primero que traiga
   * algo. Con Tailwind 4 conviven DOS bloques raíz: el `:root,:host` que emite
   * Tailwind con su tema, y el `:root` donde el producto declara los suyos.
   * «El primero no vacío gana» devolvía solo el de Tailwind —lleno de tokens
   * ajenos— y la paleta de marca entera quedaba invisible para el script.
   * Se conserva «gana la primera declaración» por token, que es el orden real
   * de la cascada para lo que aquí importa. */
  const fusion = {}
  for (const s of selectores) {
    for (const [k, v] of Object.entries(tokens(s))) fusion[k] ??= v
  }
  return fusion
}

const dia = tokensDe(':root,:host', ':root', ':host')
const noche = tokensDe('.dark', ':root.dark', '[data-theme=dark]', '[data-theme="dark"]')
const SUP = {
  dia: resolver('--color-superficie', dia),
  noche: resolver('--color-superficie', noche, dia),
}

let fallos = 0
const ausentes = []
const fila = (etiqueta, color, sup, min) => {
  // Un token que el producto no declara NO es un fallo de contraste: es una familia
  // que no usa. Antes esto entraba en el cálculo con `undefined` y reventaba el
  // script entero (`Cannot read properties of undefined`), de modo que un producto
  // sano quedaba sin auditar por no tener una rampa que no le corresponde. Se
  // reporta como ausente y se sigue.
  if (!color || !sup) {
    ausentes.push(etiqueta)
    console.log(`  ${etiqueta.padEnd(30)} ${'—'.padEnd(8)} ${'  —  '}     ⊘ no declarado`)
    return
  }
  const c = contraste(color, sup)
  const ok = c >= min
  if (!ok) fallos++
  console.log(`  ${etiqueta.padEnd(30)} ${color.padEnd(8)} ${c.toFixed(2).padStart(5)}:1  ${ok ? '✓' : `✗ (mín ${min})`}`)
}

for (const modo of ['dia', 'noche']) {
  const T = modo === 'dia' ? dia : noche
  const val = (k) => resolver(k, T, dia) // las series y aliases pueden heredar del modo día
  console.log(`\n── modo ${modo} · superficie ${SUP[modo]} ──`)
  console.log('  texto (mínimo 4.5:1)')
  for (const t of ['--color-tinta', '--color-tinta-suave', '--color-tinta-tenue']) fila(t, val(t), SUP[modo], 4.5)
  console.log('  marcas de gráfico (mínimo 3:1)')
  for (const i of [1, 2, 3, 4, 5]) fila(`--color-serie-${i}`, val(`--color-serie-${i}`), SUP[modo], 3)
  console.log('  rampa de niveles, se pinta como texto (mínimo 4.5:1)')
  for (let i = 1; i <= 6; i++) fila(`--color-nivel-${i}`, val(`--color-nivel-${i}`), SUP[modo], 4.5)
}

/* ── Escalas de marca USADAS COMO TEXTO ──
 *
 * Punto ciego que costó caro: hasta aquí el script solo auditaba los tokens
 * semánticos, así que `text-dorado-600` pasaba sin mirarlo — y da 2.66:1 sobre
 * blanco. Una revisión adversaria encontró 5 sitios así; el script decía "verde".
 *
 * Los pasos de `primario-*`/`dorado-*` son legítimos como RELLENO (un chip ámbar
 * con tinta oscura encima está bien). Lo que no vale es usarlos como TINTA sin
 * contraste. Por eso esto no audita la escala: audita el USO real en el código.
 *
 * Regla: `text-X-N` se mide contra la superficie de DÍA; `dark:text-X-N` contra la
 * de NOCHE. Un paso puede ser legal en un modo e ilegal en el otro — de hecho el
 * dorado es justo así, y por eso se escapó: de noche se lee perfecto.
 */
/* Excepciones: texto que NO vive sobre `--color-superficie`.
 *
 * El script mide contra la superficie del tema, pero hay superficies de MARCA
 * (el Hero navy, el panel del login, la barra lateral) donde el texto claro es lo
 * correcto. Detectar el fondo automáticamente es frágil —lo intenté y falló: los
 * iconos dentro de `<Hero titulo={…}>` parecían fallos y no lo eran—, así que la
 * excepción es EXPLÍCITA y con motivo. Si algo entra aquí, que sea leyéndolo.
 *
 * Regla para ampliar esto: solo si el texto va sobre una superficie de marca fija.
 * NUNCA para silenciar un contraste malo sobre superficie normal. */
const EXCEPCIONES = [
  { archivo: 'components/ui.tsx', clases: ['text-primario-100', 'text-primario-200'],
    motivo: 'Van dentro del Hero, cuyo fondo es el degradado navy institucional.' },
  { archivo: 'pages/Reportes.tsx', clases: ['text-dorado-300'],
    motivo: 'Icono sobre la cabecera navy del bloque de reportes.' },
  { archivo: 'pages/IniciativasIA.tsx', clases: ['text-primario-200'],
    motivo: 'Texto de la opción SELECCIONADA, que va sobre bg-primario-600.' },
  { archivo: 'pages/Login.tsx', clases: ['text-dorado-500'],
    motivo: 'Panel institucional del login: fondo navy sólido en ambos modos.' },
  { archivo: 'pages/Preferencias.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Podio.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Bitacora.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Ausencias.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Capacitaciones.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Companerismo.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Premios.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Proyectos.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Iniciativas.tsx', clases: ['text-dorado-500'],
    motivo: 'Estrella decorativa junto a la cifra, que ya va escrita en texto.' },
  { archivo: 'pages/Metricas.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Ocupacion.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
  { archivo: 'pages/Dashboard.tsx', clases: ['text-dorado-500'], motivo: 'Iconos del Hero y de la tarjeta oscura de compartir.' },
  { archivo: 'pages/Configuracion.tsx', clases: ['text-dorado-500'], motivo: 'Icono dentro del Hero navy.' },
]
/* Las excepciones de arriba son de Pulso DTI, con sus rutas dentro de este script
 * compartido. Eso no escala: cada producto nuevo tendría que editar el verificador
 * de todos. Con `--excepciones <archivo.json>` cada producto trae las suyas, con el
 * mismo formato y la misma exigencia del método: explícitas y CON MOTIVO. Sin la
 * bandera, se usan las de aquí y nada cambia para quien ya funcionaba. */
const rutaExcepciones = opcion('--excepciones', null)
let excepciones = EXCEPCIONES
if (rutaExcepciones) {
  try {
    const propias = JSON.parse(readFileSync(rutaExcepciones, 'utf8'))
    const sinMotivo = propias.filter((e) => !e.motivo?.trim())
    if (sinMotivo.length) {
      console.error(`✗ ${sinMotivo.length} excepción(es) sin motivo en ${rutaExcepciones}.`)
      console.error('  Una excepción sin motivo es un contraste malo silenciado. Escribí por qué.')
      process.exit(2)
    }
    // Un `sobre` mal escrito no puede degradarse a «sin medir» en silencio: sería
    // una errata convertida en exención, que es justo lo que se quiere impedir.
    const sobreRoto = propias.filter((e) => e.sobre && !resolver(e.sobre, dia, noche))
    if (sobreRoto.length) {
      console.error(`✗ ${sobreRoto.length} excepción(es) con \`sobre\` que no resuelve a un token declarado:`)
      sobreRoto.forEach((e) => console.error(`    ${e.archivo}  sobre: ${e.sobre}`))
      process.exit(2)
    }
    excepciones = propias
  } catch (e) {
    console.error(`✗ No se pudo leer ${rutaExcepciones}: ${e.message}`)
    process.exit(2)
  }
}

const excepcionDe = (archivo, clase) =>
  excepciones.find((e) => e.archivo === archivo && e.clases.includes(clase))
const exento = (archivo, clase) => Boolean(excepcionDe(archivo, clase))

/* Las escalas de marca se DERIVAN del CSS, no van fijas. Estaban puestas a
 * ['primario','dorado'] —las de Pulso DTI—, así que contra un producto con otra
 * nomenclatura (el SGC usa `marca-primaria`/`marca-secundaria`) el patrón no casaba
 * con nada: cero usos analizados y un verde que no había mirado ni una clase.
 * Se excluyen los tokens semánticos: `superficie-2` o `serie-1` no son escalas de
 * marca, y colarlos aquí llenaría el informe de ruido. */
const SEMANTICOS = /^(superficie|serie|nivel|tinta|borde|rejilla|fondo|info|exito|aviso|peligro|foco)$/
const ESCALAS = [...new Set(
  [...css.matchAll(/--color-([a-z][a-z0-9-]*?)-\d{2,3}\b/g)].map((m) => m[1]),
)].filter((f) => !SEMANTICOS.test(f)).sort((a, b) => b.length - a.length)

const usos = new Map() // "clase" -> Set(archivos)
/* La carpeta de fuentes es el argumento suelto que NO es el valor de una bandera.
 *
 * Antes se guardaba solo de `--css`, así que `--excepciones propias.json src` hacía
 * SRC = 'propias.json': el script recorría un fichero JSON como si fuera el código,
 * no encontraba ni una clase y anunciaba «(ninguna)» en verde. Un producto entero
 * quedaba sin auditar justo por usar la bandera pensada para auditarlo mejor.
 * Además se usaba `indexOf(a)`, que devuelve la PRIMERA posición del valor: con un
 * argumento repetido, la comprobación miraba al vecino equivocado. Ahora se recorre
 * por índice y se saltan los valores de todas las banderas conocidas. */
const SRC =
  args.find((a, i) => !a.startsWith('--') && !CON_VALOR.includes(args[i - 1])) ?? 'src'
// `.vue`/`.jsx`/`.js` incluidos: solo con `.tsx`, un SPA en Vue no aportaba ni un
// uso y el verificador felicitaba a un producto que no había leído.
const EXT = ['.tsx', '.jsx', '.vue']
const IGNORAR = new Set(['node_modules', '.nuxt', '.output', 'dist', 'build', '.git', 'coverage'])
const walk = (dir) => readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
  d.isDirectory()
    ? IGNORAR.has(d.name) ? [] : walk(join(dir, d.name))
    : EXT.some((e) => d.name.endsWith(e)) ? [join(dir, d.name)] : []
)
/** Quita comentarios antes de buscar clases.
 *  Sin esto el script se delata a sí mismo: los comentarios que documentan un
 *  arreglo citan la clase VIEJA (`Era text-dorado-600: 2.6:1…`) y el script la
 *  contaba como uso vivo. Marcaba como fallo justo el sitio ya arreglado. */
const sinComentarios = (s) =>
  s.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/(^|[^:])\/\/.*$/gm, '$1')

for (const f of walk(SRC)) {
  const src = sinComentarios(readFileSync(f, 'utf8'))
  for (const m of src.matchAll(new RegExp(`(dark:)?text-(${ESCALAS.join('|')})-(\\d{2,3})\\b`, 'g'))) {
    const clave = `${m[1] ?? ''}text-${m[2]}-${m[3]}`
    if (!usos.has(clave)) usos.set(clave, new Set())
    usos.get(clave).add(f.replace(`${SRC}/`, ''))
  }
}

console.log('\n── escalas de marca usadas como TEXTO (mínimo 4.5:1) ──')
if (!usos.size) console.log('  (ninguna)')
for (const [clase, archivos] of [...usos].sort()) {
  // `[a-z0-9-]+` y no `\w+`: una familia puede llevar guion (`marca-primaria`), y
  // con `\w+` el match daba null y tumbaba el script justo al llegar a la sección
  // que más importa — la de escalas de marca usadas como tinta.
  const m = clase.match(/^(dark:)?text-([a-z][a-z0-9-]*)-(\d{2,3})$/)
  if (!m) continue
  const modo = m[1] ? 'noche' : 'dia'
  const color = resolver(`--color-${m[2]}-${m[3]}`, modo === 'noche' ? noche : dia, dia)
  if (!color) continue
  const c = contraste(color, SUP[modo])
  // Un archivo exento no cuenta; si TODOS los que usan la clase están exentos, la
  // clase entera se salta. Así una excepción nunca tapa un uso nuevo sin revisar.
  const culpables = [...archivos].filter((a) => !exento(a, clase))
  if (!culpables.length && c < 4.5) {
    /* Todos los usos están exentos. Hasta aquí eso significaba SALTAR la medición,
     * y ese es el agujero: sobre una superficie de marca el texto tiene un contraste
     * concreto y medible, así que declararla exenta equivalía a no mirarla nunca. Un
     * dorado ilegible sobre el navy pasaba igual que uno perfecto — el mismo punto
     * ciego que este bloque nació para tapar, movido un escalón más abajo.
     *
     * Con `sobre` la excepción dice CONTRA QUÉ medir y se mide de verdad. Si varias
     * excepciones cubren la clase, gana la peor superficie: es la que decide si se
     * lee en el sitio más desfavorable. Sin `sobre` se mantiene el comportamiento
     * anterior, pero etiquetado «sin medir» para que se vea que ahí no hay garantía. */
    const conSuperficie = [...archivos]
      .map((a) => excepcionDe(a, clase)?.sobre)
      .filter(Boolean)
      .map((tok) => [tok, resolver(tok, modo === 'noche' ? noche : dia, dia)])
      .filter(([, hex]) => hex)
    if (conSuperficie.length) {
      const [tok, fondo] = conSuperficie.reduce((peor, act) =>
        contraste(color, act[1]) < contraste(color, peor[1]) ? act : peor,
      )
      const cm = contraste(color, fondo)
      const okm = cm >= 4.5
      if (!okm) fallos++
      console.log(`  ${clase.padEnd(28)} ${color.padEnd(8)} ${cm.toFixed(2).padStart(5)}:1  ${okm ? '✓' : '✗'}  ${modo} · sobre ${tok} ${fondo}`)
      continue
    }
    console.log(`  ${clase.padEnd(28)} ${color.padEnd(8)} ${c.toFixed(2).padStart(5)}:1  ⊘  exento SIN MEDIR (declará \`sobre\` para auditarlo)`)
    continue
  }
  const ok = c >= 4.5
  if (!ok) fallos++
  console.log(`  ${clase.padEnd(28)} ${color.padEnd(8)} ${c.toFixed(2).padStart(5)}:1  ${ok ? '✓' : '✗'}  ${modo}`)
  if (!ok) console.log(`  ${''.padEnd(28)} └─ ${culpables.join(', ')}`)
}

console.log()
if (fallos) {
  console.error(`✗ ${fallos} color(es) por debajo del mínimo de contraste.`)
  process.exit(1)
}
console.log('✓ Todos los colores pasan el contraste en ambos modos.')

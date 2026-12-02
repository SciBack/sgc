#!/usr/bin/env node
// ─────────────────────────────────────────────────────────────────────────────
// COPIA de sciback-design-system/canonico/scripts/verificar-clases-color.mjs
// Sincronizado el 2026-12-02. NO se edita aquí: se arregla en el design system y se
// vuelve a sincronizar con `node scripts/sincronizar-verificadores.mjs <frontend>`.
//
// Para saber si se descolgó:
//   diff scripts/design-system/verificar-clases-color.mjs \
//        ~/proyectos/sciback/sciback-design-system/canonico/scripts/verificar-clases-color.mjs
// ─────────────────────────────────────────────────────────────────────────────
/**
 * Verifica que toda clase de color de marca usada en el código EXISTA de verdad
 * en el CSS compilado.
 *
 * Por qué hace falta: Tailwind solo genera una utilidad si el paso existe en
 * @theme. Si alguien escribe `dark:text-primario-300` y ese paso no está
 * declarado, la clase no se genera, el estilo se pierde EN SILENCIO y el texto
 * puede quedar ilegible en modo noche. `tsc` no valida clases de Tailwind, así
 * que un type-check limpio no protege de esto.
 *
 * Uso:  npm run build && node scripts/verificar-clases-color.mjs [src] [--css <dir>]
 *   src        carpeta de fuentes (por defecto `src`)
 *   --css DIR  carpeta del CSS compilado (por defecto `dist/assets`)
 *
 * Sale con código 1 si alguna clase usada no se genera.
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs'
import { join } from 'node:path'

const args = process.argv.slice(2)
const opcion = (nombre, porDefecto) => {
  const i = args.indexOf(nombre)
  return i >= 0 && args[i + 1] ? args[i + 1] : porDefecto
}
// Rutas configurables: estaban fijas a `src` y `dist/assets`, o sea al layout de un
// Vite+React estándar. El SGC compila a `sgc/public/frontend/assets` y el script ni
// arrancaba — no porque el producto estuviera mal, sino porque no se le podía apuntar.
// La carpeta de fuentes es el argumento suelto que NO es el valor de una bandera.
// Se recorre por índice y se comprueba contra la lista de banderas con valor:
// `indexOf(a)` devuelve la PRIMERA posición del valor, así que con un argumento
// repetido miraba al vecino equivocado. Mismo defecto corregido en
// verificar-contraste.mjs, donde además dejaba un producto entero sin auditar.
const CON_VALOR = ['--css']
const SRC = args.find((a, i) => !a.startsWith('--') && !CON_VALOR.includes(args[i - 1])) ?? 'src'
const CSS_DIR = opcion('--css', 'dist/assets')
const IGNORAR = new Set(['node_modules', '.nuxt', '.output', 'dist', 'build', '.git', 'coverage'])
// El prefijo de variante admite corchetes (`has-[:focus-visible]:`, `[&>svg]:`,
// `supports-[...]:`). Sin esto, el patrón capturaba la utilidad PELADA y buscaba
// `.ring-primario-500\/40` — que con razón no existe, porque Tailwind solo genera
// la versión con variante. Eso daba un falso positivo sobre un token sano.
const VARIANTE = String.raw`(?:[a-z-]+(?:\[[^\]\s]*\])?:)*`

function archivos(dir, ext, acc = []) {
  for (const e of readdirSync(dir)) {
    if (IGNORAR.has(e)) continue
    const p = join(dir, e)
    if (statSync(p).isDirectory()) archivos(p, ext, acc)
    else if (ext.some((x) => p.endsWith(x))) acc.push(p)
  }
  return acc
}

let css = ''
try {
  const hojas = readdirSync(CSS_DIR).filter((f) => f.endsWith('.css'))
  if (hojas.length === 0) throw new Error('sin CSS')
  css = hojas.map((f) => readFileSync(join(CSS_DIR, f), 'utf8')).join('\n')
} catch {
  console.error(`✗ No se encontró el CSS compilado en "${CSS_DIR}".`)
  console.error('  Corré `npm run build` primero, o apuntá la carpeta con --css <dir>.')
  process.exit(1)
}

// Las familias se DERIVAN del CSS compilado en vez de estar fijas. Antes eran
// ['primario','dorado','lateral'], que son las de los productos React: contra un
// producto con otra nomenclatura —el SGC usa `marca-primaria`— el patrón no casaba
// con nada y el verificador daba verde sin haber comprobado una sola clase.
const familias = [...new Set(
  [...css.matchAll(/--color-([a-z][a-z0-9-]*?)-\d{2,3}\b/g)].map((m) => m[1]),
)].sort((a, b) => b.length - a.length) // las largas primero: `marca-primaria` antes que `marca`

if (!familias.length) {
  console.error(`✗ No se encontró ninguna familia --color-<familia>-<paso> en ${CSS_DIR}.`)
  process.exit(1)
}

const PATRON = new RegExp(
  String.raw`(?<![\w-])(${VARIANTE}(?:bg|text|border|ring|from|to|via)-(?:${familias.join('|')})-\d{2,3}(?:\/\d{1,3})?)`,
  'g',
)

if (!existsSync(SRC)) {
  console.error(`✗ No existe la carpeta de fuentes "${SRC}".`)
  process.exit(2)
}

const usadas = new Map()
// `.vue` y `.js` incluidos: sin ellos, un SPA en Vue no aportaba NI UNA clase al
// análisis y el verificador felicitaba a un producto que no había mirado.
for (const f of archivos(SRC, ['.tsx', '.ts', '.jsx', '.js', '.vue'])) {
  const txt = readFileSync(f, 'utf8')
  for (const m of txt.matchAll(PATRON)) {
    if (!usadas.has(m[1])) usadas.set(m[1], new Set())
    usadas.get(m[1]).add(f)
  }
}

const escapar = (c) => '.' + c.replace(/[:/.[\]&>]/g, (ch) => '\\' + ch)
const faltan = [...usadas.entries()].filter(([c]) => !css.includes(escapar(c)))

/* ── Pasos claros de marca usados como FONDO (método §1.5) ────────────────────
 *
 * La institución declara su escala de marca UNA SOLA VEZ: el bloque `.dark` del
 * núcleo redefine neutros, estados y series, pero NO la marca. Así que un
 * `bg-marca-primaria-50` sigue siendo casi blanco sobre el fondo negro.
 *
 * Esto NO lo puede ver un verificador de contraste: en el SGC daba 10.97:1
 * —tinta navy sobre casi blanco— y aun así eran 14 parches luminosos flotando
 * en modo oscuro. El contraste era correcto; lo que fallaba era la integración
 * con el tema. Por eso se comprueba aquí y no allí.
 *
 * Se avisa, no se falla: el §1.5 admite superficies deliberadamente ciegas al
 * tema (el hero navy, el panel del login), y esas son legítimas. Lo que no
 * puede pasar es que nadie lo haya mirado. */
const PASOS_CLAROS = /-(50|100)$/
const fondosDeMarca = [...usadas.entries()].filter(([c]) => {
  const limpia = c.replace(/^(?:[a-z-]+(?:\[[^\]\s]*\])?:)*/, '').replace(/\/\d{1,3}$/, '')
  return /^(?:bg|from|to|via)-/.test(limpia) && PASOS_CLAROS.test(limpia)
})

if (fondosDeMarca.length) {
  console.warn(`\n⚠ ${fondosDeMarca.length} superficie(s) con un paso claro de la marca:`)
  for (const [c, files] of fondosDeMarca.sort()) {
    console.warn(`   ${c}`)
    for (const f of files) console.warn(`      ← ${f}`)
  }
  console.warn('  La escala de marca NO conmuta con el tema: en modo oscuro esto queda claro.')
  console.warn('  Derivá la superficie contra la del tema (método §1.5):')
  console.warn('    color-mix(in srgb, var(--color-<marca>-500) 10%, var(--color-superficie))')
  console.warn('  Si es una superficie de marca FIJA a propósito, dejá el comentario que lo diga.\n')
}

/* Cero clases analizadas NO es un aprobado: es que no se miró nada.
 *
 * El propio historial de este script está lleno de esa trampa —las familias
 * fijas a las de un producto React, el patrón sin `.vue`— y en los dos casos el
 * síntoma fue idéntico: «✓ 0 clases verificadas», verde impecable sobre un
 * producto sin auditar. Ahora lo dice en voz alta.
 *
 * No falla, porque hay productos que legítimamente no usan escalas de marca en
 * clases (el RIMS las lleva por Mantine). Pero un cero merece una mirada. */
if (usadas.size === 0) {
  console.warn(`⚠ Ninguna clase de color de marca encontrada en "${SRC}".`)
  console.warn(`  Familias detectadas en el CSS: ${familias.slice(0, 6).join(', ')}${familias.length > 6 ? '…' : ''}`)
  console.warn('  Si el producto SÍ usa clases de marca, el patrón no está casando')
  console.warn('  y este verde no significa nada: revisá la nomenclatura o la ruta.')
}

if (faltan.length === 0) {
  console.log(`✓ ${usadas.size} clases de color de marca verificadas: todas se generan.`)
  if (fondosDeMarca.length) console.log(`  (con ${fondosDeMarca.length} aviso(s) de superficie)`)
  process.exit(0)
}

console.error(`✗ ${faltan.length} clase(s) usadas que NO se generan (falta el paso en @theme de index.css):\n`)
for (const [c, files] of faltan.sort()) {
  console.error(`   ${c}`)
  for (const f of files) console.error(`      ← ${f}`)
}
console.error('\n  Arreglo: agregá el paso faltante al @theme, o usá uno que exista.')
process.exit(1)

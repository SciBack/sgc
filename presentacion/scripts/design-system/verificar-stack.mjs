#!/usr/bin/env node
// ─────────────────────────────────────────────────────────────────────────────
// COPIA de sciback-design-system/canonico/scripts/verificar-stack.mjs
// Sincronizado el 2026-12-02. NO se edita aquí: se arregla en el design system y se
// vuelve a sincronizar con `node scripts/sincronizar-verificadores.mjs <frontend>`.
//
// Para saber si se descolgó:
//   diff scripts/design-system/verificar-stack.mjs \
//        ~/proyectos/sciback/sciback-design-system/canonico/scripts/verificar-stack.mjs
// ─────────────────────────────────────────────────────────────────────────────
/**
 * Verifica que un producto use el stack de la casa y no otra librería de componentes.
 *
 * Por qué hace falta: el documento describía el stack desde el 20-jul-2026 y admitía
 * «ambos caminos». Medido el 27-jul, NINGÚN producto lo cumplía entero — el RIMS iba
 * con Mantine y tokens `--sb-*`, QuipuQ con Radix pero tokens propios `--qq-*`. Una
 * política que solo vive en un `.md` la incumple todo el mundo de buena fe, porque
 * nadie relee el manual antes de instalar un paquete.
 *
 * Lo que mira, en este orden:
 *   1. librerías de componentes ajenas (Mantine, MUI, Ant, Chakra…) — error
 *   2. Tailwind presente — error si falta
 *   3. contrato mínimo de tokens canónicos — error si falta
 *   4. tokens propios `--xx-*` — aviso con su cuenta
 *
 * Uso:  node scripts/verificar-stack.mjs <ruta-del-producto> [--permitir-legado mantine]
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'

const AJENAS = {
  '@mantine/core': 'Mantine',
  '@mui/material': 'MUI',
  antd: 'Ant Design',
  '@chakra-ui/react': 'Chakra',
  'react-bootstrap': 'React-Bootstrap',
  '@blueprintjs/core': 'Blueprint',
}
const EXIGIDAS = ['tailwindcss']
const TOKENS_EXIGIDOS = [
  '--font-sans',
  '--color-fondo',
  '--color-superficie',
  '--color-tinta',
  '--color-accion',
  '--radius-control',
  '--radius-panel',
  '--radius-overlay',
  '--shadow-floating',
  '--ease-out',
  '--size-control',
]

const IGNORAR = new Set(['node_modules', '.nuxt', '.output', 'dist', 'build', '.git', '.astro', 'coverage'])
const EXT = ['.ts', '.tsx', '.js', '.jsx', '.css']

function archivos(dir, acc = []) {
  for (const entrada of readdirSync(dir)) {
    if (IGNORAR.has(entrada)) continue
    const ruta = join(dir, entrada)
    const info = statSync(ruta)
    if (info.isDirectory()) archivos(ruta, acc)
    else if (EXT.some((e) => entrada.endsWith(e))) acc.push(ruta)
  }
  return acc
}

function paquete(dir) {
  for (const candidato of [join(dir, 'package.json'), join(dir, '..', 'package.json')]) {
    if (existsSync(candidato)) {
      const json = JSON.parse(readFileSync(candidato, 'utf8'))
      return { ruta: candidato, deps: { ...json.dependencies, ...json.devDependencies } }
    }
  }
  return null
}

function cssConImports(ruta, vistos = new Set()) {
  const absoluta = resolve(ruta)
  if (vistos.has(absoluta) || !existsSync(absoluta)) return ''
  vistos.add(absoluta)
  const contenido = readFileSync(absoluta, 'utf8')
  let reunido = contenido
  for (const [, importado] of contenido.matchAll(/@import\s+["']([^"']+\.css)["']/g)) {
    if (!importado.startsWith('.')) continue
    reunido += `\n${cssConImports(resolve(dirname(absoluta), importado), vistos)}`
  }
  return reunido
}

const raiz = process.argv[2]
const legadoPermitido = (() => {
  const i = process.argv.indexOf('--permitir-legado')
  return i >= 0 ? (process.argv[i + 1] ?? '').toLowerCase() : ''
})()

if (!raiz || !existsSync(raiz)) {
  console.error('uso: node scripts/verificar-stack.mjs <ruta-del-producto> [--permitir-legado mantine]')
  process.exit(2)
}

const pkg = paquete(raiz)
const problemas = []
const avisos = []

if (pkg) {
  for (const [dep, nombre] of Object.entries(AJENAS)) {
    if (!pkg.deps[dep]) continue
    // El legado se permite por nombre explícito y SOLO durante una migración con plan.
    if (legadoPermitido && nombre.toLowerCase().includes(legadoPermitido)) {
      avisos.push(`${nombre} sigue instalado como legado — la migración no ha terminado`)
    } else {
      problemas.push(`${pkg.ruta}: usa ${nombre}; la casa es shadcn/ui (ui.shadcn.com)`)
    }
  }
  for (const dep of EXIGIDAS) {
    if (!pkg.deps[dep]) problemas.push(`${pkg.ruta}: falta ${dep}, que es la capa de estilos de la casa`)
  }
  const usaNuxtOVue = Boolean(pkg.deps.nuxt || pkg.deps.vue)
  const usaReact = Boolean(pkg.deps.react)
  if (usaNuxtOVue && !usaReact && !pkg.deps['@nuxt/ui']) {
    problemas.push(`${pkg.ruta}: un producto Vue debe usar @nuxt/ui`)
  }
  if (usaReact) {
    const tieneRadix = Object.keys(pkg.deps).some((dep) => dep === 'radix-ui' || dep.startsWith('@radix-ui/'))
    const tieneRegistroShadcn = existsSync(join(raiz, 'components.json'))
    if (!tieneRadix && !tieneRegistroShadcn) {
      avisos.push(`${pkg.ruta}: React detectado, pero no se encontró components.json ni Radix; confirma que usa shadcn/ui`)
    }
  }
}

// Tokens: los canónicos son los de `canonico/tokens.css`, y se llaman `--color-*`
// porque es el espacio de nombres que Tailwind 4 convierte en utilidades (`bg-fondo`,
// `text-tinta`). Un prefijo propio significa que el producto se hizo su propio sistema
// y ya no comparte nada con los demás, que es como QuipuQ acabó con `--qq-*`
// cumpliendo el stack y sin cumplir el diseño.
//
// CORREGIDO el 28-jul-2026. La versión anterior decía «los canónicos son --sb-*» y
// dejaba pasar ese prefijo sin mirar. `--sb-*` no está definido en NINGÚN sitio del
// design system: es un nombre que el RIMS se inventó, con sus propios hexes, exactamente
// igual que QuipuQ con `--qq-*`. Es decir, el verificador daba por bueno al RIMS por el
// nombre del prefijo, no por su origen — el fallo que este script existe para evitar.
// Además el patrón `[a-z]{2,4}` no podía ni capturar `color`, así que los tokens buenos
// eran invisibles para él.
const CANONICO = 'color'
// Espacios de nombres de `@theme` que define el propio Tailwind: no son invención del
// producto, son la forma documentada de configurar fuentes, tamaños y demás.
const TAILWIND = new Set([
  'font', 'text', 'spacing', 'radius', 'shadow', 'breakpoint', 'container',
  'tracking', 'leading', 'ease', 'animate', 'blur', 'perspective', 'aspect', 'tw',
  'duration', 'size', 'space',
])
// Prefijos de otras librerías presentes por convivencia, no por decisión de diseño.
// Nuxt UI necesita su espacio `--ui-*`; el adaptador canónico lo alimenta desde
// `--color-*`, no representa un segundo sistema de decisión.
const AJENOS_TOLERADOS = new Set(['mantine', 'radix', 'ui'])

const propios = new Map()
let cssAcumulado = ''
for (const ruta of archivos(raiz)) {
  const contenido = readFileSync(ruta, 'utf8')
  if (ruta.endsWith('.css')) cssAcumulado += `\n${cssConImports(ruta)}`
  for (const [, prefijo] of contenido.matchAll(/--([a-z]{2,}?)-[a-z][\w-]*\s*:/g)) {
    if (prefijo === CANONICO || TAILWIND.has(prefijo) || AJENOS_TOLERADOS.has(prefijo)) continue
    propios.set(prefijo, (propios.get(prefijo) ?? 0) + 1)
  }
}
if (cssAcumulado) {
  for (const token of TOKENS_EXIGIDOS) {
    if (!cssAcumulado.includes(`${token}:`)) {
      problemas.push(`${raiz}: falta el token canónico ${token}`)
    }
  }
}
for (const [prefijo, n] of propios) {
  if (n >= 5) avisos.push(`${n} tokens propios --${prefijo}-* : los canónicos son --color-*`)
}

for (const aviso of avisos) console.warn(`stack: aviso — ${aviso}`)

if (problemas.length) {
  console.error(`stack: ${problemas.length} incumplimiento(s):`)
  for (const p of problemas) console.error(`- ${p}`)
  process.exit(1)
}

console.log(`stack: OK${avisos.length ? ` — con ${avisos.length} aviso(s)` : ''}`)
process.exit(0)

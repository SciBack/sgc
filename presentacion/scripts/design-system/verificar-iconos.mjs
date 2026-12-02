#!/usr/bin/env node
// ─────────────────────────────────────────────────────────────────────────────
// COPIA de sciback-design-system/canonico/scripts/verificar-iconos.mjs
// Sincronizado el 2026-12-02. NO se edita aquí: se arregla en el design system y se
// vuelve a sincronizar con `node scripts/sincronizar-verificadores.mjs <frontend>`.
//
// Para saber si se descolgó:
//   diff scripts/design-system/verificar-iconos.mjs \
//        ~/proyectos/sciback/sciback-design-system/canonico/scripts/verificar-iconos.mjs
// ─────────────────────────────────────────────────────────────────────────────
/**
 * Verifica una sola familia visual: Reicon.
 *
 * El paquete cambia por framework (`reicon-vue` o `reicon-react`), pero la familia no.
 * Nuxt UI recibe los componentes mediante slots; declarar una colección Iconify directa
 * introduce otro lenguaje visual y falla.
 *
 * Uso: node verificar-iconos.mjs <ruta-del-producto> [--sin-legado]
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'

const CASA = ['reicon-react', 'reicon-vue']
const LEGADO = ['lucide-react', 'lucide-vue-next']
const PROHIBIDOS = [
  '@nuxt/icon',
  '@iconify/react',
  '@iconify/vue',
  '@tabler/icons-react',
  '@tabler/icons-vue',
  'react-icons',
  '@heroicons/react',
  '@heroicons/vue',
  '@phosphor-icons/react',
  '@ant-design/icons',
  'react-feather',
]
const PREFIJOS_PROHIBIDOS = ['hugeicons', 'tabler', 'mdi', 'heroicons', 'ph']
const IGNORAR = new Set(['node_modules', '.nuxt', '.output', 'dist', 'build', '.git', 'coverage'])
const EXTENSIONES = ['.ts', '.tsx', '.js', '.jsx', '.vue', '.svelte']

function archivos(dir, acc = []) {
  for (const entrada of readdirSync(dir)) {
    if (IGNORAR.has(entrada)) continue
    const ruta = join(dir, entrada)
    const info = statSync(ruta)
    if (info.isDirectory()) archivos(ruta, acc)
    else if (EXTENSIONES.some((extension) => entrada.endsWith(extension))) acc.push(ruta)
  }
  return acc
}

function importa(contenido, dependencia) {
  const escapado = dependencia.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return new RegExp(
    String.raw`(?:from\s*|import\s*\(\s*|require\(\s*)['"]${escapado}(?:/[^'"]*)?['"]`,
  ).test(contenido)
}

function paquete(dir) {
  for (const candidato of [join(dir, 'package.json'), join(dir, '..', 'package.json')]) {
    if (!existsSync(candidato)) continue
    const json = JSON.parse(readFileSync(candidato, 'utf8'))
    return { ruta: candidato, deps: { ...json.dependencies, ...json.devDependencies } }
  }
  return null
}

const raiz = process.argv[2]
const sinLegado = process.argv.includes('--sin-legado')
if (!raiz || !existsSync(raiz)) {
  console.error('uso: node verificar-iconos.mjs <ruta-del-producto> [--sin-legado]')
  process.exit(2)
}

const errores = []
const usosLegado = []
let usosCasa = 0

for (const ruta of archivos(raiz)) {
  const contenido = readFileSync(ruta, 'utf8')

  for (const dependencia of CASA) {
    if (importa(contenido, dependencia)) usosCasa += 1
  }
  for (const dependencia of LEGADO) {
    if (importa(contenido, dependencia)) usosLegado.push(`${ruta}: importa ${dependencia}`)
  }
  for (const dependencia of PROHIBIDOS) {
    if (importa(contenido, dependencia)) errores.push(`${ruta}: importa ${dependencia}`)
  }

  const clasesLucide = contenido.match(/\b(?:i-)?lucide(?::|-)[a-z0-9-]+\b/g) ?? []
  if (clasesLucide.length) {
    usosLegado.push(`${ruta}: ${clasesLucide.length} referencia(s) Lucide`)
  }
  for (const prefijo of PREFIJOS_PROHIBIDOS) {
    const referencias =
      contenido.match(new RegExp(String.raw`\b(?:i-)?${prefijo}(?::|-)[a-z0-9-]+\b`, 'g')) ?? []
    if (referencias.length) {
      errores.push(`${ruta}: ${referencias.length} referencia(s) ${prefijo}`)
    }
  }
}

const pkg = paquete(raiz)
if (pkg) {
  const dependencias = Object.keys(pkg.deps)
  if (!CASA.some((dependencia) => pkg.deps[dependencia])) {
    errores.push(`${pkg.ruta}: falta reicon-vue o reicon-react`)
  }

  for (const dependencia of dependencias) {
    if (dependencia.startsWith('@iconify-json/')) {
      errores.push(`${pkg.ruta}: declara una colección Iconify (${dependencia})`)
    }
    if (PROHIBIDOS.includes(dependencia)) errores.push(`${pkg.ruta}: declara ${dependencia}`)
    if (LEGADO.includes(dependencia)) usosLegado.push(`${pkg.ruta}: declara ${dependencia}`)
  }
}

if (usosLegado.length && sinLegado) {
  errores.push(...usosLegado.map((linea) => `${linea} (legado no permitido)`))
}

if (errores.length) {
  console.error(`iconos: ${errores.length} incumplimiento(s); la familia canónica es Reicon:`)
  for (const error of errores.slice(0, 30)) console.error(`- ${error}`)
  if (errores.length > 30) console.error(`  … y ${errores.length - 30} más`)
  process.exit(1)
}

if (usosLegado.length) {
  console.warn(`iconos: aviso — ${usosLegado.length} uso(s) de Lucide; con --sin-legado fallan.`)
}
console.log(`iconos: OK — ${usosCasa} fichero(s) con Reicon`)

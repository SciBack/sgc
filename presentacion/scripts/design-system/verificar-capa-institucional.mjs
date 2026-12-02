#!/usr/bin/env node
// ─────────────────────────────────────────────────────────────────────────────
// COPIA de sciback-design-system/canonico/scripts/verificar-capa-institucional.mjs
// Sincronizado el 2026-12-02. NO se edita aquí: se arregla en el design system y se
// vuelve a sincronizar con `node scripts/sincronizar-verificadores.mjs <frontend>`.
//
// Para saber si se descolgó:
//   diff scripts/design-system/verificar-capa-institucional.mjs \
//        ~/proyectos/sciback/sciback-design-system/canonico/scripts/verificar-capa-institucional.mjs
// ─────────────────────────────────────────────────────────────────────────────

import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

/* Este verificador toma FICHEROS de tema, mientras que los otros cuatro toman la
 * carpeta de fuentes. Esa asimetría se pagaba con un volcado de pila de Node
 * (`EISDIR`) que se lee como «el verificador está roto» cuando en realidad estaba
 * bien invocado al revés. Ahora acepta las dos formas: si le das una carpeta,
 * busca los temas dentro; y cualquier fallo sale como mensaje, no como excepción. */
const entradas = process.argv.slice(2)
if (!entradas.length) {
  console.error('Uso: node verificar-capa-institucional.mjs <tema.css | carpeta> [...]')
  process.exit(2)
}

// Carpetas que nunca contienen la capa institucional de ESTE producto. Sin esto la
// búsqueda entra en `node_modules` y audita temas de terceros como si fueran
// nuestros: un fallo prestado que nadie puede arreglar desde este repo.
const IGNORAR = new Set(['node_modules', '.git', 'dist', 'build', '.next', 'coverage'])

const buscarTemas = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((d) => {
    const ruta = join(dir, d.name)
    if (d.isDirectory()) return IGNORAR.has(d.name) ? [] : buscarTemas(ruta)
    // Un tema institucional es un .css bajo `themes/`. Recoger todo .css metería el
    // núcleo de SciBack en el análisis, y el núcleo SÍ debe declarar los semánticos:
    // lo daría por infractor cuando es justo quien manda.
    return d.name.endsWith('.css') && /(^|[/\\])themes[/\\]/.test(ruta) ? [ruta] : []
  })

const archivos = []
for (const entrada of entradas) {
  let st
  try {
    st = statSync(resolve(entrada))
  } catch {
    console.error(`✗ No existe: ${entrada}`)
    process.exit(2)
  }
  if (st.isDirectory()) {
    const hallados = buscarTemas(resolve(entrada))
    if (!hallados.length) {
      console.error(`✗ Sin temas en ${entrada}: se esperaba algún .css bajo una carpeta \`themes/\`.`)
      process.exit(2)
    }
    archivos.push(...hallados)
  } else {
    archivos.push(entrada)
  }
}

const coloresPermitidos = [
  /^--color-marca-primaria(?:-|$)/,
  /^--color-marca-secundaria(?:-|$)/,
  /^--color-marca-texto$/,
  /^--color-sobre-marca-(?:primaria|secundaria)$/,
]
const prefijosProhibidos = [
  '--font-', '--radius-', '--shadow-', '--spacing-', '--breakpoint-', '--ease-', '--animate-',
]
const excepcionesDeIdentidad = new Set(['--font-marca-display'])
const obligatorios = [
  '--color-marca-primaria-500',
  '--color-marca-primaria-600',
  '--color-marca-primaria-700',
  '--color-marca-texto',
  '--color-sobre-marca-primaria',
]
const errores = []
const faltantes = []

for (const archivo of archivos) {
  const declarados = new Set()
  readFileSync(resolve(archivo), 'utf8').split(/\r?\n/).forEach((linea, indice) => {
    const match = linea.match(/^\s*(--[\w-]+)\s*:/)
    if (!match) return
    const token = match[1]
    declarados.add(token)
    const colorAjeno = token.startsWith('--color-') && !coloresPermitidos.some((p) => p.test(token))
    const disenoAjeno = !excepcionesDeIdentidad.has(token)
      && prefijosProhibidos.some((prefijo) => token.startsWith(prefijo))
    if (colorAjeno || disenoAjeno) errores.push(`${archivo}:${indice + 1}  ${token}`)
  })
  obligatorios
    .filter((token) => !declarados.has(token))
    .forEach((token) => faltantes.push(`${archivo}  ${token}`))
}

if (errores.length) {
  console.error('✗ La capa institucional redefine responsabilidades de SciBack Core:')
  errores.forEach((error) => console.error(`  ${error}`))
  process.exit(1)
}
if (faltantes.length) {
  console.error('✗ La capa institucional no satisface el contrato mínimo de marca:')
  faltantes.forEach((error) => console.error(`  ${error}`))
  process.exit(1)
}
console.log(`✓ ${archivos.length} tema(s) institucional(es): solo marca y activos.`)

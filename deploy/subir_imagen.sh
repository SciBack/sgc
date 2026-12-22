#!/usr/bin/env bash
# Sube una imagen al registro y reintenta si la subida se corta.
#
# ghcr.io devuelve a veces «unknown blob» al final, con todas las capas ya subidas. Repetir la subida de la MISMA
# imagen lo resuelve en segundos (solo sube lo que falta); relanzar el trabajo entero la reconstruye y vuelve a
# subirlo todo. Pasó en la 1.10.0, 1.11.2, 1.21.0, 1.24.0 y tres veces seguidas en la 1.26.0.
#
# Uso:  deploy/subir_imagen.sh <imagen:tag> [intentos]
set -euo pipefail

IMAGEN="${1:?Falta la imagen}"
INTENTOS="${2:-6}"

for ((n = 1; n <= INTENTOS; n++)); do
  if docker push "$IMAGEN"; then
    exit 0
  fi
  if ((n < INTENTOS)); then
    echo "La subida de $IMAGEN se cortó (intento $n de $INTENTOS); se repite en $((n * 10)) s."
    sleep $((n * 10))
  fi
done
echo "No se pudo subir $IMAGEN tras $INTENTOS intentos." >&2
exit 1

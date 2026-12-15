#!/usr/bin/env bash
# Sube a GitHub los respaldos que falten. Guía: docs/respaldos_github.md
#
#   scripts/subir_respaldos.sh
#
# Cada respaldo es un archivo y un commit propio; nunca se reemplaza ni se borra uno anterior.
# Si una subida falla, la siguiente ejecución envía también lo pendiente.
#
# Variables: RESPALDOS_DIR, RESPALDOS_REPO (dirección) y RESPALDOS_CLON (copia local del repositorio).
set -euo pipefail
umask 077

RESPALDOS_DIR="${RESPALDOS_DIR:-/var/backups/orientador-social}"
RESPALDOS_REPO="${RESPALDOS_REPO:-git@github.com:beriliox/orientador-social-respaldos.git}"
RESPALDOS_CLON="${RESPALDOS_CLON:-/var/backups/orientador-social-repo}"
export GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=20}"

repo() { git -C "$RESPALDOS_CLON" "$@"; }

[[ -d "$RESPALDOS_CLON/.git" ]] || git clone -q "$RESPALDOS_REPO" "$RESPALDOS_CLON"
repo symbolic-ref HEAD refs/heads/main
repo fetch -q origin
if repo rev-parse -q --verify origin/main >/dev/null; then
  repo rev-parse -q --verify HEAD >/dev/null || repo reset -q --hard origin/main
  repo rebase -q origin/main   # por si se editó algo en GitHub
fi

nuevos=0
for respaldo in "$RESPALDOS_DIR"/orientador-*.dump; do
  [[ -f "$respaldo" ]] || continue
  nombre="$(basename "$respaldo")"
  if repo cat-file -e "HEAD:$nombre" 2>/dev/null; then continue; fi
  cp "$respaldo" "$RESPALDOS_CLON/$nombre"
  repo add -f -- "$nombre"
  repo commit -q -m "respaldo: $nombre" -- "$nombre"
  nuevos=$((nuevos + 1))
done

repo rev-parse -q --verify HEAD >/dev/null || { echo "No hay respaldos que subir" >&2; exit 0; }
repo push -q origin HEAD:main
echo "Respaldos nuevos subidos: $nuevos" >&2

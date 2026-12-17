#!/usr/bin/env bash
# Respalda y restaura la base de datos del historial (PostgreSQL). Guía completa: docs/respaldos.md
#
#   scripts/respaldo_bd.sh crear                      respalda y borra los respaldos vencidos
#   scripts/respaldo_bd.sh listar                     muestra los respaldos guardados
#   scripts/respaldo_bd.sh verificar ARCHIVO          ensaya la restauración sin tocar la base actual
#   scripts/respaldo_bd.sh restaurar ARCHIVO [--si]   reemplaza la base y aplica las migraciones pendientes
#
# Variables: ENTORNO (produccion o desarrollo), RESPALDOS_DIR y RESPALDOS_DIAS (0 = no borrar).
# Los mensajes van a stderr; "crear" deja en stdout solo la ruta del respaldo. Si algo falla, termina con error.
set -euo pipefail
umask 077   # los respaldos tienen preguntas de personas: solo los lee su dueño

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENTORNO="${ENTORNO:-produccion}"
RESPALDOS_DIAS="${RESPALDOS_DIAS:-14}"
TEMPORAL=orientador_restauracion    # base donde se prueba el respaldo antes de usarlo
ANTERIOR=orientador_reemplazada     # la base actual, durante el instante del cambio

avisar() { echo "$*" >&2; }
fallar() { avisar "ERROR: $*"; exit 1; }
uso() { sed -n '4,7s/^#   //p' "${BASH_SOURCE[0]}" >&2; exit 2; }

case "$ENTORNO" in
  produccion) ARCHIVOS=(-f "$RAIZ/compose.yml" -f "$RAIZ/compose.production.yml")
              RESPALDOS_DIR="${RESPALDOS_DIR:-/var/backups/orientador-social}" ;;
  desarrollo) ARCHIVOS=(-f "$RAIZ/compose.yml")
              RESPALDOS_DIR="${RESPALDOS_DIR:-$RAIZ/respaldos}" ;;
  *) fallar "ENTORNO debe ser produccion o desarrollo" ;;
esac
[[ "$RESPALDOS_DIAS" =~ ^[0-9]+$ ]] || fallar "RESPALDOS_DIAS debe ser un número de días"

compose() { docker compose "${ARCHIVOS[@]}" "$@"; }
en_bd() { compose exec -T db "$@"; }
sql() { en_bd psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$USUARIO" "$@"; }   # recibe el SQL por stdin

conectar() {
  USUARIO="$(en_bd printenv POSTGRES_USER </dev/null)" || fallar "la base de $ENTORNO no está encendida"
  BASE="$(en_bd printenv POSTGRES_DB </dev/null)"
}

# Dos ejecuciones a la vez se pisarían la base temporal
bloquear() {
  mkdir -p "$RESPALDOS_DIR"
  command -v flock >/dev/null || return 0   # macOS no lo trae
  exec 9>"$RESPALDOS_DIR/.bloqueo"
  flock -n 9 || fallar "ya hay otro respaldo o restauración en curso"
}

# $1: prefijo del nombre. Deja la ruta en RESPALDO
volcar() {
  RESPALDO="$RESPALDOS_DIR/$1-$(date -u +%Y%m%dT%H%M%SZ).dump"
  [[ ! -e "$RESPALDO" ]] || fallar "ya existe $RESPALDO"
  PARCIAL="$RESPALDO.parcial"    # con su nombre final solo quedan respaldos completos
  en_bd pg_dump -Fc -U "$USUARIO" -d "$BASE" </dev/null >"$PARCIAL"
  en_bd pg_restore --list <"$PARCIAL" >/dev/null
  mv "$PARCIAL" "$RESPALDO"
  PARCIAL=""
}

borrar_temporal() { echo "DROP DATABASE IF EXISTS $TEMPORAL WITH (FORCE);" | sql -d postgres 2>/dev/null; }

# Carga el respaldo en una base aparte y le aplica las migraciones
cargar_en_temporal() {
  [[ -f "$1" ]] || fallar "no existe el archivo $1"
  en_bd pg_restore --list <"$1" >/dev/null || fallar "el archivo está dañado o no es un respaldo de pg_dump -Fc"
  borrar_temporal
  HAY_TEMPORAL=1
  echo "CREATE DATABASE $TEMPORAL TEMPLATE template0;" | sql -d postgres
  en_bd pg_restore --no-owner --no-privileges --exit-on-error --single-transaction \
    -U "$USUARIO" -d "$TEMPORAL" <"$1" || fallar "no se pudo cargar el respaldo; la base actual no cambió"
  # Antes de migrar: las migraciones crearían las tablas que falten y un respaldo ajeno parecería válido
  [[ "$(echo "SELECT to_regclass('public.historiales') IS NOT NULL AND to_regclass('public.alembic_version') IS NOT NULL;" \
    | sql -d "$TEMPORAL")" == t ]] || fallar "el respaldo no es de este proyecto; la base actual no cambió"
  compose run --rm --no-deps -T -e POSTGRES_DB="$TEMPORAL" api alembic upgrade head </dev/null >&2 \
    || fallar "no se pudieron aplicar las migraciones; la base actual no cambió"
  echo "SELECT 'Contenido: ' || (SELECT count(*) FROM historiales) || ' historiales, '
        || (SELECT count(*) FROM consultas) || ' consultas, esquema ' || (SELECT version_num FROM alembic_version);" \
    | sql -d "$TEMPORAL" >&2
}

PARCIAL="" HAY_TEMPORAL="" API_DETENIDA=""
# Pase lo que pase, no deja restos y vuelve a encender la API
al_salir() {
  local estado=$?
  set +e
  [[ -z "$PARCIAL" ]] || rm -f "$PARCIAL"
  [[ -z "$HAY_TEMPORAL" ]] || borrar_temporal
  if [[ -n "$API_DETENIDA" ]]; then
    avisar "Encendiendo la API..."
    compose start --wait api >&2 || { avisar "ERROR: la API no arrancó"; estado=1; }
  fi
  exit "$estado"
}
trap al_salir EXIT
trap 'exit 130' INT TERM HUP

crear() {
  bloquear; conectar
  volcar orientador
  avisar "Respaldo creado ($(du -h "$RESPALDO" | cut -f1))"
  echo "$RESPALDO"
  if ((RESPALDOS_DIAS > 0)); then   # solo después de un respaldo correcto
    # Una hora menos: si no, el respaldo que justo cumple el plazo quedaría hasta la ejecución siguiente
    find "$RESPALDOS_DIR" -maxdepth 1 -type f \( -name 'orientador-*.dump' -o -name 'antes-de-restaurar-*.dump' \) \
      -mmin "+$((RESPALDOS_DIAS * 1440 - 60))" -print -delete | sed 's/^/Vencido, se borró: /' >&2
  fi
}

listar() {
  [[ -d "$RESPALDOS_DIR" ]] || fallar "no existe la carpeta $RESPALDOS_DIR"
  find "$RESPALDOS_DIR" -maxdepth 1 -type f -name '*.dump' -exec ls -lh {} +
}

verificar() {
  bloquear; conectar
  cargar_en_temporal "$1"
  avisar "El respaldo sirve. La base actual no cambió."
}

restaurar() {
  bloquear; conectar
  cargar_en_temporal "$1"
  if [[ "${2:-}" != --si ]]; then
    [[ -t 0 ]] || fallar "sin terminal hay que confirmar con --si"
    read -r -p "Se reemplazará la base \"$BASE\" de $ENTORNO. Escribe SI para continuar: " respuesta
    [[ "$respuesta" == SI ]] || fallar "cancelado; la base actual no cambió"
  fi
  if [[ -n "$(compose ps -q --status running api)" ]]; then
    API_DETENIDA=1
    compose stop api >&2   # así no entran consultas entre la copia y el cambio
  fi
  volcar antes-de-restaurar
  avisar "Copia de la base anterior: $RESPALDO"
  # Las dos bases cambian de nombre juntas, o ninguna
  sql -d postgres -v base="$BASE" >/dev/null <<SQL
SET client_min_messages = warning;
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN (:'base', '$TEMPORAL');
DROP DATABASE IF EXISTS $ANTERIOR WITH (FORCE);
BEGIN;
ALTER DATABASE :"base" RENAME TO $ANTERIOR;
ALTER DATABASE $TEMPORAL RENAME TO :"base";
COMMIT;
DROP DATABASE $ANTERIOR WITH (FORCE);
SQL
  HAY_TEMPORAL=""
  avisar "Base restaurada."
}

case "${1:-}" in
  crear)     [[ $# -eq 1 ]] || uso; crear ;;
  listar)    [[ $# -eq 1 ]] || uso; listar ;;
  verificar) [[ $# -eq 2 ]] || uso; verificar "$2" ;;
  restaurar) [[ $# -eq 2 || ( $# -eq 3 && "$3" == --si ) ]] || uso; restaurar "$2" "${3:-}" ;;
  *) uso ;;
esac

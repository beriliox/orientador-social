# Respaldos de la base de datos

Cómo se respalda la base PostgreSQL del historial. Para recuperar un respaldo: [restauracion.md](restauracion.md).

## Qué se respalda

| Contenido | ¿Se respalda? | Por qué |
|---|---|---|
| Tablas `historiales` y `consultas` | Sí | No se pueden volver a crear |
| Tabla `alembic_version` | Sí | Dice qué versión del esquema tiene el respaldo; permite actualizar uno antiguo |
| Índice de Chroma | No | Se regenera desde `docs/corpus/` |
| `logs/consultas.jsonl` | No | Es un registro de uso, no parte de la base |
| `.env` | No | Tiene claves: guárdalo aparte, en un lugar seguro |

El formato es el propio de PostgreSQL (`pg_dump -Fc`): viene comprimido y se puede revisar antes de restaurar. No es texto, así que no se abre con un editor.

## Uso

Desde la carpeta del proyecto, con la base encendida:

```bash
scripts/respaldo_bd.sh crear                # respalda y borra los vencidos
scripts/respaldo_bd.sh listar               # muestra los respaldos guardados
scripts/respaldo_bd.sh verificar ARCHIVO    # ensaya la restauración sin tocar la base actual
```

La aplicación sigue funcionando mientras se respalda. Los archivos se llaman `orientador-AAAAMMDDTHHMMSSZ.dump`, con la hora en UTC.

| Variable | Por omisión | Qué hace |
|---|---|---|
| `ENTORNO` | `produccion` | Con `desarrollo` usa solo `compose.yml` |
| `RESPALDOS_DIR` | `/var/backups/orientador-social`; en desarrollo, `respaldos/` | Carpeta de los respaldos |
| `RESPALDOS_DIAS` | `14` | Días que se conservan; `0` no borra nada |

```bash
ENTORNO=desarrollo scripts/respaldo_bd.sh crear
```

Estas variables se escriben en el comando, como en el ejemplo; no se leen de `.env`.

### Desde otro programa

`crear` deja en la salida estándar solo la ruta del respaldo; los mensajes van a la salida de errores. Si algo falla, termina con un código distinto de 0.

```bash
archivo="$(scripts/respaldo_bd.sh crear)" && scripts/respaldo_bd.sh verificar "$archivo"
```

## Respaldo automático

En el VPS, systemd respalda cada 3 días a las 00:00, hora de Chile, y lo sube a GitHub ([respaldos_github.md](respaldos_github.md)). Son los días 1, 4, 7… 28 y 31 de cada mes; como la cuenta parte de nuevo cada mes, entre el 31 y el 1 pasa un solo día. Para instalarlo:

```bash
cp scripts/systemd/orientador-social-respaldo.* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now orientador-social-respaldo.timer
```

El servicio supone que el proyecto está en `/root/code/orientador-social`; si no, corrige `ExecStart`.

```bash
systemctl list-timers orientador-social-respaldo.timer    # cuándo es el próximo
systemctl start orientador-social-respaldo.service        # respaldar ahora
systemctl status orientador-social-respaldo.service       # cómo terminó el último
journalctl -u orientador-social-respaldo.service -n 20    # sus mensajes
```

No hay avisos automáticos si un respaldo falla: conviene mirar el estado de vez en cuando. Los respaldos vencidos solo se borran después de crear uno nuevo, así que una falla no elimina los que ya había.

Para cambiar el horario, edita `OnCalendar` en el archivo `.timer`, cópialo de nuevo y ejecuta `systemctl daemon-reload && systemctl restart orientador-social-respaldo.timer`.

Los vencidos se borran al crear un respaldo nuevo. Con uno cada 3 días, duran entre 14 y 17 días en el servidor.

## Copia fuera del servidor

Los respaldos están en el mismo servidor que la base: si se pierde el servidor, se pierden los dos. Por eso cada respaldo se sube también a un repositorio privado: [respaldos_github.md](respaldos_github.md). También puedes descargar uno desde tu equipo:

```bash
scp root@SERVIDOR:/var/backups/orientador-social/orientador-AAAAMMDDTHHMMSSZ.dump .
```

## Privacidad

- Los respaldos contienen alias, preguntas y respuestas. Solo los puede leer el usuario que los crea y git los ignora. No están cifrados: cuida las copias que descargues y mantén privado el repositorio.
- Si una persona borra su historial, sus consultas siguen en los respaldos anteriores: unas 2 semanas en el servidor y **sin plazo en GitHub**. El texto de consentimiento lo dice; si cambias esto, cámbialo también ahí. Las copias descargadas no vencen solas.

## A mano, sin el script

```bash
docker compose -f compose.yml -f compose.production.yml exec -T db \
  sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > respaldo.dump
```

Para un archivo SQL que se pueda leer, quita `-Fc`. El script no restaura ese formato.

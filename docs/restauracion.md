# Restaurar la base de datos

Cómo recuperar, importar o actualizar un respaldo. Para crearlos: [respaldos.md](respaldos.md).

**Restaurar reemplaza toda la base.** Lo que se guardó después del respaldo deja de estar en la aplicación; no se combinan datos.

## Restaurar

```bash
scripts/respaldo_bd.sh listar
scripts/respaldo_bd.sh restaurar /var/backups/orientador-social/orientador-AAAAMMDDTHHMMSSZ.dump
```

Muestra cuántos historiales y consultas trae el respaldo y pide escribir `SI`. Desde otro programa se confirma con `--si` al final.

```mermaid
flowchart TD
    A["Carga el respaldo en<br/>una base temporal"] --> B["Aplica las migraciones<br/>pendientes"]
    B --> C{"¿Todo bien?"}
    C -- No --> X["Termina con error:<br/>la base actual no cambió"]
    C -- Sí --> D["Detiene la API"]
    D --> E["Guarda una copia<br/>de la base actual"]
    E --> F["Cambia una base por la otra"]
    F --> G["Enciende la API"]
```

La aplicación deja de responder consultas solo durante los últimos pasos, cerca de medio minuto.

## Volver atrás

Antes del cambio se guarda la base actual como `antes-de-restaurar-….dump`, en la misma carpeta. Para deshacer una restauración, se restaura ese archivo:

```bash
scripts/respaldo_bd.sh restaurar /var/backups/orientador-social/antes-de-restaurar-AAAAMMDDTHHMMSSZ.dump
```

También vence a los 14 días: se borra con el siguiente respaldo automático.

## Actualizar un respaldo antiguo

No hay que hacer nada aparte: al restaurar se aplican las migraciones de `migraciones/versions/` que le falten. Al revés no funciona: si el respaldo es de una versión más nueva que el código, se rechaza. En ese caso, actualiza primero el código y reconstruye la imagen.

## Importar en otro servidor

1. Instala la aplicación con el [README](../README.md) y copia el respaldo al servidor.
2. Levántala. La base arranca vacía:

   ```bash
   docker compose -f compose.yml -f compose.production.yml up -d --build --wait
   ```
3. Restaura con `scripts/respaldo_bd.sh restaurar ARCHIVO`.

El usuario y la contraseña de la base pueden ser distintos: el respaldo no los incluye.

Para usar un respaldo de producción en tu equipo, antepón `ENTORNO=desarrollo`. Ten presente que trae preguntas de personas reales.

## A mano, sin el script

Solo si el script no se puede usar. Estos comandos **borran la base actual**, así que primero guarda una copia.

```bash
alias dc='docker compose -f compose.yml -f compose.production.yml'

dc exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > antes.dump
dc stop api
dc exec -T db sh -c 'dropdb --force -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
dc exec -T db sh -c 'pg_restore --no-owner --exit-on-error -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < respaldo.dump
dc start --wait api    # al arrancar aplica las migraciones pendientes
```

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| `la base de … no está encendida` | Levanta la aplicación; revisa que `ENTORNO` sea el correcto |
| `el archivo está dañado o no es un respaldo de pg_dump -Fc` | Usa otro respaldo, o copia de nuevo el archivo |
| `el respaldo no es de este proyecto` | El archivo es de otra base |
| `no se pudieron aplicar las migraciones` | Suele ser un respaldo más nuevo que el código: actualízalo y reconstruye la imagen |
| `ya hay otro respaldo o restauración en curso` | Espera a que termine |
| `la API no arrancó` | La base ya está restaurada; revisa `docker compose -f compose.yml -f compose.production.yml logs api` |

Con cualquiera de estos errores, salvo el último, la base actual no cambió.

## Ensayo periódico

Un respaldo que nunca se probó puede no servir. Una vez al mes, y siempre después de agregar una migración:

```bash
scripts/respaldo_bd.sh verificar /var/backups/orientador-social/orientador-AAAAMMDDTHHMMSSZ.dump
```

Hace la carga y las migraciones en una base temporal, muestra lo que contiene y la borra.

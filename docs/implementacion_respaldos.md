# Implementación del sistema de respaldos

Qué se construyó para respaldar la base PostgreSQL del historial, cómo encajan las piezas y por qué se hizo así. Para usarlo en el día a día están las guías: [respaldos.md](respaldos.md), [restauracion.md](restauracion.md) y [respaldos_github.md](respaldos_github.md).

Implementado el 15 de diciembre de 2026.

## Vista general

```mermaid
flowchart TD
    T["systemd: cada 3 días<br/>00:00, hora de Chile"] --> C["respaldo_bd.sh crear"]
    M["A mano"] --> C
    C -->|pg_dump| B[("PostgreSQL<br/>contenedor db")]
    C --> D["/var/backups/orientador-social<br/>últimos 14 días"]
    D --> S["subir_respaldos.sh"]
    S --> L["/var/backups/orientador-social-repo<br/>copia local del repositorio"]
    L -->|git push| G["GitHub: orientador-social-respaldos<br/>historial completo"]
    D --> R["respaldo_bd.sh restaurar"]
    L --> R
    R --> B
```

El respaldo corre en el servidor y no dentro de la aplicación: si la API falla, se respalda igual.

## Archivos del proyecto

| Archivo | Qué hace |
|---|---|
| `scripts/respaldo_bd.sh` | Crea, lista, verifica y restaura respaldos |
| `scripts/subir_respaldos.sh` | Sube a GitHub los respaldos que falten |
| `scripts/systemd/orientador-social-respaldo.service` | Ejecuta los dos scripts, en ese orden |
| `scripts/systemd/orientador-social-respaldo.timer` | Define la hora |
| `frontend/web/src/components/PanelHistorial.tsx` | El consentimiento avisa que lo borrado puede seguir en las copias |
| `.gitignore` | Evita que un `.dump` entre por error en este repositorio |

## En el servidor

| Ruta | Contenido |
|---|---|
| `/var/backups/orientador-social/` | Respaldos de los últimos 14 días; solo los lee root |
| `/var/backups/orientador-social-repo/` | Copia local del repositorio de respaldos |
| `/etc/systemd/system/orientador-social-respaldo.*` | Copia instalada del servicio y del temporizador |

Los scripts se ejecutan directo desde el proyecto: un cambio en ellos vale de inmediato. Los archivos de systemd son copias: si se editan, hay que volver a copiarlos y ejecutar `systemctl daemon-reload`.

## Cómo funciona cada parte

### Crear

1. `pg_dump -Fc` escribe en un archivo `.parcial`, sin detener la aplicación.
2. `pg_restore --list` comprueba que el archivo se pueda leer.
3. Recién entonces recibe su nombre final, `orientador-AAAAMMDDTHHMMSSZ.dump` (hora UTC).
4. Se borran del servidor los que cumplieron 14 días. Si el respaldo falla, no se borra ninguno.

### Subir

1. Actualiza la copia local del repositorio.
2. Copia cada respaldo que falte y hace un commit por archivo.
3. Hace `git push`. Nunca reescribe ni borra lo anterior.

Compara lo que hay en la carpeta con lo que hay en el repositorio, así que una falla de conexión se recupera en la ejecución siguiente.

### Restaurar

1. Carga el respaldo en una base temporal, `orientador_restauracion`.
2. Comprueba que sea de este proyecto y aplica las migraciones de Alembic pendientes.
3. Muestra su contenido y pide confirmación.
4. Detiene la API y guarda la base actual como `antes-de-restaurar-….dump`.
5. Intercambia los nombres de las dos bases en una sola transacción.
6. Enciende la API.

Hasta el paso 5 la base actual no se toca. `verificar` hace solo los pasos 1 y 2 y muestra el contenido.

## Decisiones

| Decisión | Se descartó | Por qué | Costo que se acepta |
|---|---|---|---|
| Formato `pg_dump -Fc` | Archivo SQL | Comprimido y revisable antes de restaurar | No se puede leer con un editor |
| Programar con **systemd** en el VPS | GitHub Actions | La base no está expuesta: Actions necesitaría una llave de acceso al servidor | La tarea se instala a mano en cada servidor |
| Restaurar en una base temporal y luego intercambiar | Borrar la base y cargar encima | Un archivo dañado no deja la aplicación sin datos | Ocupa el doble de espacio por un momento |
| Reemplazar la base completa | Combinar con los datos actuales | Combinar obliga a resolver duplicados e identificadores | Se pierde lo guardado después del respaldo, salvo en la copia previa |
| Repositorio aparte para los respaldos | Guardarlos en el del código | El código se puede compartir sin los datos | Dos repositorios |
| Conservar todo en GitHub | Solo los últimos 14 días | Se quiere el historial completo | Lo que una persona borre sigue en los respaldos |
| Subir sin cifrar | Cifrar con `age` | Más simple: no hay una clave que guardar ni que perder | Quien entre al repositorio puede leerlos: debe ser privado |

## Qué se probó

Con datos ficticios, en un proyecto de Docker aparte y con un repositorio local. No son pruebas automáticas: hay que repetirlas a mano si cambian los scripts.

| Caso | Resultado |
|---|---|
| Crear, borrar datos y restaurar | Las consultas volvieron idénticas y la API siguió guardando datos |
| Archivo cortado, de texto o inexistente | Se rechaza; la base no cambia |
| Respaldo de otra base | Se rechaza; la base no cambia |
| Respaldo de una versión más nueva del esquema | Se rechaza; la base no cambia |
| Falla a mitad del intercambio | Los datos quedan intactos y la API vuelve a encenderse |
| Base apagada | Termina con error |
| Dos respaldos a la vez | El segundo se rechaza |
| Respaldo que cumple 14 días | Se borra; uno de 13 días se conserva |
| Subir dos veces lo mismo | No se duplica |
| Subir sin conexión y reintentar | El pendiente se sube en el segundo intento |
| Cambio hecho antes desde GitHub | Se conserva y el respaldo se agrega después |
| Comandos manuales de `restauracion.md` | Recuperan los datos |

En producción se ejecutó el servicio completo y se verificó un respaldo. **No se ha restaurado nada en producción**, y todavía no hay una migración posterior a la inicial con la que probar la actualización de un respaldo antiguo.

## Instalar en otro servidor

Con la aplicación levantada según el [README](../README.md) y `git` con acceso de escritura al repositorio de respaldos:

1. Si el proyecto no está en `/root/code/orientador-social`, corrige las dos líneas `ExecStart` y `HOME` en el archivo `.service`.
2. Instala la tarea y pruébala:

   ```bash
   cp scripts/systemd/orientador-social-respaldo.* /etc/systemd/system/
   systemctl daemon-reload
   systemctl enable --now orientador-social-respaldo.timer
   systemctl start orientador-social-respaldo.service
   systemctl status orientador-social-respaldo.service
   ```
3. Comprueba que el respaldo aparezca en GitHub.

Si el servidor anterior sigue encendido, desactiva ahí la tarea, para no mezclar respaldos de dos bases:

```bash
systemctl disable --now orientador-social-respaldo.timer
```

## Limitaciones

- No hay aviso si un respaldo falla: hay que revisar `systemctl status orientador-social-respaldo.service`.
- Se respalda cada 3 días: ante una falla se pueden perder hasta 3 días de datos. Antes de un cambio importante, conviene respaldar a mano.
- Las copias `antes-de-restaurar-*.dump` quedan solo en el servidor.
- El repositorio crece con cada respaldo. Hoy pesan unos 7 KB cada uno; GitHub no acepta archivos de más de 100 MB.

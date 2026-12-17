# Historial de respaldos en GitHub

Cada respaldo se sube al repositorio privado [orientador-social-respaldos](https://github.com/beriliox/orientador-social-respaldos). Ahí se conservan todos: cada uno es un archivo con su fecha y un commit propio, y ninguno reemplaza a otro.

En el VPS ocurre solo, cada 3 días, justo después del respaldo automático ([respaldos.md](respaldos.md)).

## Subir a mano

```bash
scripts/respaldo_bd.sh crear && scripts/subir_respaldos.sh
```

El script sube todos los `orientador-*.dump` que falten. Si una vez falla la conexión, en la siguiente se sube también el pendiente. Hay 14 días de margen: después, el respaldo se borra del servidor.

Necesita que `git` tenga acceso de escritura al repositorio.

## Recuperar un respaldo

Descarga el archivo desde GitHub, o usa la copia del repositorio que hay en el servidor:

```bash
git -C /var/backups/orientador-social-repo pull
scripts/respaldo_bd.sh restaurar /var/backups/orientador-social-repo/orientador-AAAAMMDDTHHMMSSZ.dump
```

Más detalles en [restauracion.md](restauracion.md).

## Ten en cuenta

- Los respaldos no están cifrados y contienen preguntas de personas: **el repositorio debe seguir siendo privado**.
- Lo que una persona borre de su historial sigue en los respaldos ya subidos. El texto de consentimiento lo dice.
- GitHub no acepta archivos de más de 100 MB. Cada respaldo pesa hoy unos 7 KB.
- Si la copia local queda con problemas, borra `/var/backups/orientador-social-repo` y repite: se descarga de nuevo.

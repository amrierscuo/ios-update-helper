# iOS Update Helper — guía de inicio rápido

[English](../../README.md) · [Italiano](it.md) · [Français](fr.md) · [Deutsch](de.md) · Español · [日本語](ja.md)

Diagnostica las actualizaciones fallidas de iPhone/iPad en Windows y, cuando Dispositivos Apple o iTunes
no logran terminarlas, realiza una **actualización que conserva los datos** con
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3).

> **Estado: versión inicial (0.2.0).** El diagnóstico de solo lectura se ha usado con dispositivos reales.
> La actualización, los controladores y la copia de seguridad integrados están cubiertos por pruebas
> automáticas, pero **todavía no se han ejecutado con un dispositivo real**. Una actualización siempre
> puede fallar: haz primero una copia de seguridad completa.
>
> Esta es una guía rápida. La documentación completa, los mensajes del programa y los registros están en inglés.

## Instalación (Windows 10 1809+ / 11, 64 bits)

- **Instalador:** ejecuta `ios-update-helper-0.2.0-setup-x64.exe`. Instala solo para tu usuario, sin
  derechos de administrador, y no modifica ningún controlador. Abre *iOS Update Helper dashboard* desde
  el menú Inicio.
- **Versión portátil:** extrae el ZIP; los datos quedan en una carpeta `data` junto a `iuh.exe`.
- Se necesita la app **Dispositivos Apple** (Microsoft Store) o iTunes para el controlador USB de Apple.

## Pasos

1. **Copia de seguridad.** `iuh backup` lista las copias; `iuh backup-create CARPETA` crea una copia
   completa en una carpeta vacía que tú eliges; `iuh backup-verify CARPETA` comprueba su estructura.
2. **Diagnóstico.** `iuh diagnose` analiza los registros de Dispositivos Apple / iTunes (por ejemplo el error 1109).
3. **Firmware.** `iuh ipsw scan` busca archivos IPSW; `iuh ipsw download` descarga una versión de Apple y
   verifica su suma de comprobación.
4. **Comprobaciones.** `iuh preflight --ipsw ARCHIVO` revisa dispositivo, firmware, red, controladores y bloqueo.
5. **Controlador del modo de recuperación** (solo si el dispositivo está en modo de recuperación):
   configuración única con Zadig y luego `iuh drivers prepare`. Para deshacer: `iuh drivers rollback`.
6. **Actualización sin borrar:** `iuh update --ipsw ARCHIVO --backup-confirmed` y escribe `yes`.
7. **Después de actualizar:** `iuh verify --expect-version X` y revisa tú mismo fotos, mensajes y apps.

Todo está también en el panel local: `iuh dashboard`.

## Seguridad

- Solo modo actualización: siempre se añade `--no-erase`; borrar no es posible.
- Una sola operación a la vez (bloqueo exclusivo entre procesos) y un único dispositivo identificado.
- Ningún cambio sin confirmación explícita. Ningún cambio en DNS, archivo hosts, cortafuegos o proxy.
- Nunca se borra ninguna copia de seguridad. Los informes eliminan UDID, ECID, número de serie y nombres.
- No compartas nunca los registros sin procesar: comparte el informe de `iuh report`, que los elimina.

## Documentación (en inglés)

[Guía de actualización](../getting-started/update-walkthrough.md) ·
[Controladores de Windows](../getting-started/windows-drivers.md) ·
[Modelo de seguridad](../safety/safety-model.md) ·
[Errores comunes](../troubleshooting/common-errors.md) ·
[Caso de estudio 1109](../case-studies/error-1109-wkms.md)

Sin afiliación con Apple Inc. ni respaldo de Apple. Licencia GPL-3.0-or-later.

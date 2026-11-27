# Resultados de las pruebas controladas

Generado por `python -m tests.pruebas_controladas`. Cada prueba usa copias de los originales en `data/temp/pruebas/<prueba>/` (carpeta excluida de Git); las evidencias se copian a `docs/pruebas/<prueba>/`.

**Originales de data/incoming/ intactos (SHA-256 antes = después):** SÍ

**Pruebas que pasan:** 9 de 9

## A_fecha_invalida · Fecha inválida — PASA

- **Preparación:** operaciones, registro 1: fecha = 2026-02-30
- **Esperado:** Registro 1 a rechazados por fecha inválida, con su valor original.
- **Obtenido:** operaciones: 1200 extraídas = 1199 válidas + 1 rechazada. Registro 1 rechazado conservando fecha original '2026-02-30'; motivo: fecha inválida '2026-02-30'
- **Evidencia:** `docs/pruebas/A_fecha_invalida/`

## B_numero_no_convertible · Número no convertible — PASA

- **Preparación:** productos, registro 1: precio_base = ABC
- **Esperado:** Producto 1 a rechazados por número no convertible.
- **Obtenido:** productos: 12 = 11 + 1. Registro 1 rechazado con precio_base original 'ABC'; motivo: precio_base no convertible a número 'ABC'. Efecto en cascada: 105 operaciones del producto 1 se rechazan por referencia (operaciones: 1200 = 1095 + 105).
- **Evidencia:** `docs/pruebas/B_numero_no_convertible/`

## C_clave_duplicada · Operación duplicada exactamente — PASA

- **Preparación:** operaciones: copia exacta del registro 1 al final (registro 1201)
- **Esperado:** Se conserva el registro 1 como válido y se rechaza la copia con su motivo.
- **Obtenido:** operaciones: 1201 = 1200 + 1. El registro 1 queda en válidos; la copia (registro 1201) se rechaza con motivo: Duplicado exacto del registro 1
- **Evidencia:** `docs/pruebas/C_clave_duplicada/`

## D_columna_faltante · Encabezado renombrado — PASA

- **Preparación:** operaciones: encabezado precio_unitario -> precio
- **Esperado:** El contrato falla antes de Pandas; no se generan salidas de operaciones.
- **Obtenido:** operaciones: FALLA_DE_ARCHIVO. Error del contrato: El archivo no cumple con el contrato estructural. Columnas faltantes: ['precio_unitario']. Columnas inesperadas: ['precio']. No se construyó DataFrame ni se generaron operaciones_validas/rechazadas. Las otras 4 fuentes se procesaron.
- **Evidencia:** `docs/pruebas/D_columna_faltante/`

## E_conflicto_catalogo · Clave con contenidos distintos (adicional) — PASA

- **Preparación:** clientes: registro 181 con id_cliente 1 y otra zona
- **Esperado:** Se rechazan los dos registros del conflicto y se advierte el catálogo ambiguo.
- **Obtenido:** clientes: 181 = 179 + 2; se rechazan los registros 1, 181 (Clave id_cliente = 1 con contenidos distintos (registros 1, 181)). El log advierte el catálogo ambiguo antes de operaciones; 5 operaciones del cliente 1 se rechazan por referencia.
- **Evidencia:** `docs/pruebas/E_conflicto_catalogo/`

## F_solo_encabezados · Archivo con solo encabezados (adicional) — PASA

- **Preparación:** trafico_web.csv solo con la fila de encabezados
- **Esperado:** Entrada vacía registrada; CSV válido y rechazado con encabezados.
- **Obtenido:** trafico_web: PROCESADA, 0 = 0 + 0. Se registra 'Entrada vacía' y se generan ambos CSV solo con encabezados.
- **Evidencia:** `docs/pruebas/F_solo_encabezados/`

## G_archivo_inexistente · Archivo inexistente (adicional) — PASA

- **Preparación:** trafico_web.csv eliminado de la copia
- **Esperado:** Falla de archivo clara; no se presenta como fuente con cero errores.
- **Obtenido:** trafico_web: FALLA_DE_ARCHIVO. Error: No existe el archivo: .../trafico_web.csv
- **Evidencia:** `docs/pruebas/G_archivo_inexistente/`

## H_sin_encabezados · Archivo sin encabezados (adicional) — PASA

- **Preparación:** trafico_web.csv vacío (0 bytes)
- **Esperado:** Falla de archivo por falta de encabezados.
- **Obtenido:** trafico_web: FALLA_DE_ARCHIVO. Error: El archivo csv no contiene encabezados: trafico_web.csv
- **Evidencia:** `docs/pruebas/H_sin_encabezados/`

## I_doble_ejecucion · Doble ejecución — PASA

- **Preparación:** Dos ejecuciones seguidas con las mismas copias de los originales
- **Esperado:** Mismo contenido de negocio y mismos conteos; solo cambia _extracted_at; las salidas se reemplazan.
- **Obtenido:** 10 salidas comparadas sin _extracted_at: idénticas. Conteos (extraídas, válidas, rechazadas) por fuente: [(180, 180, 0), (12, 12, 0), (18, 18, 0), (1200, 1200, 0), (486, 486, 0)] y [(180, 180, 0), (12, 12, 0), (18, 18, 0), (1200, 1200, 0), (486, 486, 0)]. _extracted_at: 2026-11-27T20:10:54Z -> 2026-11-27T20:10:56Z. Filas de operaciones_validas tras la 2.ª ejecución: 1200 (no se anexan).
- **Evidencia:** `docs/pruebas/I_doble_ejecucion/`

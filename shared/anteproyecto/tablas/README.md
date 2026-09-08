# Tablas del anteproyecto

Tablas reconstruidas con fidelidad a partir del PDF. Formato dual: YAML (machine-readable) + Markdown (humano).

| ID | Título | Archivos |
|----|--------|----------|
| tabla-01 | Análisis volumétrico del DataSet operativo de “ElMisio” | `tabla-01-dataset-volumetrico.yaml` / `.md` |
| tabla-02 | Cronograma de actividades | `tabla-02-cronograma.yaml` / `.md` |

## Propósito

- **Tabla 1:** caracterizar el volumen de la KB usada en experimentación (~45.000 tokens estimados vía BPE).
- **Tabla 2:** planificar las 13 actividades del TFC (26 semanas totales).

Si el PDF cambia y se agregan/modifican tablas: actualizar estos archivos, `meta.yaml` → `tablas_detectadas`, y una entrada en `../changelog.md`.

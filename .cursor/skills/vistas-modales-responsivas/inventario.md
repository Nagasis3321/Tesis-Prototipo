# Inventario de superficies modales

Rutas relativas a `prototipo/web/src/app/`.

## Componentes `*-modal`

| Superficie | Tipo | CSS | Notas |
|---|---|---|---|
| Answer options | full-screen | `components/answer-options-modal/answer-options-modal.component.css` | Ya tiene `@media (max-width: 980px)` (lead mobile, switch). Revisar scroll del cuerpo y `100dvh`. |
| Topics | card | `components/topics-modal/topics-modal.component.css` | Mosaic 3→2→1 (`820px`, `560px`). Overlay `z-index: 42`. |
| Question models | card | `components/question-models-modal/question-models-modal.component.css` | Mismo contrato card; revisar listas internas. |
| Audit stats | card | `components/audit-stats-modal/audit-stats-modal.component.css` | Filas label/valor 2 col → 1 en `640px`. |

## Dialogs embebidos en vistas / otros

| Superficie | Archivo CSS | Notas |
|---|---|---|
| Ficha (consent / dialogs) | `views/ficha/ficha.view.css` (`.dialog`, `.dialog.consent`) | Card angosto `min(28rem)` / consent `min(36rem)`. Media `640px` hoy solo toca `.grid`. |
| Hipótesis | `views/hipotesis/hipotesis.view.css` (`.dialog`) | Breakpoints `1100px` / `900px` en la vista; confirmar el diálogo. |
| Data table | `components/data-table/data-table.component.css` (`.dialog`) | Media `900px`. Tablas: no forzar overflow-x invisible. |
| Chat (flags `modalOpen`) | `views/chat/chat.view.ts` + CSS de los tres modales | La vista hospeda; el CSS vive en los componentes. |

## Al agregar un modal nuevo

1. Sumá una fila a esta tabla.
2. Elegí card vs full-screen según el contenido (formulario corto = card; comparación / editor = full-screen o card alto con scroll).
3. Copiá overlay + header del modal más cercano en paleta (no mezclar verde de topics con violeta de question-models).

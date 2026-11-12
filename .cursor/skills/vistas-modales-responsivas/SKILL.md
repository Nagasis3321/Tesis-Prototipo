---
name: vistas-modales-responsivas
description: >-
  Adapta overlays, dialogs y componentes *-modal del prototipo Angular a un
  diseño responsivo (móvil, tablet, desktop) sin romper el flujo de testers.
  Use when the user asks for responsive modals, vistas modal, dialogs, overlay,
  adaptar pantallas chicas, o al tocar answer-options-modal, topics-modal,
  question-models-modal, audit-stats-modal, data-table dialog, o dialogs en
  ficha/hipotesis/consentimiento.
---

# Vistas modales responsivas (prototipo web)

Leé este archivo y [inventario.md](inventario.md) **antes** de tocar CSS/HTML de un overlay o `*.dialog`.

Ámbito: `prototipo/web/` (Angular). No aplica a `ChatBot_ElMisio_Front-GitLab` ni a LaTeX.

## Objetivo

Que **toda** superficie modal sea usable en viewport angosto: el overlay cubre la pantalla, el diálogo no se desborda, el contenido scrollea, el cierre y las CTAs siguen visibles o alcanzables, y el layout de columnas colapsa a una.

No rediseñes la paleta ni inventes un design system nuevo. Reutilizá tokens y clases del archivo que estás editando (`#ececec`, `#10a37f`, `--accent-*` en ficha, etc.).

## Flujo

1. Identificá **todas** las superficies de [inventario.md](inventario.md) si el pedido es “todas las vistas / todos los modales”. Si el pedido es un modal concreto, tocá ese y los dialogs de la misma vista.
2. Clasificá el modal:
   - **Centrado (card)**: overlay con `place-items: center`, diálogo `width: min(Nrem, 100%)`.
   - **Pantalla completa**: overlay sólido, diálogo `width/height: 100%`, `max-height: 100dvh`.
3. Aplicá el contrato CSS de abajo en el `.css` del componente (no extraer un único archivo global salvo que el usuario lo pida).
4. Ajustá grids internos en los breakpoints canónicos.
5. Verificá en el navegador (o el sustituto más cercano) desktop **y** un viewport ≤ 390px de ancho.

## Contrato overlay + dialog

Patrón **card** (la mayoría):

```css
.overlay {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  z-index: 40; /* respetá el z-index ya usado en ese archivo */
  padding: 1rem;
  box-sizing: border-box;
}

.dialog {
  width: min(VAR_ANCHO, 100%);
  max-height: min(92dvh, VAR_ALTO);
  overflow: auto; /* o flex-column + body overflow:auto */
  box-sizing: border-box;
}
```

Patrón **full-screen** (p. ej. `answer-options-modal`):

```css
.overlay {
  position: fixed;
  inset: 0;
  z-index: 50;
}

.dialog {
  width: 100%;
  height: 100%;
  max-height: 100dvh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* header / footer: flex-shrink: 0; cuerpo: overflow: auto; min-height: 0 */
```

Reglas fijas:

- Usá `dvh` (no solo `vh`) para no recortar en mobile con barra de URL.
- `overflow-wrap: anywhere` en títulos, preguntas y valores largos.
- Header con `display: flex; justify-content: space-between; gap: 0.75rem`. El botón cerrar (`x` / `dismiss`) `flex-shrink: 0`.
- Grids de etiquetas/valores: `minmax(0, 1fr)` o una columna en mobile.
- No uses `width` fijo en px en el diálogo. No uses `position: absolute` para el diálogo centrado (el overlay ya es grid).
- Tamaño de toque: botones de cierre y CTAs ≥ ~44px de alto en el breakpoint chico si hoy son íconos minúsculos.
- `padding` del overlay ≥ `1rem` en card para que el diálogo no pegue al borde del viewport.

## Breakpoints canónicos

Usá los que **ya** existen en el mismo archivo. Si no hay, default:

| Ancho máx. | Uso |
|---|---|
| `1100px` / `980px` | tablet: dos columnas → una o stacked; ocultar copy de escritorio |
| `720px` / `640px` | phone: padding menor, grids `1fr`, badges sin `margin-left: auto` |
| `560px` | mosaicos / chips a una columna |

No agregues un cuarto breakpoint “por las dudas”.

En mobile de un modal **card** ancho: considerá `width: 100%`, `max-height: min(94dvh, 100%)`, `border-radius` un poco menor.

## HTML / a11y mínimo

- Overlay con cierre por botón explícito. No dependas solo de click-outside si hoy no existe.
- Un `h2` (o el heading que ya use el modal).
- Texto de apoyo largo: bloque desktop + bloque mobile (clases tipo `.desk-lead` / `.mobile-lead`) **solo** si el copy no cabe; no dupliques si un solo párrafo wrappea bien.
- No cambies `@if` / bindings de Angular salvo para mostrar/ocultar layout (p. ej. switch de tabs en mobile como en answer-options).

## Qué no hacer

- No unifiques visualmente topics / question-models / audit-stats (cada uno tiene borde y fondo distintos a propósito).
- No toques lógica S1–S7, APIs ni tests salvo que el CSS rompa un selector de e2e (entonces actualizá el test).
- No metas librerías de UI nuevas.
- No dejes `overflow: hidden` en el diálogo si el contenido puede crecer y no hay scroller interno.

## Verificación (obligatoria en UI)

Ejercitá el modal como tester: abrir, scrollear el cuerpo, cerrar, y si hay tabs/mosaico/tabla, usarlos.

Viewports mínimos:

1. Desktop (~1280px).
2. Phone (~390×844).

Si no hay browser tools, decilo y verificá con el CSS audit (width/min/max, media queries presentes) en cada archivo del inventario tocado.

## Al pedir “todas las vistas”

Recorré la lista de [inventario.md](inventario.md) en orden. Reportá por cada ítem: sin cambio / adaptado / ya era ok. No marques el trabajo listo si un modal del inventario quedó con grid rígido o `max-height` en `vh` solamente.

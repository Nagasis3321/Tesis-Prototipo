# Versiones del AnteProyecto — cómo ver lo nuevo

## Idea
- **Negro** = Original  
- **Azul** = texto y citas **agregados** (`\nuevo{...}` en el `.tex`)

## Carpetas
| Carpeta | Fuentes nuevas |
|---------|----------------|
| `Original/` | 0 (baseline) |
| `Version-10-nuevasFuentes/` | +10 |
| `Version-15-nuevasFuentes/` | +15 |
| `Version-20-nuevasFuentes/` | +20 (borrador con texto azul) |
| `Version-21-cambios-tutor/` | +20 + pedidos del tutor (trabajo) |
| `Version-21-oficial/` | Congelada 17 ago 2026: no editar |
| `Version-22-entrega-tutor/` | Correcciones (azul) para envío al tutor |
| `Presentacion-original/` | PDF de presentación: estado **antes** de las correcciones (sin marcas) |
| `Presentacion-con-cambios/` | PDF de **entrega**: estado **después** de las correcciones (sin marcas) |
| `Presentacion-verificacion-cambios/` | Copia para **verificar**: original (negrita+subrayado) → celeste |

## En cada Version-*
| Archivo | Para qué |
|---------|----------|
| `main.tex` | Documento completo; lo nuevo está en `\nuevo{...}` → sale **azul** en el PDF |
| `bibliografia.bib` | Original arriba; debajo `% FUENTES NUEVAS` / `% >>> ENTRADA NUEVA` |
| `SOLO_CAMBIOS.md` | **Solo** los párrafos nuevos (fácil de leer) |
| `SOLO_CAMBIOS.tex` | Los mismos bloques en LaTeX |
| `LISTADO.md` / `DECISIONES.md` | Lista y justificación |

## Compilar
Abrí `main.tex` → pdfLaTeX → **Biber** → pdfLaTeX.  
Al inicio del contenido hay una **caja Leyenda**.

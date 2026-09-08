# Bibliografía — AnteProyecto

Material para **duplicar y fortalecer** las referencias del AnteProyecto (recomendación del director), con documentación verificable y anclaje a secciones de `main.tex`.

## Estructura

```
Anteproyecto/
├── TRABAJOS_SIMILARES.md               ← DUPLICAR biblio: existente → similar
├── LISTADO_POSIBLES_INCLUSIONES.md     ← Inclusiones temáticas posibles
├── Listados_a_Incluir                  ← Tu selección personal
├── referencias_similares.bib           ← BibTeX de los pares/gemelos nuevos
├── referencias_adicionales.bib         ← BibTeX adicionales previos
├── mapa_relevancia.md
├── README.md
└── documentacion/                      ← Una ficha detallada por referencia
```

## Punto de entrada (recomendación del director)

1. **[`TRABAJOS_SIMILARES.md`](TRABAJOS_SIMILARES.md)** — empareja cada cita existente con trabajos **similares/parecidos**.
2. **[`LISTADO_POSIBLES_INCLUSIONES.md`](LISTADO_POSIBLES_INCLUSIONES.md)** — otras inclusiones temáticas (con fichas + links externos).
3. **[`Listados_a_Incluir`](Listados_a_Incluir)** — lo que vos ya marcaste para incluir.

## Qué hay en cada ficha (`documentacion/`)

1. Identificación + checklist de verificación  
2. Qué es / qué NO es (y, en los gemelos: **Trabajo similar a**)  
3. Conceptos previos necesarios  
4. Explicación detallada  
5. Dónde incluir exactamente en el AnteProyecto (+ texto sugerido LaTeX)  
6. Función argumentativa  
7. Relación con ElMisio y reducción de tokens  
8. Matices, riesgos y decisión  

## Uso en LaTeX

```latex
\addbibresource{Bibliografia/Anteproyecto/referencias_adicionales.bib}
\addbibresource{Bibliografia/Anteproyecto/referencias_similares.bib}
```

## Relacionado

- Fases posteriores: [`../EjecucionTesis/README.md`](../EjecucionTesis/README.md)

# shared/ — Capa de memoria compartida (PML)

Recurso común versionable para agentes y humanos del TFC:

> **Comparación de estrategias de reducción de tokens en ChatBots basados en modelos de lenguajes extensos con RAG**

Autores: Isaac Lorenzo Terleski · Daniel Mauricio Velázquez  
Universidad Gastón Dachary — Ingeniería en Informática

## Para qué sirve

Evitar que cada agente re-lea y reinterprete el PDF del anteproyecto. Aquí vive una extracción estructurada, actualizable, con índice YAML y documentos Markdown.

## Cómo usarlo

1. Empezá por `AGENTS.md`.
2. Para **«qué falta / qué sigue»**: `seguimiento/pendiente.yaml` + `seguimiento/board.md`.
3. Consultá `index.yaml` y `anteproyecto/meta.yaml` según el tema.
4. Al **completar un paso**: mover a `seguimiento/realizado.yaml` (proceso en `processes/seguimiento-pendiente-realizado.md`).
5. Si el PDF cambia, seguí el protocolo de actualización en `AGENTS.md`.

## Orden de trabajo (vivo)

1. Investigación  
2. Métodos y bibliotecas  
3. Implementación adaptando ElMisio  
→ detalle en `seguimiento/board.md`

## Estructura

```
shared/
  AGENTS.md
  README.md
  index.yaml
  seguimiento/           # Pendiente ↔ realizado (cronograma + infra)
  anteproyecto/          # Recurso Anteproyecto
  elmisio/               # Estado del código
  processes/             # Procesos operativos
  templates/             # Plantillas
  state/                 # Puntero de fase actual
```

Fuera de `shared/` pero indexados aquí: `../README.md` (colaboración ElMisio) y `../Cambios/` (log diario).  
Cierres obligatorios: `processes/seguimiento-pendiente-realizado.md` + `processes/final-readme-cambios.md`.

## Fuente canónica

- PDF: `d:\Tesis\Anteproyecto__Terleski-Isaac__Velaquez-Mauricio.pdf`
- Fuente LaTeX auxiliar (puede desalinearse): `d:\Tesis\main.tex`  
  Ante divergencias, **manda el PDF** (ver `anteproyecto/meta.yaml`).

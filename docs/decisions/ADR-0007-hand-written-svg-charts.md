# ADR-0007: Charts are hand-written SVG, no chart library

Status: accepted

Context: M5 needs line, area and column charts with specific marks (2px lines, 4px rounded data ends anchored on the baseline, 2px surface gaps and rings), a crosshair tooltip, keyboard navigation, a table twin and a validated palette. The charts are few and simple. The chart library tried for client generation earlier (`openapi-typescript`) already conflicted with the project's TypeScript 6 peer range, and `AGENTS.md` asks for as few dependencies as possible.

Decision: draw the charts as SVG in two small Svelte components (`LineChart`, `BarChart`) plus a frame, over pure, unit-tested helpers (`scale.ts`, `series.ts`). No chart dependency.

Consequences: about 600 lines of our own code to maintain and full control of the marks, accessibility and dark mode. Revisit (for example uPlot) if we need zoom, brushing, or series with thousands of points.

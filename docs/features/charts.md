# Feature: Charts (M5)

Hand-written SVG charts (ADR-0007) following the data-visualization guidance: pick the form by the data's job, assign colour by role, validate the palette, thin marks, hover layer by default, and a table twin for every chart.

## Where
| Page | Chart | Form and why |
|---|---|---|
| Overview | Net worth over time (area under one line) | Single series. "Include property and mortgage" switch; the "As of" date limits it. Steps are accounts added to Bluecoins (and big one-off purchases). |
| Funds | Value and own contributions | Two lines on one axis, **emphasis form**: value in the accent, contributions in grey context. The gap is the gain. |
| Funds | Return per month / quarter / year | Columns above and below zero, the **diverging** blue/red pair. Follows the Monthly/Quarterly/Yearly switch. |
| Funds | Fees per period | Columns, only for funds that have fees. |
| Funds | Growth of 100 invested, per fund | Lines on a shared axis **indexed to 100** (never two y-scales), peers on categorical slots 1 and 2. A fund is empty before its first month. |

## Rules applied
- **Palette**: Catppuccin, Latte in light mode and Mocha in dark mode, for the whole UI and for the chart tokens in `web/src/app.css` (series order: blue, peach, mauve, green, pink, yellow). The Latte order passes the `validate_palette.js` gates (the peach, green, pink and yellow slots are under 3:1 contrast, which the guidance accepts because every chart has labels and a table view). Mocha's pastels sit above the validator's lightness band (and its yellow below the chroma floor), but the first five slots pass the colour-blind and normal-vision separation gates and all clear 3:1 on the dark surface; the sixth slot is only used when six plans are compared.
- **Tables**: rounded container, uppercase muted header, zebra rows and a hover highlight.
- **Marks**: 2px lines, markers of at least 8px with a 2px surface ring, area at 10% opacity, columns at most 24px with a 4px rounded data end and a square baseline, solid hairline grid, no borders around marks.
- **Labels**: end values on lines when they do not collide (otherwise the legend and tooltip carry identity); values on columns only when there are six or fewer and they fit; axis ticks keep the decimals they need (2,5 never shows as 3); one number style per axis.
- **Legend** whenever there are two or more series (or the Gain/Loss pair); none for a single series.
- **Interaction**: crosshair (lines) or per-bar hover, one tooltip with every series, values first, placed where it hides the fewest points; keyboard: focus the chart, then Left/Right/Home/End, Escape to close; exposed to assistive technology as a slider whose value text reads the current point. Every chart has "Show table".
- **Reload** keeps the previous render at reduced opacity.

## Code
`web/src/lib/charts/`: `scale.ts` (ticks, domains, formatting, bar path, collision check), `series.ts` (API data to chart inputs, table twins), `ChartFrame.svelte` (card, legend, table toggle), `LineChart.svelte`, `BarChart.svelte`. Helpers are unit-tested; the components were checked in a real browser (screenshots in light and dark, hover, keyboard and the table twin driven through the Chrome DevTools protocol).

## API additions
`growth_index` on every performance row (100 at the start, chaining the time-weighted monthly returns; quarter and year rows take their last month's). `GET /overview/history?include_housing=true|false` returns month-end `assets`, `liabilities` and `net_worth` (same rules as the overview; the last point is the latest real transaction date).

## Not yet
No zoom or brush, no net worth breakdown by type over time, no print/texture mode. Charts with many series would need small multiples.

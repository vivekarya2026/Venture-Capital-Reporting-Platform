import type { CrossTab } from "../../lib/chartData";
import { fmtPct } from "../../lib/format";

interface ConcentrationHeatmapProps {
  data: CrossTab;
  title?: string;
}

// Industry (rows) × stage (cols) value heatmap. Cell opacity ∝ value; % shown in-cell.
// --color-accent is #84cc16 → rgb(132,204,22).
const ACCENT_RGB = "132, 204, 22";

export function ConcentrationHeatmap({ data, title = "Concentration · industry × stage" }: ConcentrationHeatmapProps) {
  const { rows, cols, matrix, total, max } = data;
  if (!rows.length || !cols.length || total <= 0) {
    return (
      <div className="rounded-card border border-border bg-surface-2 p-3">
        <h4 className="label-text mb-2">{title}</h4>
        <p className="text-sm text-text-secondary">No concentration data.</p>
      </div>
    );
  }

  return (
    <div className="rounded-card border border-border bg-surface-2 p-3" aria-label={title} role="group">
      <h4 className="label-text mb-3">{title}</h4>
      {/* table-fixed + a wide label column lets 9×5 fit any width with no horizontal scroll */}
      <table className="w-full table-fixed border-collapse">
        <colgroup>
          <col className="w-[28%]" />
          {cols.map((c) => (
            <col key={c} />
          ))}
        </colgroup>
        <thead>
          <tr>
            <th className="p-0.5" />
            {cols.map((c) => (
              <th
                key={c}
                className="truncate p-0.5 text-center text-[9px] font-semibold uppercase tracking-tight text-text-secondary"
                title={c}
              >
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r}>
              <th
                scope="row"
                className="truncate py-1 pr-2 text-left text-[11px] font-normal text-text"
                title={r}
              >
                {r}
              </th>
              {cols.map((c, j) => {
                const v = matrix[i][j];
                const intensity = max ? v / max : 0;
                const light = intensity < 0.55;
                return (
                  <td
                    key={c}
                    className="tnum p-0.5 text-center text-[10px]"
                    style={{
                      background: v > 0 ? `rgba(${ACCENT_RGB}, ${0.12 + intensity * 0.85})` : "transparent",
                      color: v > 0 ? (light ? "#1A2E05" : "#0f1115") : "var(--color-text-secondary)",
                    }}
                  >
                    {v > 0 ? fmtPct(v / total) : "·"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

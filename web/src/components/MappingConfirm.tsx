import { useMemo, useState } from "react";
import type { MappingProposal } from "../lib/types";
import { Button } from "./Button";
import { Card } from "./Card";
import { Badge } from "./Badge";

export interface ConfirmedMapping {
  // sheet -> { field -> columnIndex }
  bySheet: Record<string, Record<string, number>>;
  headerRows: Record<string, number>;
}

interface MappingConfirmProps {
  proposals: MappingProposal[];
  onConfirm: (mapping: ConfirmedMapping) => void;
  busy?: boolean;
  error?: string | null;
}

const NONE = -1;

export function MappingConfirm({ proposals, onConfirm, busy, error }: MappingConfirmProps) {
  // Local editable state: sheet -> field -> selected column index.
  const [selections, setSelections] = useState<Record<string, Record<string, number>>>(() => {
    const init: Record<string, Record<string, number>> = {};
    for (const p of proposals) {
      init[p.sheet] = {};
      for (const f of p.required_fields) {
        init[p.sheet][f] = p.proposed[f] ?? NONE;
      }
    }
    return init;
  });

  const allRequiredMapped = useMemo(() => {
    return proposals.every((p) =>
      p.required_fields.every((f) => (selections[p.sheet]?.[f] ?? NONE) !== NONE),
    );
  }, [proposals, selections]);

  function setField(sheet: string, field: string, col: number) {
    setSelections((prev) => ({
      ...prev,
      [sheet]: { ...prev[sheet], [field]: col },
    }));
  }

  function confirm() {
    const headerRows: Record<string, number> = {};
    for (const p of proposals) headerRows[p.sheet] = p.header_row_index;
    onConfirm({ bySheet: selections, headerRows });
  }

  return (
    <div className="space-y-4">
      <div role="status" className="rounded-card border border-warn/40 bg-warn/10 p-3 text-text">
        <span aria-hidden="true" className="mr-2 text-warn">
          ▲
        </span>
        We need you to confirm column mappings before loading. Amber rows are low-confidence or
        unmapped — please double-check them.
      </div>

      {proposals.map((p) => {
        const columns = p.columns;
        return (
          <Card key={p.sheet}>
            <div className="mb-3 flex items-center justify-between">
              <h3 className="font-display text-display-sm">{p.sheet}</h3>
              <Badge tone="neutral">header row {p.header_row_index + 1}</Badge>
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="label-text text-text-secondary">
                  <th scope="col" className="py-2 text-left">
                    Required field
                  </th>
                  <th scope="col" className="py-2 text-left">
                    Detected column
                  </th>
                  <th scope="col" className="py-2 text-left">
                    Confidence
                  </th>
                </tr>
              </thead>
              <tbody>
                {p.required_fields.map((field) => {
                  const conf = p.confidence[field];
                  const sel = selections[p.sheet]?.[field] ?? NONE;
                  const lowConfidence =
                    sel === NONE || (typeof conf === "number" && conf < 0.5) || p.unmapped.includes(field);
                  return (
                    <tr
                      key={field}
                      className={`border-t border-border ${lowConfidence ? "bg-warn/10" : ""}`}
                    >
                      <th scope="row" className="py-2 text-left font-normal">
                        {field}
                        {lowConfidence && (
                          <span className="ml-2 align-middle">
                            <Badge tone="warn">check</Badge>
                          </span>
                        )}
                      </th>
                      <td className="py-2">
                        <label className="sr-only" htmlFor={`${p.sheet}-${field}`}>
                          Column for {field} in {p.sheet}
                        </label>
                        <select
                          id={`${p.sheet}-${field}`}
                          value={sel}
                          onChange={(e) => setField(p.sheet, field, Number(e.target.value))}
                          className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-2 text-sm text-text"
                        >
                          <option value={NONE}>— not mapped —</option>
                          {columns.map(([idx, header]) => (
                            <option key={idx} value={idx}>
                              {header} (col {idx + 1})
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="tnum py-2 text-text-secondary">
                        {typeof conf === "number" ? `${Math.round(conf * 100)}%` : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Card>
        );
      })}

      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}

      <div className="flex items-center gap-3">
        <Button onClick={confirm} loading={busy} disabled={!allRequiredMapped}>
          Confirm mapping &amp; load
        </Button>
        {!allRequiredMapped && (
          <span className="text-sm text-text-secondary">
            Map every required field to continue.
          </span>
        )}
      </div>
    </div>
  );
}

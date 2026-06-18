// Pure data adapters for the dashboard/report charts. Centralizes divide-by-zero
// guards so the chart components stay presentational. Syndicate (Portfolio) and
// investor (InvestorDetail) modes feed the same components via these helpers.
import type { CashflowPoint, Deal, Position, Slice } from "./types";

// Shared, color-blind-aware palette (single source — AllocationDonut imports this too).
export const PALETTE = [
  "#84CC16", "#22D3EE", "#A78BFA", "#F59E0B", "#F87171",
  "#60A5FA", "#34D399", "#FB923C", "#E879F9", "#94A3B8",
];

export interface BridgeData {
  invested: number;
  distributions: number;
  current: number;
  total: number;
  dpi: number;
  rvpi: number;
  tvpi: number;
}

export function valueBridge(invested: number, distributions: number, current: number): BridgeData {
  const total = distributions + current;
  const safe = invested > 0 ? invested : 0;
  return {
    invested,
    distributions,
    current,
    total,
    dpi: safe ? distributions / safe : 0,
    rvpi: safe ? current / safe : 0,
    tvpi: safe ? total / safe : 0,
  };
}

export interface Holding {
  label: string;
  value: number;
  moic: number;
  status?: string;
}

export function topHoldingsFromDeals(deals: Deal[], n = 8): Holding[] {
  return deals
    .map((d) => ({ label: d.company, value: d.residual_value, moic: d.moic_computed, status: d.status }))
    .filter((h) => h.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, n);
}

export function topHoldingsFromPositions(positions: Position[], n = 8): Holding[] {
  return positions
    .map((p) => ({ label: p.company, value: p.current_value, moic: p.moic }))
    .filter((h) => h.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, n);
}

export interface MoicItem {
  label: string;
  moic: number;
}

export function moicFromDeals(deals: Deal[]): MoicItem[] {
  return deals
    .map((d) => ({ label: d.company, moic: d.moic_computed }))
    .sort((a, b) => b.moic - a.moic);
}

export function moicFromPositions(positions: Position[]): MoicItem[] {
  return positions
    .map((p) => ({ label: p.company, moic: p.moic }))
    .sort((a, b) => b.moic - a.moic);
}

export interface SplitBucket {
  count: number;
  value: number;
}

export function realizedSplit(deals: Deal[]): { realized: SplitBucket; unrealized: SplitBucket } {
  const realized: SplitBucket = { count: 0, value: 0 };
  const unrealized: SplitBucket = { count: 0, value: 0 };
  for (const d of deals) {
    const isRealized = (d.status || "").toLowerCase().includes("exit");
    const bucket = isRealized ? realized : unrealized;
    bucket.count += 1;
    bucket.value += d.residual_value + d.distributions;
  }
  return { realized, unrealized };
}

export interface CrossTab {
  rows: string[];
  cols: string[];
  matrix: number[][];
  total: number;
  max: number;
}

// Industry (rows) × stage (cols) value matrix — a true cross-tab.
export function crossTab(cells: { row: string; col: string; value: number }[]): CrossTab {
  const rows = [...new Set(cells.map((c) => c.row))].sort();
  const cols = [...new Set(cells.map((c) => c.col))].sort();
  const ri = new Map(rows.map((r, i) => [r, i]));
  const ci = new Map(cols.map((c, i) => [c, i]));
  const matrix = rows.map(() => cols.map(() => 0));
  let total = 0;
  let max = 0;
  for (const c of cells) {
    if (c.value <= 0) continue;
    const i = ri.get(c.row)!;
    const j = ci.get(c.col)!;
    matrix[i][j] += c.value;
    total += c.value;
    if (matrix[i][j] > max) max = matrix[i][j];
  }
  return { rows, cols, matrix, total, max };
}

export function dealsCrossTab(deals: Deal[]): CrossTab {
  return crossTab(deals.map((d) => ({ row: d.industry, col: d.stage, value: d.residual_value })));
}

export function positionsCrossTab(positions: Position[]): CrossTab {
  return crossTab(positions.map((p) => ({ row: p.industry, col: p.stage, value: p.current_value })));
}

export type { CashflowPoint, Slice };

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { IngestCounts, WorkbookRef } from "./types";

export interface WorkbookState {
  workbookPath: string | null;
  quarterLabel: string;
  asOfDate: string;
  residualConvention: string;
  dealColumns?: Record<string, number>;
  investorColumns?: Record<string, number>;
  dealHeaderRow?: number;
  investorHeaderRow?: number;
  counts: IngestCounts | null;
  // Step gating
  dataReady: boolean;
  reviewVisited: boolean;
}

interface AppStateValue extends WorkbookState {
  setLoaded: (args: {
    workbookPath: string;
    counts: IngestCounts;
    dealColumns?: Record<string, number>;
    investorColumns?: Record<string, number>;
    dealHeaderRow?: number;
    investorHeaderRow?: number;
  }) => void;
  setQuarterLabel: (v: string) => void;
  setAsOfDate: (v: string) => void;
  setResidualConvention: (v: string) => void;
  markReviewVisited: () => void;
  reset: () => void;
  getRef: () => WorkbookRef | null;
}

const AppStateContext = createContext<AppStateValue | null>(null);

const defaultQuarter = (() => {
  const d = new Date();
  const q = Math.floor(d.getMonth() / 3) + 1;
  return `Q${q} ${d.getFullYear()}`;
})();

const defaultAsOf = new Date().toISOString().slice(0, 10);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [workbookPath, setWorkbookPath] = useState<string | null>(null);
  const [quarterLabel, setQuarterLabel] = useState(defaultQuarter);
  const [asOfDate, setAsOfDate] = useState(defaultAsOf);
  const [residualConvention, setResidualConvention] = useState("year_end");
  const [dealColumns, setDealColumns] = useState<Record<string, number> | undefined>();
  const [investorColumns, setInvestorColumns] = useState<
    Record<string, number> | undefined
  >();
  const [dealHeaderRow, setDealHeaderRow] = useState<number | undefined>();
  const [investorHeaderRow, setInvestorHeaderRow] = useState<number | undefined>();
  const [counts, setCounts] = useState<IngestCounts | null>(null);
  const [dataReady, setDataReady] = useState(false);
  const [reviewVisited, setReviewVisited] = useState(false);

  const setLoaded = useCallback<AppStateValue["setLoaded"]>((args) => {
    setWorkbookPath(args.workbookPath);
    setCounts(args.counts);
    setDealColumns(args.dealColumns);
    setInvestorColumns(args.investorColumns);
    setDealHeaderRow(args.dealHeaderRow);
    setInvestorHeaderRow(args.investorHeaderRow);
    setDataReady(true);
  }, []);

  const markReviewVisited = useCallback(() => setReviewVisited(true), []);

  const reset = useCallback(() => {
    setWorkbookPath(null);
    setCounts(null);
    setDealColumns(undefined);
    setInvestorColumns(undefined);
    setDealHeaderRow(undefined);
    setInvestorHeaderRow(undefined);
    setDataReady(false);
    setReviewVisited(false);
  }, []);

  const getRef = useCallback<AppStateValue["getRef"]>(() => {
    if (!workbookPath) return null;
    return {
      workbook_path: workbookPath,
      deal_columns: dealColumns,
      investor_columns: investorColumns,
      deal_header_row: dealHeaderRow,
      investor_header_row: investorHeaderRow,
      residual_convention: residualConvention,
    };
  }, [
    workbookPath,
    dealColumns,
    investorColumns,
    dealHeaderRow,
    investorHeaderRow,
    residualConvention,
  ]);

  const value = useMemo<AppStateValue>(
    () => ({
      workbookPath,
      quarterLabel,
      asOfDate,
      residualConvention,
      dealColumns,
      investorColumns,
      dealHeaderRow,
      investorHeaderRow,
      counts,
      dataReady,
      reviewVisited,
      setLoaded,
      setQuarterLabel,
      setAsOfDate,
      setResidualConvention,
      markReviewVisited,
      reset,
      getRef,
    }),
    [
      workbookPath,
      quarterLabel,
      asOfDate,
      residualConvention,
      dealColumns,
      investorColumns,
      dealHeaderRow,
      investorHeaderRow,
      counts,
      dataReady,
      reviewVisited,
      setLoaded,
      markReviewVisited,
      reset,
      getRef,
    ],
  );

  return <AppStateContext.Provider value={value}>{children}</AppStateContext.Provider>;
}

export function useAppState(): AppStateValue {
  const ctx = useContext(AppStateContext);
  if (!ctx) throw new Error("useAppState must be used within AppStateProvider");
  return ctx;
}

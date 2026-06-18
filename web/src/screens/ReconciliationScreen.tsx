import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAppState } from "../lib/appState";
import { reconcile } from "../lib/api";
import type { ReconcileResponse } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Skeleton } from "../components/Skeleton";
import { ReconciliationBanner } from "../components/ReconciliationBanner";
import { FlagList } from "../components/FlagList";

export function ReconciliationScreen() {
  const navigate = useNavigate();
  const { dataReady, getRef } = useAppState();
  const [recon, setRecon] = useState<ReconcileResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!dataReady) return;
    const ref = getRef();
    if (!ref) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    reconcile(ref)
      .then((r) => {
        if (!cancelled) setRecon(r);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to reconcile.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [dataReady, getRef]);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Reconciliation</h1>
        <p className="mt-1 text-text-secondary">
          Our recomputed IRR/MOIC vs. the source sheet — advisory flags, never blocking.
        </p>
      </header>

      {!dataReady ? (
        <Card>
          <h2 className="label-text mb-2">No workbook loaded</h2>
          <p className="mb-4 text-sm text-text-secondary">
            Upload a quarter workbook on the Data step to run reconciliation.
          </p>
          <Button onClick={() => navigate("/data")}>Go to Data →</Button>
        </Card>
      ) : loading ? (
        <div className="space-y-3">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : error ? (
        <Card>
          <p role="alert" className="text-error">{error}</p>
        </Card>
      ) : recon ? (
        <>
          <ReconciliationBanner
            allClear={recon.all_clear}
            nFlags={recon.flags.length}
            checked={recon.checked}
            skipped={recon.skipped}
          />
          {recon.flags.length > 0 && (
            <Card>
              <h2 className="label-text mb-3">Flags</h2>
              <FlagList flags={recon.flags} />
            </Card>
          )}
        </>
      ) : null}
    </div>
  );
}

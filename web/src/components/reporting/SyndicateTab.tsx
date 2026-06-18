import { useAppState } from "../../lib/appState";
import { Card } from "../Card";
import { SyndicateDownloadButton } from "../SyndicateDownloadButton";

// Fund-level syndicate report — one action, regenerates and downloads the PDF.
export function SyndicateTab() {
  const { quarterLabel } = useAppState();
  return (
    <Card>
      <h2 className="label-text mb-3">Syndicate report</h2>
      <p className="mb-4 text-sm text-text-secondary">
        Generate the fund-level syndicate report for {quarterLabel} — portfolio totals,
        allocation charts, and an AI narrative (falls back to a deterministic summary when no
        model is reachable).
      </p>
      <SyndicateDownloadButton size="lg" label="Generate & download syndicate report" />
    </Card>
  );
}

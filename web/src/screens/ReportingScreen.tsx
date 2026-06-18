import { useNavigate, useSearchParams } from "react-router-dom";
import { useAppState } from "../lib/appState";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { InvestorReportsTab } from "../components/reporting/InvestorReportsTab";
import { SyndicateTab } from "../components/reporting/SyndicateTab";
import { MassMailingTab } from "../components/reporting/MassMailingTab";

const TABS = [
  { key: "investor", label: "Investor report" },
  { key: "syndicate", label: "Syndicate report" },
  { key: "mass-mail", label: "Mass mailing" },
] as const;

type TabKey = (typeof TABS)[number]["key"];

export function ReportingScreen() {
  const navigate = useNavigate();
  const { dataReady } = useAppState();
  const [params, setParams] = useSearchParams();

  const raw = params.get("tab");
  const active: TabKey = TABS.some((t) => t.key === raw) ? (raw as TabKey) : "investor";

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Reporting</h1>
        <p className="mt-1 text-text-secondary">
          Investor statements, the syndicate report, and mass email delivery.
        </p>
      </header>

      {!dataReady ? (
        <Card>
          <h2 className="label-text mb-2">No workbook loaded</h2>
          <p className="mb-4 text-sm text-text-secondary">
            Upload a quarter workbook on the Data step to generate reports.
          </p>
          <Button onClick={() => navigate("/data")}>Go to Data →</Button>
        </Card>
      ) : (
        <>
          <div role="tablist" aria-label="Reporting sections" className="flex flex-wrap gap-1 border-b border-border">
            {TABS.map((t) => {
              const isActive = t.key === active;
              return (
                <button
                  key={t.key}
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => setParams({ tab: t.key }, { replace: true })}
                  className={`min-h-[44px] rounded-t-md px-4 text-sm font-semibold transition-colors ${
                    isActive
                      ? "border-b-2 border-accent text-success-text"
                      : "text-text-secondary hover:text-text"
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </div>

          {active === "investor" && <InvestorReportsTab />}
          {active === "syndicate" && <SyndicateTab />}
          {active === "mass-mail" && <MassMailingTab />}
        </>
      )}
    </div>
  );
}

import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppStateProvider } from "./lib/appState";
import { ToastProvider } from "./lib/toast";
import { AppShell } from "./components/AppShell";
import { DashboardScreen } from "./screens/DashboardScreen";
import { DataScreen } from "./screens/DataScreen";
import { ReportingScreen } from "./screens/ReportingScreen";
import { ReconciliationScreen } from "./screens/ReconciliationScreen";
import { ChatScreen } from "./screens/ChatScreen";
import { ResearchScreen } from "./screens/ResearchScreen";
import { SettingsScreen } from "./screens/SettingsScreen";

export default function App() {
  return (
    <ToastProvider>
      <AppStateProvider>
        <BrowserRouter basename="/app">
          <AppShell>
            <Routes>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardScreen />} />
              <Route path="/data" element={<DataScreen />} />
              <Route path="/reporting" element={<ReportingScreen />} />
              <Route path="/reconciliation" element={<ReconciliationScreen />} />
              <Route path="/chat" element={<ChatScreen />} />
              <Route path="/research" element={<ResearchScreen />} />
              <Route path="/settings" element={<SettingsScreen />} />
              {/* Legacy routes → folded into Reporting */}
              <Route path="/review" element={<Navigate to="/reporting?tab=investor" replace />} />
              <Route path="/generate" element={<Navigate to="/reporting?tab=syndicate" replace />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </AppStateProvider>
    </ToastProvider>
  );
}

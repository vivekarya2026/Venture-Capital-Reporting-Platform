import type { EmailMatch } from "../lib/types";
import { Badge } from "./Badge";

interface EmailSendListProps {
  matches: EmailMatch[];
  noEmail: EmailMatch[];
}

export function EmailSendList({ matches, noEmail }: EmailSendListProps) {
  return (
    <div className="space-y-4">
      <div className="overflow-x-auto rounded-card border border-border bg-surface-2">
        <table className="w-full text-sm">
          <caption className="sr-only">Email delivery matches</caption>
          <thead>
            <tr className="label-text text-text-secondary">
              <th scope="col" className="p-2 text-left">Investor</th>
              <th scope="col" className="p-2 text-left">Email</th>
              <th scope="col" className="p-2 text-left">PDF</th>
              <th scope="col" className="p-2 text-left">Status</th>
            </tr>
          </thead>
          <tbody>
            {matches.map((m, i) => (
              <tr key={`${m.investor_name}-${i}`} className="border-t border-border">
                <th scope="row" className="p-2 text-left font-normal">{m.investor_name}</th>
                <td className="p-2">{m.email || "—"}</td>
                <td className="p-2">
                  {m.pdf_exists ? (
                    <Badge tone="success">ready</Badge>
                  ) : (
                    <Badge tone="warn">missing PDF</Badge>
                  )}
                </td>
                <td className="p-2">{m.status}</td>
              </tr>
            ))}
            {noEmail.map((m, i) => (
              <tr key={`noemail-${m.investor_name}-${i}`} className="border-t border-border opacity-60">
                <th scope="row" className="p-2 text-left font-normal">{m.investor_name}</th>
                <td className="p-2 italic text-text-secondary">no email</td>
                <td className="p-2">—</td>
                <td className="p-2">
                  <Badge tone="error" icon="✕">
                    excluded
                  </Badge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

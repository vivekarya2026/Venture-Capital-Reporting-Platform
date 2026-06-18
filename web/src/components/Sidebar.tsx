import { useState } from "react";
import { NavLink } from "react-router-dom";
import wordmark from "../assets/wordmark-lime.svg";

const NAV = [
  { to: "/data", label: "Data" },
  { to: "/dashboard", label: "Dashboard" },
  { to: "/reporting", label: "Reporting" },
  { to: "/reconciliation", label: "Reconciliation" },
  { to: "/chat", label: "Chat" },
  { to: "/research", label: "Research" },
  { to: "/settings", label: "Settings" },
];

function navClass({ isActive }: { isActive: boolean }) {
  return `hover-lift flex min-h-[44px] items-center rounded-control px-3 text-sm font-semibold transition-colors ${
    isActive ? "bg-accent/15 text-success-text" : "text-text-secondary hover:text-text"
  }`;
}

function Brand() {
  return <img src={wordmark} alt="K Street Capital" className="h-6 w-auto max-w-[150px]" />;
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-1" aria-label="Primary">
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} className={navClass} onClick={onNavigate}>
          {n.label}
        </NavLink>
      ))}
    </nav>
  );
}

// Left navigation rail. Fixed sidebar on md+, a top bar + slide-over drawer on
// small screens. AppShell wraps this in a `flex-col md:flex-row` layout so the
// mobile bar stacks above the content and the desktop rail sits beside it.
export function Sidebar() {
  const [open, setOpen] = useState(false);

  return (
    <>
      {/* Desktop rail */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col gap-6 border-r border-border bg-surface px-3 py-5 md:flex">
        <NavLink to="/dashboard" aria-label="K Street Capital home" className="px-3">
          <Brand />
        </NavLink>
        <NavList />
      </aside>

      {/* Mobile top bar */}
      <div className="flex items-center justify-between border-b border-border bg-surface px-4 py-3 md:hidden">
        <NavLink to="/dashboard" aria-label="K Street Capital home">
          <Brand />
        </NavLink>
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open menu"
          aria-haspopup="dialog"
          className="hover-lift min-h-[44px] rounded-control border border-border bg-surface-2 px-3 text-lg font-semibold text-text"
        >
          ☰
        </button>
      </div>

      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 flex md:hidden" role="dialog" aria-label="Menu">
          <div className="flex-1 bg-black/40" onClick={() => setOpen(false)} aria-hidden="true" />
          <aside className="reveal-on-mount flex w-64 flex-col gap-6 border-l border-border bg-surface px-3 py-5">
            <div className="flex items-center justify-between px-3">
              <Brand />
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close menu"
                className="min-h-[44px] px-2 text-text-secondary hover:text-text"
              >
                ✕
              </button>
            </div>
            <NavList onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}
    </>
  );
}

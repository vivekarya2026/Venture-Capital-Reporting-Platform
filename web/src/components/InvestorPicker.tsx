import { useId, useMemo, useRef, useState } from "react";

interface InvestorPickerProps {
  investors: string[];
  value: string | null;
  onSelect: (name: string) => void;
}

// Searchable combobox — narrows choices to reduce decision time (Hick's law).
export function InvestorPicker({ investors, value, onSelect }: InvestorPickerProps) {
  const listId = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const base = q ? investors.filter((n) => n.toLowerCase().includes(q)) : investors;
    return base.slice(0, 50);
  }, [investors, query]);

  function choose(name: string) {
    onSelect(name);
    setQuery(name);
    setOpen(false);
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (!open && (e.key === "ArrowDown" || e.key === "Enter")) {
      setOpen(true);
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filtered[activeIndex]) choose(filtered[activeIndex]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="relative">
      <label htmlFor={`${listId}-input`} className="label-text mb-1 block">
        Investor
      </label>
      <div className="relative">
        <input
          id={`${listId}-input`}
          ref={inputRef}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={open && filtered[activeIndex] ? `${listId}-opt-${activeIndex}` : undefined}
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            setActiveIndex(0);
          }}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onBlur={() => window.setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKeyDown}
          placeholder="Select an investor…"
          className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 pl-3 pr-16 text-sm text-text placeholder:text-text-secondary"
        />
        {/* clear button (only when an investor is chosen) */}
        {value && (
          <button
            type="button"
            aria-label="Clear selection"
            onMouseDown={(e) => {
              e.preventDefault();
              onSelect("");
              setQuery("");
              setOpen(false);
              inputRef.current?.focus();
            }}
            className="absolute right-8 top-1/2 -translate-y-1/2 px-1 text-text-secondary hover:text-text"
          >
            ✕
          </button>
        )}
        {/* dropdown chevron */}
        <span
          aria-hidden="true"
          className={`pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-text-secondary transition-transform ${open ? "rotate-180" : ""}`}
        >
          ▾
        </span>
      </div>
      {value && !open && (
        <p className="mt-1 text-xs text-text-secondary">
          Selected: <span className="text-text">{value}</span>
        </p>
      )}
      {open && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-64 w-full overflow-y-auto rounded-card border border-border bg-surface-2 py-1 shadow-xl"
        >
          {filtered.length === 0 && (
            <li className="px-3 py-2 text-sm text-text-secondary">No matches.</li>
          )}
          {filtered.map((name, i) => (
            <li
              key={name}
              id={`${listId}-opt-${i}`}
              role="option"
              aria-selected={value === name}
              onMouseDown={(e) => {
                e.preventDefault();
                choose(name);
              }}
              onMouseEnter={() => setActiveIndex(i)}
              className={`cursor-pointer px-3 py-2 text-sm ${
                i === activeIndex ? "bg-accent/15 text-success-text" : "text-text"
              }`}
            >
              {name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

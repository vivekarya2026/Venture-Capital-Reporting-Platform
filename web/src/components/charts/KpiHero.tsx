interface HeroTile {
  label: string;
  value: string;
}

interface KpiHeroProps {
  primaryLabel: string;
  primaryValue: string;
  primaryNote: string;
  tiles: HeroTile[];
}

// The story headline: one dominant figure (TVPI / total value) + supporting tiles.
export function KpiHero({ primaryLabel, primaryValue, primaryNote, tiles }: KpiHeroProps) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="reveal-on-mount rounded-card border border-accent bg-accent/10 p-4">
        <div className="label-text text-success-text">{primaryLabel}</div>
        <div className="tnum mt-1 font-mono text-display-sm font-semibold leading-none text-text">
          {primaryValue}
        </div>
        <div className="mt-2 text-sm text-text-secondary">{primaryNote}</div>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:col-span-2">
        {tiles.map((t) => (
          <div
            key={t.label}
            className="rounded-card border border-border border-t-2 border-t-accent bg-surface-2 p-3"
          >
            <div className="label-text">{t.label}</div>
            <div className="tnum mt-1 font-mono text-2xl font-semibold text-success-text">
              {t.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

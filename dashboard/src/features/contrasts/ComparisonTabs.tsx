import { useRef } from "react";
import { views } from "./comparison";
/** Keyboard focus moves independently from explicit panel activation. */
export function ComparisonTabs({
  active,
  go,
}: {
  active: string;
  go: (tab: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div
      className="cmp-tabs"
      role="tablist"
      aria-label="Comparison views"
      ref={ref}
    >
      {views.map((v, i) => (
        <button
          key={v}
          id={"view-" + v}
          role="tab"
          aria-selected={v === active}
          aria-controls={"panel-" + v}
          tabIndex={v === active ? 0 : -1}
          onClick={() => go(v)}
          onFocus={(e) =>
            e.currentTarget.scrollIntoView?.({
              inline: "nearest",
              block: "nearest",
            })
          }
          onKeyDown={(e) => {
            const index: Record<string, number> = {
              Home: 0,
              End: views.length - 1,
              ArrowRight: (i + 1) % views.length,
              ArrowLeft: (i + views.length - 1) % views.length,
            };
            const next = index[e.key];
            if (next !== undefined) {
              e.preventDefault();
              ref.current?.querySelectorAll("button")[next]?.focus();
            }
          }}
        >
          {v}
        </button>
      ))}
    </div>
  );
}

export function Switch({
  label,
  items,
  value,
  change,
}: {
  label: string;
  items: string[];
  value: string;
  change: (x: string) => void;
}) {
  return (
    <div className="cmp-switch" role="group" aria-label={label}>
      {items.map((item) => (
        <button
          key={item}
          aria-pressed={value === item}
          onClick={() => change(item)}
        >
          {item}
        </button>
      ))}
    </div>
  );
}

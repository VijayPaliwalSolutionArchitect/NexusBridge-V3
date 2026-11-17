/*
 * components/ui/tabs.tsx — lightweight tabs. Owner: SHIVAM ITCS · a minimal
 * controlled tab group (no headlessui). Value/onValueChange model like shadcn,
 * so swapping states for an external controller later is a drop-in change.
 */
import * as React from "react";

export interface TabsProps {
  tabs: Array<{ value: string; label: string; content?: React.ReactNode }>;
  value?: string;
  defaultValue?: string;
  onValueChange?: (v: string) => void;
  className?: string;
}

export function Tabs({
  tabs, value, defaultValue, onValueChange, className = "",
}: TabsProps) {
  const [internal, setInternal] = React.useState(defaultValue ?? tabs[0]?.value ?? "");
  const active = value ?? internal;
  const set = (v: string) => {
    setInternal(v);
    onValueChange?.(v);
  };
  const activeTab = tabs.find((t) => t.value === active);

  return (
    <div className={className}>
      <div
        role="tablist"
        className="flex gap-1 border-b border-border"
      >
        {tabs.map((t) => (
          <button
            key={t.value}
            role="tab"
            aria-selected={active === t.value}
            onClick={() => set(t.value)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm transition-colors
              ${active === t.value
                ? "border-brand text-fg-strong font-medium"
                : "border-transparent text-fg-muted hover:text-fg-strong"}`}
          >
            {t.label}
          </button>
        ))}
      </div>
      {activeTab?.content && (
        <div role="tabpanel" className="pt-4">{activeTab.content}</div>
      )}
    </div>
  );
}

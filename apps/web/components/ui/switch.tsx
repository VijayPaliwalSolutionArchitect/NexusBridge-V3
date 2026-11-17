/*
 * components/ui/switch.tsx — accessible toggle. Owner: SHIVAM ITCS · a real
 * <button role="switch" aria-checked> (not a checkbox styled on) so screen
 * readers announce "switched on/off" and Enter/Space toggles natively.
 */
import * as React from "react";

export interface SwitchProps extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onChange"> {
  checked: boolean;
  onCheckedChange: (next: boolean) => void;
}

export function Switch({
  checked, onCheckedChange, className = "", disabled, ...props
}: SwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onCheckedChange(!checked)}
      className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors
        ${checked ? "bg-brand" : "bg-surface2 border border-border"}
        disabled:opacity-50 disabled:cursor-not-allowed ${className}`}
      {...props}
    >
      <span
        className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow transition-transform
          ${checked ? "translate-x-[18px]" : "translate-x-1"}`}
      />
    </button>
  );
}

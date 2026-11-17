/*
 * components/ui/select.tsx — native <select> styled to match the input chrome.
 * Owner: SHIVAM ITCS · deliberate choice: a native select (not headlessui/listbox)
 * keeps the cost/trace admin forms keyboard-accessible and dependency-free.
 */
import * as React from "react";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className = "", children, ...props }, ref) {
    return (
      <select
        ref={ref}
        className={`h-9 w-full rounded-md border border-border bg-surface2 px-3 text-sm text-fg-strong
          focus:outline-none focus:ring-2 focus:ring-brand/50 disabled:opacity-50 ${className}`}
        {...props}
      >
        {children}
      </select>
    );
  },
);

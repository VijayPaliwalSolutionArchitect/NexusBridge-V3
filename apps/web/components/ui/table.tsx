/*
 * components/ui/table.tsx — accessible table primitives. Owner: SHIVAM ITCS ·
 * thin styled wrappers over native semantic tags (table/thead/tbody/tr/th/td)
 * so screen readers and copy-paste behave natively.
 */
import * as React from "react";

export const Table = ({ className = "", ...p }: React.TableHTMLAttributes<HTMLTableElement>) => (
  <div className="w-full overflow-auto rounded-md border border-border">
    <table className={`w-full text-sm ${className}`} {...p} />
  </div>
);

export const THead = ({ className = "", ...p }: React.HTMLAttributes<HTMLTableSectionElement>) => (
  <thead className={`bg-surface2 text-left text-xs uppercase tracking-wide text-fg-muted ${className}`} {...p} />
);

export const TBody = ({ className = "", ...p }: React.HTMLAttributes<HTMLTableSectionElement>) => (
  <tbody className={`divide-y divide-border ${className}`} {...p} />
);

export const Tr = ({ className = "", ...p }: React.HTMLAttributes<HTMLTableRowElement>) => (
  <tr className={`hover:bg-surface2/50 ${className}`} {...p} />
);

export const Th = ({ className = "", ...p }: React.ThHTMLAttributes<HTMLTableCellElement>) => (
  <th className={`px-3 py-2.5 font-medium ${className}`} {...p} />
);

export const Td = ({ className = "", ...p }: React.TdHTMLAttributes<HTMLTableCellElement>) => (
  <td className={`px-3 py-2.5 align-top ${className}`} {...p} />
);

export const TCaption = ({ className = "", ...p }: React.HTMLAttributes<HTMLTableCaptionElement>) => (
  <caption className={`p-2 text-left text-xs text-fg-muted ${className}`} {...p} />
);

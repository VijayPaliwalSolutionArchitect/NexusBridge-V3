/*
 * components/ui/input.tsx — text/first-line form inputs + textarea.
 * Owner: SHIVAM ITCS · label-less building blocks; pages supply their own
 * <label>. Styling is shared so a search box and an SSO redirect field match.
 */
import * as React from "react";

export const inputClass =
  "h-9 w-full rounded-md border border-border bg-surface2 px-3 text-sm text-fg-strong " +
  "placeholder:text-fg-muted/60 focus:outline-none focus:ring-2 focus:ring-brand/50 " +
  "disabled:opacity-50";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className = "", ...props }, ref) {
    return <input ref={ref} className={`${inputClass} ${className}`} {...props} />;
  },
);

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className = "", ...props }, ref) {
    return (
      <textarea
        ref={ref}
        className={`${inputClass} h-auto min-h-[90px] py-2 leading-relaxed ${className}`}
        {...props}
      />
    );
  },
);

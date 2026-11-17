/*
 * components/ui/button.tsx — shadcn-style button primitives (no CLI).
 * Owner: SHIVAM ITCS · Manual implementation, Tailwind-variants-free: a small
 * variant map keeps bundles tiny and the API familiar (variant/size/...props).
 * Everything is a thin style wrapper around a native <button> so it degrades
 * cleanly without JS and composes with plain onClick/disabled handlers.
 */
import * as React from "react";

export type ButtonVariant =
  | "primary" | "secondary" | "outline" | "ghost" | "danger" | "link";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

const variantClass: Record<ButtonVariant, string> = {
  primary: "bg-brand text-brand-fg hover:opacity-90",
  secondary: "bg-surface2 text-fg-muted hover:opacity-90 border",
  outline: "border border-border bg-transparent text-fg-muted hover:bg-surface2",
  ghost: "bg-transparent text-fg-muted hover:bg-surface2",
  danger: "bg-danger text-white hover:opacity-90",
  link: "bg-transparent text-brand underline-offset-4 hover:underline",
};

const sizeClass: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs",
  md: "h-9 px-4 text-sm",
  lg: "h-11 px-6 text-sm",
  icon: "h-9 w-9",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export function Button({
  variant = "primary", size = "md", className = "", ...props
}: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-md font-medium
        transition-colors focus:outline-none focus-visible:ring-2 ring-brand/50
        disabled:opacity-50 disabled:cursor-not-allowed ${variantClass[variant]} ${sizeClass[size]} ${className}`}
      {...props}
    />
  );
}

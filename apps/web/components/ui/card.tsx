/*
 * components/ui/card.tsx — container primitives (Card / CardHeader / CardTitle
 * / CardDescription / CardContent / CardFooter). Owner: SHIVAM ITCS · neutral
 * panels that let every page keep a consistent visual rhythm. No logic.
 */
import * as React from "react";

type CardProps = React.HTMLAttributes<HTMLDivElement>;

export function Card({ className = "", ...props }: CardProps) {
  return (
    <div
      className={`rounded-lg border border-border bg-surface shadow-sm ${className}`}
      {...props}
    />
  );
}

export function CardHeader({ className = "", ...props }: CardProps) {
  return <div className={`flex flex-col gap-1 p-5 pb-3 ${className}`} {...props} />;
}

export function CardTitle({ className = "", ...props }: CardProps) {
  return (
    <h3 className={`text-base font-semibold text-fg-strong ${className}`} {...props} />
  );
}

export function CardDescription({ className = "", ...props }: CardProps) {
  return <p className={`text-sm text-fg-muted ${className}`} {...props} />;
}

export function CardContent({ className = "", ...props }: CardProps) {
  return <div className={`p-5 pt-2 ${className}`} {...props} />;
}

export function CardFooter({ className = "", ...props }: CardProps) {
  return <div className={`flex items-center gap-2 border-t border-border p-5 pt-3 ${className}`} {...props} />;
}

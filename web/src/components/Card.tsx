import type { HTMLAttributes, ReactNode } from "react";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  reveal?: boolean;
  as?: "div" | "section" | "article";
}

export function Card({
  children,
  reveal = true,
  as: Tag = "div",
  className = "",
  ...rest
}: CardProps) {
  return (
    <Tag
      className={`rounded-card border border-border bg-surface p-3 ${
        reveal ? "reveal-on-mount" : ""
      } ${className}`}
      {...rest}
    >
      {children}
    </Tag>
  );
}

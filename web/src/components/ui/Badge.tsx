import React from "react";

interface BadgeProps {
  variant?: "default" | "error" | "warning" | "info" | "success";
  children: React.ReactNode;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  variant = "default",
  children,
  className = "",
}) => {
  const variantStyles = {
    default: "bg-[var(--muted)] text-[var(--foreground)]",
    error: "bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300",
    warning: "bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-300",
    info: "bg-[color-mix(in_srgb,var(--primary)_14%,transparent)] text-[var(--primary)]",
    success: "bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300",
  };

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${variantStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
};

import type { ReactNode } from "react";
import { Link as RouterLink, type LinkProps } from "react-router";

type Props = Omit<LinkProps, "to"> & {
  to: string;
  children: ReactNode;
  className?: string;
};

export function Link({ to, children, ...props }: Props) {
  return (
    <RouterLink to={to} {...props}>
      {children}
    </RouterLink>
  );
}

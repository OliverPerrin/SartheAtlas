import type { ReactNode } from "react";

/** One control on a stage rail. Its name shows beside it on hover and focus. */
export default function RailButton({
  label,
  kbd,
  on,
  disabled,
  onClick,
  children,
}: {
  label: string;
  kbd?: string;
  /** Set for a control that stays down. */
  on?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button aria-label={label} aria-pressed={on} aria-keyshortcuts={kbd} disabled={disabled} onClick={onClick}>
      {children}
      <span className="rail-tip" aria-hidden="true">
        {label}
        {kbd && <kbd>{kbd}</kbd>}
      </span>
    </button>
  );
}

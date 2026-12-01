import type { ReactNode } from "react";
import { Brand, Icon } from "./Brand";

export const destinations = [
  ["overview", "Overview", "LayoutDashboard"],
  ["inspection", "Inspection", "ScanLine"],
  ["assistant", "AI Assistant", "MessagesSquare"],
  ["analytics", "Analytics", "ChartNoAxesColumn"],
  ["history", "History", "History"],
] as const;
export type View = (typeof destinations)[number][0];

export function Layout({
  view,
  children,
  onSignOut,
}: {
  view: View;
  children: ReactNode;
  onSignOut?: () => void;
}) {
  return (
    <div className="shell">
      <a
        href="#workspace"
        className="skip"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("workspace")?.focus();
        }}
      >
        Skip to content
      </a>
      <header className="workspace-header">
        <Brand />
        <nav aria-label="Application navigation">
          {destinations.map(([id, label, icon]) => (
            <a
              key={id}
              href={`#app/${id}`}
              aria-current={view === id ? "page" : undefined}
            >
              <Icon name={icon} />
              {label}
            </a>
          ))}
        </nav>
        {onSignOut && (
          <button className="sign-out" onClick={onSignOut}>
            <Icon name="LogOut" /> Sign out
          </button>
        )}
      </header>
      <main tabIndex={-1} id="workspace">
        {children}
      </main>
    </div>
  );
}

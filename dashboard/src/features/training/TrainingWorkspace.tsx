import type { ReactNode } from "react";

/** Keep the same draft when returning from a library or run page. */
export function TrainingWorkspace({
  children,
  open,
  reset,
}: {
  children: ReactNode;
  open: (page: string) => void;
  reset: () => void;
}) {
  return (
    <div className="training-workspace">
      <header>
        <p>Configure training · no job starts until you confirm.</p>
        <div className="group">
          <button onClick={() => open("experiments")}>Load draft</button>
          <button onClick={reset}>New run</button>
        </div>
      </header>
      {children}
    </div>
  );
}

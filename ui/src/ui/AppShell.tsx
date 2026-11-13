/**
 * The frame the shell would otherwise own: the left rail and the top bar.
 * Standalone only — inside Platform_Shell this file is not used, the shell's
 * own rail and top bar are. It exists so the screen is developed and checked
 * in the same surroundings students see it in.
 */
import { useState, type ReactNode } from "react";

import { Icon, type IconName } from "./Icon";

const NAV: { heading?: string; items: { label: string; icon: IconName; active?: boolean }[] }[] = [
  {
    items: [
      { label: "Today", icon: "today" },
      { label: "Mock interview", icon: "mic" },
      { label: "Group discussion", icon: "people" },
      { label: "Viva practice", icon: "cap" },
    ],
  },
  {
    heading: "Practise",
    items: [
      { label: "Live coding", icon: "code", active: true },
      { label: "Question library", icon: "star" },
      { label: "History", icon: "clock" },
    ],
  },
];

function Logo() {
  return (
    <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-on-brand">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">
        <path d="M5 10v4M9 7v10M13 4v16M17 8v8M21 11v2" />
      </svg>
    </span>
  );
}

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === "dark");
  const toggle = () => {
    const next = !dark;
    document.documentElement.dataset.theme = next ? "dark" : "light";
    try {
      localStorage.setItem("ai.theme", next ? "dark" : "light");
    } catch {
      /* a theme that does not persist is fine */
    }
    setDark(next);
  };

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      <aside className="sticky top-0 hidden h-screen w-[264px] shrink-0 flex-col border-r border-rail-line bg-rail text-rail-ink md:flex">
        <div className="flex items-center gap-3 px-5 py-5">
          <Logo />
          <div className="leading-tight">
            <p className="text-[15px] font-semibold">AI Interviewer</p>
            <p className="text-xs text-rail-ink-soft">Placement prep</p>
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto px-3">
          {NAV.map((g, i) => (
            <div key={i} className={g.heading ? "mt-6" : "mt-2"}>
              {g.heading && (
                <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-rail-ink-soft">{g.heading}</p>
              )}
              {g.items.map((n) => (
                <div
                  key={n.label}
                  aria-current={n.active ? "page" : undefined}
                  className={`mb-0.5 flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] ${
                    n.active ? "bg-rail-active font-semibold" : "text-rail-ink-soft hover:bg-rail-hover"
                  }`}
                >
                  <Icon name={n.icon} size={17} />
                  {n.label}
                </div>
              ))}
            </div>
          ))}
        </nav>
        <div className="m-3 rounded-2xl border border-rail-line bg-rail-hover p-3">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-brand text-sm font-semibold text-on-brand">DS</span>
            <div className="leading-tight">
              <p className="text-sm font-semibold">Demo student</p>
              <p className="text-xs text-rail-ink-soft">Student</p>
            </div>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-[52px] items-center justify-between gap-4 border-b border-line bg-surface/90 px-6 backdrop-blur">
          <p className="flex items-center gap-2 text-[15px] font-semibold">
            <Icon name="code" size={16} className="text-ink-soft" /> {title}
          </p>
          <div className="flex items-center gap-3">
            <div className="hidden h-9 w-[300px] items-center gap-2 rounded-xl border border-line bg-surface px-3 text-sm text-ink-faint sm:flex">
              <Icon name="search" size={15} /> Search or jump to…
              <kbd className="ml-auto rounded border border-line px-1.5 font-mono text-[11px]">Ctrl K</kbd>
            </div>
            <button
              type="button"
              onClick={toggle}
              aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
              className="grid h-9 w-9 place-items-center rounded-xl text-ink-soft hover:bg-surface-sunken"
            >
              <Icon name={dark ? "sun" : "moon"} size={17} />
            </button>
          </div>
        </header>
        <main className="min-w-0 flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}

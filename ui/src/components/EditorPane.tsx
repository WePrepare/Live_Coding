/**
 * The editor: Monaco, lazy-loaded, with a plain textarea that still works when
 * Monaco cannot load (FR-7.1, FR-7.2). Both are the same controlled input to
 * the rest of the screen, and neither is ever locked while tests run.
 *
 * Autocomplete is off on purpose (spec §6.1): an IDE's suggestions would make a
 * candidate look better than they are in a real interview and would corrupt the
 * trace of what they actually typed.
 */
import type { Monaco as MonacoApi } from "@monaco-editor/react";
import { Component, Suspense, lazy, useEffect, useRef, useState, type ReactNode } from "react";

import { findTheme, toMonacoTheme } from "../editorThemes";
import { indent, outdent } from "../plainEditor";
import { LANGUAGES, type Language } from "../types";
import { Icon } from "../ui/Icon";

const Monaco = lazy(() => import("@monaco-editor/react"));

/**
 * The editor's colours come from the shell's tokens, so it follows the palette
 * (black and mint in dark, the pale canvas in light) instead of Monaco's stock
 * grey. Tokens can be oklch(), rgb() or color-mix(); Monaco wants hex, so a
 * 1px canvas does the conversion.
 */
function tokenHex(name: string, fallback: string): string {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  const ctx = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  if (!ctx) return fallback;
  ctx.canvas.width = ctx.canvas.height = 1;
  ctx.fillStyle = fallback;
  ctx.fillStyle = raw;
  ctx.clearRect(0, 0, 1, 1);
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
  return "#" + [r, g, b].map((v) => v!.toString(16).padStart(2, "0")).join("");
}

const THEME = "m07";

function applyTheme(monaco: MonacoApi, dark: boolean, themeId: string) {
  const fixed = findTheme(themeId);
  if (fixed) {
    monaco.editor.defineTheme(THEME, toMonacoTheme(fixed));
    monaco.editor.setTheme(THEME);
    return;
  }
  const t = (n: string, fb: string) => tokenHex(n, fb);
  const bare = (hex: string) => hex.slice(1);
  const surface = t("--color-surface", dark ? "#000000" : "#ffffff");
  const ink = t("--color-ink", dark ? "#bbf7d0" : "#192d28");
  const faint = t("--color-ink-faint", "#68766e");
  const brand = t("--color-brand", "#176b55");
  const brandInk = t("--color-brand-ink", brand);
  const brandSoft = t("--color-brand-soft", surface);
  const line = t("--color-line", "#dde5dc");
  monaco.editor.defineTheme(THEME, {
    base: dark ? "vs-dark" : "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: bare(faint), fontStyle: "italic" },
      { token: "keyword", foreground: bare(brandInk) },
      { token: "string", foreground: bare(t("--color-confirmed", "#2f9e6b")) },
      { token: "number", foreground: bare(t("--color-reported", "#b7791f")) },
      { token: "type", foreground: bare(t("--color-company", "#7c3aed")) },
    ],
    colors: {
      "editor.background": surface,
      "editor.foreground": ink,
      "editorLineNumber.foreground": faint,
      "editorLineNumber.activeForeground": ink,
      "editor.lineHighlightBackground": brandSoft,
      "editor.lineHighlightBorder": brandSoft,
      "editor.selectionBackground": brand + "55",
      "editorCursor.foreground": brand,
      "editorIndentGuide.background1": line,
      "editorWhitespace.foreground": line,
      "scrollbarSlider.background": line,
    },
  });
  monaco.editor.setTheme(THEME);
}

/** Monaco is fetched from a CDN; on a bad connection give up and use the textarea. */
const LOAD_TIMEOUT_MS = 8000;

function useDark(): boolean {
  const read = () => document.documentElement.dataset.theme === "dark";
  const [dark, setDark] = useState(read);
  useEffect(() => {
    const obs = new MutationObserver(() => setDark(read()));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => obs.disconnect();
  }, []);
  return dark;
}

class Boundary extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch() {
    this.props.onError();
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export function EditorPane({
  path,
  language,
  value,
  onChange,
  themeId,
}: {
  path: string;
  language: Language;
  value: string;
  onChange: (next: string) => void;
  /** "app" follows the shell's tokens; anything else is a fixed theme from editorThemes.ts. */
  themeId: string;
}) {
  const fixed = findTheme(themeId);
  const dark = useDark();
  const [ready, setReady] = useState(false);
  const [fallback, setFallback] = useState(false);
  // A82 (24 Dec audit): in the plain editor Tab moves focus unless the student turns indenting on.
  const [tabIndents, setTabIndents] = useState(false);
  const monacoRef = useRef<MonacoApi | null>(null);

  // The palette or the chosen theme changed: re-apply.
  useEffect(() => {
    if (ready && monacoRef.current) applyTheme(monacoRef.current, dark, themeId);
  }, [dark, ready, themeId]);

  useEffect(() => {
    if (ready || fallback) return;
    const t = setTimeout(() => setFallback(true), LOAD_TIMEOUT_MS);
    return () => clearTimeout(t);
  }, [ready, fallback]);

  const monacoLang = LANGUAGES.find((l) => l.id === language)?.monaco ?? "plaintext";

  if (fallback) {
    return (
      <div className="flex h-full flex-col">
        <div
          role="status"
          className="flex items-center gap-2 border-b border-line bg-surface-sunken px-4 py-2 text-xs text-ink-soft"
        >
          <Icon name="alert" size={14} />
          <span className="min-w-0 flex-1">
            The code editor could not load, so this is a plain editor. You can still run your code and tests.
          </span>
          <button
            type="button"
            aria-pressed={tabIndents}
            onClick={() => setTabIndents((t) => !t)}
            className="shrink-0 rounded-full border border-line px-2.5 py-0.5 text-ink hover:bg-surface"
          >
            {tabIndents ? "Tab indents · Esc to stop" : "Tab indents: off"}
          </button>
        </div>
        <p id="plain-editor-keys" className="sr-only">
          Tab moves to the next control. Press Control M, or the Tab indents button, to indent with Tab; Escape
          turns it off.
        </p>
        <textarea
          aria-label="Code"
          aria-describedby="plain-editor-keys"
          value={value}
          spellCheck={false}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "m") {
              e.preventDefault();
              setTabIndents((t) => !t);
              return;
            }
            if (e.key === "Escape" && tabIndents) {
              e.preventDefault();
              setTabIndents(false);
              return;
            }
            // Tab and Shift+Tab move focus by default: the editor is never a keyboard trap.
            if (e.key !== "Tab" || !tabIndents) return;
            e.preventDefault();
            const el = e.currentTarget;
            const edit = (e.shiftKey ? outdent : indent)(value, el.selectionStart, el.selectionEnd);
            onChange(edit.value);
            requestAnimationFrame(() => el.setSelectionRange(edit.start, edit.end));
          }}
          style={fixed ? { backgroundColor: fixed.bg, color: fixed.fg } : undefined}
          className="min-h-0 flex-1 resize-none bg-transparent p-4 font-mono text-[13.5px] leading-6 text-ink outline-none"
        />
      </div>
    );
  }

  return (
    <div className="relative h-full" style={fixed ? { backgroundColor: fixed.bg } : undefined}>
      {!ready && (
        <div className="absolute inset-0 z-10 grid place-items-center text-sm text-ink-faint" aria-live="polite">
          Loading the editor…
        </div>
      )}
      <Boundary onError={() => setFallback(true)}>
        <Suspense fallback={null}>
          <Monaco
            path={path}
            language={monacoLang}
            value={value}
            theme={THEME}
            beforeMount={(monaco) => {
              monacoRef.current = monaco;
              applyTheme(monaco, dark, themeId);
            }}
            onChange={(v) => onChange(v ?? "")}
            onMount={() => setReady(true)}
            loading={null}
            options={{
              fontFamily: '"Geist Mono Variable", "Geist Mono", ui-monospace, "Cascadia Code", monospace',
              fontSize: 14,
              lineHeight: 24,
              tabSize: 4,
              insertSpaces: true,
              autoIndent: "full",
              matchBrackets: "always",
              minimap: { enabled: false },
              scrollBeyondLastLine: false,
              padding: { top: 14, bottom: 14 },
              renderLineHighlight: "line",
              overviewRulerLanes: 0,
              // No assistance: this measures the candidate, not the editor.
              quickSuggestions: false,
              suggestOnTriggerCharacters: false,
              wordBasedSuggestions: "off",
              parameterHints: { enabled: false },
              acceptSuggestionOnEnter: "off",
              tabCompletion: "off",
              snippetSuggestions: "none",
              inlineSuggest: { enabled: false },
              hover: { enabled: "off" },
              accessibilitySupport: "auto",
            }}
          />
        </Suspense>
      </Boundary>
    </div>
  );
}

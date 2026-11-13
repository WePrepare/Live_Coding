/**
 * Editor colour themes, the way VS Code offers them.
 *
 * "Match the app" (`app`) is not in this table: it is read from the shell's
 * tokens at run time (see EditorPane), so it follows the platform palette. Every
 * other theme is a fixed palette of the well-known editor themes, written here
 * as plain hex so they work identically in every language and every host.
 *
 * Only the editor surface changes. The panels around it stay on the shell's
 * tokens, so the screen still looks like the platform with a themed editor in it.
 */
import type { KV } from "./autosave";

export interface EditorTheme {
  id: string;
  label: string;
  dark: boolean;
  bg: string;
  fg: string;
  comment: string;
  keyword: string;
  string: string;
  number: string;
  type: string;
  fn: string;
  cursor: string;
  selection: string;
  lineHighlight: string;
  lineNumber: string;
  lineNumberActive: string;
}

export const APP_THEME_ID = "app";

export const EDITOR_THEMES: EditorTheme[] = [
  {
    id: "dark-plus", label: "Dark+", dark: true,
    bg: "#1e1e1e", fg: "#d4d4d4", comment: "#6a9955", keyword: "#569cd6", string: "#ce9178",
    number: "#b5cea8", type: "#4ec9b0", fn: "#dcdcaa", cursor: "#aeafad",
    selection: "#264f78", lineHighlight: "#2a2d2e", lineNumber: "#858585", lineNumberActive: "#c6c6c6",
  },
  {
    id: "light-plus", label: "Light+", dark: false,
    bg: "#ffffff", fg: "#000000", comment: "#008000", keyword: "#0000ff", string: "#a31515",
    number: "#098658", type: "#267f99", fn: "#795e26", cursor: "#000000",
    selection: "#add6ff", lineHighlight: "#f3f3f3", lineNumber: "#237893", lineNumberActive: "#0b216f",
  },
  {
    id: "monokai", label: "Monokai", dark: true,
    bg: "#272822", fg: "#f8f8f2", comment: "#75715e", keyword: "#f92672", string: "#e6db74",
    number: "#ae81ff", type: "#66d9ef", fn: "#a6e22e", cursor: "#f8f8f0",
    selection: "#49483e", lineHighlight: "#3e3d32", lineNumber: "#90908a", lineNumberActive: "#f8f8f2",
  },
  {
    id: "dracula", label: "Dracula", dark: true,
    bg: "#282a36", fg: "#f8f8f2", comment: "#6272a4", keyword: "#ff79c6", string: "#f1fa8c",
    number: "#bd93f9", type: "#8be9fd", fn: "#50fa7b", cursor: "#f8f8f0",
    selection: "#44475a", lineHighlight: "#44475a55", lineNumber: "#6272a4", lineNumberActive: "#f8f8f2",
  },
  {
    id: "one-dark", label: "One Dark Pro", dark: true,
    bg: "#282c34", fg: "#abb2bf", comment: "#5c6370", keyword: "#c678dd", string: "#98c379",
    number: "#d19a66", type: "#e5c07b", fn: "#61afef", cursor: "#528bff",
    selection: "#3e4451", lineHighlight: "#2c313c", lineNumber: "#495162", lineNumberActive: "#abb2bf",
  },
  {
    id: "tokyo-night", label: "Tokyo Night", dark: true,
    bg: "#1a1b26", fg: "#a9b1d6", comment: "#565f89", keyword: "#bb9af7", string: "#9ece6a",
    number: "#ff9e64", type: "#2ac3de", fn: "#7aa2f7", cursor: "#c0caf5",
    selection: "#283457", lineHighlight: "#1e202e", lineNumber: "#3b4261", lineNumberActive: "#737aa2",
  },
  {
    id: "nord", label: "Nord", dark: true,
    bg: "#2e3440", fg: "#d8dee9", comment: "#616e88", keyword: "#81a1c1", string: "#a3be8c",
    number: "#b48ead", type: "#8fbcbb", fn: "#88c0d0", cursor: "#d8dee9",
    selection: "#434c5e", lineHighlight: "#3b4252", lineNumber: "#4c566a", lineNumberActive: "#d8dee9",
  },
  {
    id: "github-dark", label: "GitHub Dark", dark: true,
    bg: "#0d1117", fg: "#c9d1d9", comment: "#8b949e", keyword: "#ff7b72", string: "#a5d6ff",
    number: "#79c0ff", type: "#ffa657", fn: "#d2a8ff", cursor: "#58a6ff",
    selection: "#1f3a5f", lineHighlight: "#161b22", lineNumber: "#6e7681", lineNumberActive: "#c9d1d9",
  },
  {
    id: "github-light", label: "GitHub Light", dark: false,
    bg: "#ffffff", fg: "#24292f", comment: "#6e7781", keyword: "#cf222e", string: "#0a3069",
    number: "#0550ae", type: "#953800", fn: "#8250df", cursor: "#0969da",
    selection: "#b6e3ff", lineHighlight: "#f6f8fa", lineNumber: "#8c959f", lineNumberActive: "#24292f",
  },
  {
    id: "solarized-dark", label: "Solarized Dark", dark: true,
    bg: "#002b36", fg: "#839496", comment: "#586e75", keyword: "#859900", string: "#2aa198",
    number: "#d33682", type: "#b58900", fn: "#268bd2", cursor: "#d30102",
    selection: "#073642", lineHighlight: "#073642", lineNumber: "#586e75", lineNumberActive: "#93a1a1",
  },
  {
    id: "solarized-light", label: "Solarized Light", dark: false,
    bg: "#fdf6e3", fg: "#657b83", comment: "#93a1a1", keyword: "#859900", string: "#2aa198",
    number: "#d33682", type: "#b58900", fn: "#268bd2", cursor: "#657b83",
    selection: "#eee8d5", lineHighlight: "#eee8d5", lineNumber: "#93a1a1", lineNumberActive: "#586e75",
  },
  {
    id: "high-contrast", label: "High contrast", dark: true,
    bg: "#000000", fg: "#ffffff", comment: "#7ca668", keyword: "#569cd6", string: "#ce9178",
    number: "#b5cea8", type: "#4ec9b0", fn: "#dcdcaa", cursor: "#ffffff",
    selection: "#ffffff55", lineHighlight: "#ffffff1a", lineNumber: "#ffffff", lineNumberActive: "#ffffff",
  },
];

export function findTheme(id: string): EditorTheme | undefined {
  return EDITOR_THEMES.find((t) => t.id === id);
}

const bare = (hex: string) => hex.replace("#", "").slice(0, 6);

/** The shape Monaco's `defineTheme` takes. Pure, so it can be checked without a browser. */
export function toMonacoTheme(t: EditorTheme) {
  return {
    base: (t.dark ? "vs-dark" : "vs") as "vs-dark" | "vs",
    inherit: true,
    rules: [
      { token: "", foreground: bare(t.fg) },
      { token: "comment", foreground: bare(t.comment), fontStyle: "italic" },
      { token: "keyword", foreground: bare(t.keyword) },
      { token: "keyword.control", foreground: bare(t.keyword) },
      { token: "string", foreground: bare(t.string) },
      { token: "string.escape", foreground: bare(t.number) },
      { token: "number", foreground: bare(t.number) },
      { token: "type", foreground: bare(t.type) },
      { token: "type.identifier", foreground: bare(t.type) },
      { token: "predefined", foreground: bare(t.fn) },
      { token: "annotation", foreground: bare(t.fn) },
      { token: "regexp", foreground: bare(t.string) },
      { token: "delimiter", foreground: bare(t.fg) },
    ],
    colors: {
      "editor.background": t.bg,
      "editor.foreground": t.fg,
      "editorCursor.foreground": t.cursor,
      "editor.selectionBackground": t.selection,
      "editor.lineHighlightBackground": t.lineHighlight,
      "editor.lineHighlightBorder": "#00000000",
      "editorLineNumber.foreground": t.lineNumber,
      "editorLineNumber.activeForeground": t.lineNumberActive,
      "editorIndentGuide.background1": t.lineNumber + "44",
      "editorWhitespace.foreground": t.lineNumber + "44",
    },
  };
}

/** One choice shared by every host that mounts the editor (the key mirrors `ai.theme`). */
export const EDITOR_THEME_KEY = "ai.editorTheme";

export function loadEditorThemeId(kv: KV): string {
  try {
    const saved = kv.getItem(EDITOR_THEME_KEY);
    return saved && (saved === APP_THEME_ID || findTheme(saved)) ? saved : APP_THEME_ID;
  } catch {
    return APP_THEME_ID;
  }
}

export function saveEditorThemeId(kv: KV, id: string): void {
  try {
    kv.setItem(EDITOR_THEME_KEY, id);
  } catch {
    /* the choice still holds for this visit */
  }
}

import assert from "node:assert/strict";

import {
  APP_THEME_ID,
  EDITOR_THEMES,
  EDITOR_THEME_KEY,
  findTheme,
  loadEditorThemeId,
  saveEditorThemeId,
  toMonacoTheme,
} from "../src/editorThemes.ts";

const HEX = /^#[0-9a-f]{6}([0-9a-f]{2})?$/i;

// Every theme is complete, valid hex, and uniquely named.
const ids = new Set<string>();
for (const t of EDITOR_THEMES) {
  assert.ok(!ids.has(t.id), `duplicate id ${t.id}`);
  ids.add(t.id);
  assert.notEqual(t.id, APP_THEME_ID, "the reserved id is not a fixed theme");
  for (const [k, v] of Object.entries(t)) {
    if (["id", "label", "dark"].includes(k)) continue;
    assert.match(String(v), HEX, `${t.id}.${k} is not hex: ${v}`);
  }
}

// The set covers dark and light, like VS Code's picker.
assert.ok(EDITOR_THEMES.some((t) => t.dark) && EDITOR_THEMES.some((t) => !t.dark));

// Mapping to Monaco: base follows dark/light, colours land where Monaco expects, rules have no '#'.
{
  const t = findTheme("dracula")!;
  const m = toMonacoTheme(t);
  assert.equal(m.base, "vs-dark");
  assert.equal(m.colors["editor.background"], t.bg);
  assert.equal(m.rules.find((r) => r.token === "keyword")!.foreground, "ff79c6");
  assert.ok(m.rules.every((r) => !r.foreground.includes("#") && r.foreground.length === 6));
  assert.equal(toMonacoTheme(findTheme("light-plus")!).base, "vs");
}

// The saved choice round-trips, and anything unknown falls back to following the app.
{
  const m = new Map<string, string>();
  const kv = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) };
  assert.equal(loadEditorThemeId(kv), APP_THEME_ID);
  saveEditorThemeId(kv, "nord");
  assert.equal(loadEditorThemeId(kv), "nord");
  kv.setItem(EDITOR_THEME_KEY, "no-such-theme");
  assert.equal(loadEditorThemeId(kv), APP_THEME_ID);
  assert.equal(
    loadEditorThemeId({ getItem: () => { throw new Error("blocked"); }, setItem: () => {} }),
    APP_THEME_ID,
  );
}

console.log("editorThemes: ok");

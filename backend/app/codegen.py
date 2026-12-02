"""Starter stubs and test drivers for each executed language.

A problem declares a typed signature, e.g. two_sum(nums: int[], target: int) -> int[].
From that we generate:
  - the starter stub the student sees (FR-7.1 / §6.1: a stub is always present)
  - a single-file program = student code + a driver that reads test args, calls the
    function, and prints what it returned. Expected outputs never enter the program.

Wire protocol (stdin, one payload per run):
  Python / JavaScript:  one JSON object {nonce, mode, function, code, tests:[{id,args,limit_ms}]}
  Java / C++:           line based, so the drivers need only a tiny JSON reader for args:
                        nonce \\n mode \\n count \\n then per test: id \\n limit_ms \\n args-json-array
Every result line on stdout is  nonce + JSON:
  {"kind":"compile_error","error":{type,message,line}}
  {"kind":"load_error","error":{...}}                       top-level code failed
  {"kind":"test","id","status":"ok|error|timeout|skipped","got","error","time_ms"}
  {"kind":"bench","id","per_call_ms","reps"}               scaling runs (§6.6)
  {"kind":"done","stdout","stdout_bytes"}
Student prints are captured in-process and capped at 64 KB (EC-7.8).

Supported types: int, bool, str, int[], int[][].
"""
from __future__ import annotations

import json
import re

from .languages import function_name

OUTPUT_CAP = 64 * 1024

# --------------------------------------------------------------------------- type maps

JAVA_T = {"int": "int", "bool": "boolean", "str": "String", "int[]": "int[]", "int[][]": "int[][]"}
JAVA_DEFAULT = {"int": "0", "bool": "false", "str": '""', "int[]": "new int[0]", "int[][]": "new int[0][]"}
JAVA_CONV = {"int": "toInt", "bool": "toBool", "str": "toStr", "int[]": "toIntArr", "int[][]": "toIntArr2"}

CPP_PARAM = {"int": "int", "bool": "bool", "str": "string", "int[]": "vector<int>&", "int[][]": "vector<vector<int>>&"}
CPP_RET = {"int": "int", "bool": "bool", "str": "string", "int[]": "vector<int>", "int[][]": "vector<vector<int>>"}
CPP_CONV = JAVA_CONV


# --------------------------------------------------------------------------- stubs

def stub(lang: str, fn: str, params: list[tuple[str, str]], returns: str, comment: str = "") -> str:
    name = function_name(fn, lang)
    if lang == "python":
        args = ", ".join(p for p, _ in params)
        c = f"    # {comment}\n" if comment else ""
        return f"def {name}({args}):\n{c}    pass\n"
    if lang == "javascript":
        args = ", ".join(p for p, _ in params)
        c = f"  // {comment}\n" if comment else ""
        return f"function {name}({args}) {{\n{c}  \n}}\n"
    if lang == "java":
        args = ", ".join(f"{JAVA_T[t]} {p}" for p, t in params)
        c = f"        // {comment}\n" if comment else ""
        return (f"import java.util.*;\n\nclass Solution {{\n    public {JAVA_T[returns]} {name}({args}) {{\n"
                f"{c}        return {JAVA_DEFAULT[returns]};\n    }}\n}}\n")
    if lang == "cpp":
        args = ", ".join(f"{CPP_PARAM[t]} {p}" for p, t in params)
        c = f"        // {comment}\n" if comment else ""
        return (f"#include <vector>\n#include <string>\nusing namespace std;\n\nclass Solution {{\npublic:\n"
                f"    {CPP_RET[returns]} {name}({args}) {{\n{c}        return {{}};\n    }}\n}};\n")
    # languages we don't execute: a comment-only stub with the signature in words
    sig = ", ".join(f"{p}: {t}" for p, t in params)
    lead = "#" if lang in ("python",) else "//"
    return f"{lead} {name}({sig}) -> {returns}\n{lead} I can't run this language, so I'll read your code instead.\n\n"


# --------------------------------------------------------------------------- payloads

def json_payload(nonce: str, mode: str, fn: str, code: str, tests: list[dict]) -> str:
    return json.dumps({"nonce": nonce, "mode": mode, "function": fn, "code": code, "tests": tests},
                      ensure_ascii=True)


def line_payload(nonce: str, mode: str, tests: list[dict]) -> str:
    lines = [nonce, mode, str(len(tests))]
    for t in tests:
        lines += [t["id"], str(int(t["limit_ms"])), json.dumps(t["args"], ensure_ascii=True)]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- python

PY_HARNESS = r'''
import sys, json, io, time, signal, traceback, copy, contextlib

_payload = json.loads(sys.stdin.read())
_nonce = _payload["nonce"]
_out = sys.stdout
_CAP = 65536

class _Cap(io.TextIOBase):
    def __init__(self):
        self.parts, self.n, self.total = [], 0, 0
    def write(self, x):
        x = str(x)
        self.total += len(x)
        if self.n < _CAP:
            k = x[:_CAP - self.n]
            self.parts.append(k)
            self.n += len(k)
        return len(x)
    def value(self):
        return "".join(self.parts)

_cap = _Cap()

def _emit(obj):
    _out.write(_nonce + json.dumps(obj, default=repr) + "\n")
    _out.flush()

def _done():
    _emit({"kind": "done", "stdout": _cap.value(), "stdout_bytes": _cap.total})

def _err(e):
    frames = [f for f in traceback.extract_tb(e.__traceback__) if f.filename == "solution.py"]
    line = frames[-1].lineno if frames else getattr(e, "lineno", None)
    return {"type": type(e).__name__, "message": str(e)[:300], "line": line}

def _jsonable(v):
    try:
        json.dumps(v)
        return v
    except Exception:
        if isinstance(v, (tuple, set, frozenset, list)):
            return [_jsonable(x) for x in v]
        return repr(v)

class _TimeLimit(BaseException):
    pass

def _alarm(signum, frame):
    raise _TimeLimit()

if hasattr(signal, "SIGALRM"):
    signal.signal(signal.SIGALRM, _alarm)
    def _timer(seconds):
        signal.setitimer(signal.ITIMER_REAL, seconds)
else:
    # Windows has no SIGALRM (the local runner on a developer laptop): a timer thread raises
    # _TimeLimit inside the main thread instead. The Docker sandbox is Linux and uses the signal.
    import threading, ctypes
    _main_id, _pending = threading.get_ident(), [None]
    def _fire():
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(_main_id), ctypes.py_object(_TimeLimit))
    def _timer(seconds):
        if _pending[0] is not None:
            _pending[0].cancel()
            _pending[0] = None
        if seconds > 0:
            _pending[0] = threading.Timer(seconds, _fire)
            _pending[0].daemon = True
            _pending[0].start()
sys.setrecursionlimit(20000)
_ns = {"__name__": "__solution__"}

try:
    _compiled = compile(_payload["code"], "solution.py", "exec")
except SyntaxError as e:
    _emit({"kind": "compile_error", "error": {"type": type(e).__name__, "message": str(e.msg)[:300], "line": e.lineno}})
    _done()
    sys.exit(0)

try:
    _timer(2.0)
    with contextlib.redirect_stdout(_cap), contextlib.redirect_stderr(_cap):
        exec(_compiled, _ns)
    _timer(0)
except BaseException as e:
    _timer(0)
    if isinstance(e, _TimeLimit):
        _emit({"kind": "load_error", "error": {"type": "TimeoutError",
               "message": "top-level code ran for more than 2 seconds (infinite loop outside the function?)", "line": None}})
    else:
        _emit({"kind": "load_error", "error": _err(e)})
    _done()
    sys.exit(0)

_fn = _ns.get(_payload["function"])
if not callable(_fn):
    _emit({"kind": "load_error", "error": {"type": "NameError",
           "message": "function '%s' is not defined" % _payload["function"], "line": None}})
    _done()
    sys.exit(0)

def _call(t):
    args = copy.deepcopy(t["args"])
    _timer(t["limit_ms"] / 1000.0)
    start = time.perf_counter()
    try:
        with contextlib.redirect_stdout(_cap), contextlib.redirect_stderr(_cap):
            got = _fn(*args)
        return got, (time.perf_counter() - start) * 1000
    finally:
        _timer(0)

for t in _payload["tests"]:
    try:
        if _payload["mode"] == "bench":
            _call(t)                                   # warm-up
            total, reps, times = 0.0, 0, []
            while reps < 3 or (total < 20 and reps < 200):
                _, ms = _call(t)
                times.append(ms); total += ms; reps += 1
            times.sort()
            _emit({"kind": "bench", "id": t["id"], "per_call_ms": times[len(times) // 2], "reps": reps})
        else:
            got, ms = _call(t)
            _emit({"kind": "test", "id": t["id"], "status": "ok", "got": _jsonable(got), "time_ms": round(ms, 3)})
    except _TimeLimit:
        _emit({"kind": "test", "id": t["id"], "status": "timeout", "time_ms": t["limit_ms"]})
    except BaseException as e:
        _emit({"kind": "test", "id": t["id"], "status": "error", "error": _err(e), "time_ms": 0})

_done()
'''


# --------------------------------------------------------------------------- javascript

JS_HARNESS = r'''
"use strict";
const vm = require("vm"), fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const nonce = payload.nonce, CAP = 65536;
const emit = o => fs.writeSync(1, nonce + JSON.stringify(o) + "\n");
let cap = "", capBytes = 0;
function show(x) { if (typeof x === "string") return x; try { return JSON.stringify(x); } catch (e) { return String(x); } }
function capture(...xs) {
  const line = xs.map(show).join(" ") + "\n";
  capBytes += line.length;
  if (cap.length < CAP) cap += line.slice(0, CAP - cap.length);
}
const done = () => emit({kind: "done", stdout: cap, stdout_bytes: capBytes});
const lineOf = e => { const m = /solution\.js:(\d+)/.exec(String(e && e.stack || "")); return m ? +m[1] : null; };
const errOf = e => ({type: (e && e.name) || "Error", message: String(e && e.message !== undefined ? e.message : e).slice(0, 300), line: lineOf(e)});

const ctx = vm.createContext({console: {log: capture, error: capture, warn: capture, info: capture, debug: capture},
                              __now: () => performance.now()});
let script;
try { script = new vm.Script(payload.code, {filename: "solution.js"}); }
catch (e) { emit({kind: "compile_error", error: errOf(e)}); done(); process.exit(0); }
try { script.runInContext(ctx, {timeout: 2000}); }
catch (e) {
  if (e && e.code === "ERR_SCRIPT_EXECUTION_TIMEOUT")
    emit({kind: "load_error", error: {type: "TimeoutError", message: "top-level code ran for more than 2 seconds (infinite loop outside the function?)", line: null}});
  else emit({kind: "load_error", error: errOf(e)});
  done(); process.exit(0);
}
const fname = payload.function;
let ok = false;
try { ok = vm.runInContext(`typeof ${fname} === "function"`, ctx); } catch (e) { ok = false; }
if (!ok) { emit({kind: "load_error", error: {type: "ReferenceError", message: `function '${fname}' is not defined`, line: null}}); done(); process.exit(0); }
const CALL = new vm.Script(`(() => { const __a = JSON.parse(__argsJson); const __t = __now(); const __r = ${fname}(...__a);
  const __ms = __now() - __t; return [JSON.stringify(__r === undefined ? null : __r), __ms]; })()`, {filename: "driver.js"});
function call(t) {
  ctx.__argsJson = JSON.stringify(t.args);
  const [json, ms] = CALL.runInContext(ctx, {timeout: Math.max(1, Math.round(t.limit_ms))});
  return [json === undefined ? null : JSON.parse(json), ms];
}
for (const t of payload.tests) {
  try {
    if (payload.mode === "bench") {
      call(t);
      let total = 0, reps = 0; const times = [];
      while (reps < 3 || (total < 20 && reps < 200)) { const [, ms] = call(t); times.push(ms); total += ms; reps++; }
      times.sort((a, b) => a - b);
      emit({kind: "bench", id: t.id, per_call_ms: times[times.length >> 1], reps});
    } else {
      const [got, ms] = call(t);
      emit({kind: "test", id: t.id, status: "ok", got, time_ms: Math.round(ms * 1000) / 1000});
    }
  } catch (e) {
    if (e && e.code === "ERR_SCRIPT_EXECUTION_TIMEOUT") emit({kind: "test", id: t.id, status: "timeout", time_ms: t.limit_ms});
    else emit({kind: "test", id: t.id, status: "error", error: errOf(e), time_ms: 0});
  }
}
done();
'''


# --------------------------------------------------------------------------- java

JAVA_DRIVER = r'''
final class Main {
    static java.io.PrintStream OUT;
    static final int SOL_LINES = __SOL_LINES__;
    static final class Bounded extends java.io.OutputStream {
        final java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
        long total = 0;
        public void write(int b) { total++; if (buf.size() < 65536) buf.write(b); }
    }
    // ---------------- tiny JSON reader for args
    static String src; static int pos;
    static Object parse(String s) { src = s; pos = 0; return val(); }
    static void ws() { while (pos < src.length() && Character.isWhitespace(src.charAt(pos))) pos++; }
    static Object val() {
        ws(); char c = src.charAt(pos);
        if (c == '[') {
            pos++; java.util.ArrayList<Object> a = new java.util.ArrayList<>(); ws();
            if (src.charAt(pos) == ']') { pos++; return a; }
            while (true) { a.add(val()); ws(); char d = src.charAt(pos++); if (d == ']') return a; }
        }
        if (c == '"') {
            pos++; StringBuilder b = new StringBuilder();
            while (true) {
                char d = src.charAt(pos++);
                if (d == '"') break;
                if (d == '\\') {
                    char e = src.charAt(pos++);
                    switch (e) {
                        case 'n': b.append('\n'); break; case 't': b.append('\t'); break;
                        case 'r': b.append('\r'); break; case 'b': b.append('\b'); break;
                        case 'f': b.append('\f'); break;
                        case 'u': b.append((char) Integer.parseInt(src.substring(pos, pos + 4), 16)); pos += 4; break;
                        default: b.append(e);
                    }
                } else b.append(d);
            }
            return b.toString();
        }
        if (src.startsWith("true", pos)) { pos += 4; return Boolean.TRUE; }
        if (src.startsWith("false", pos)) { pos += 5; return Boolean.FALSE; }
        if (src.startsWith("null", pos)) { pos += 4; return null; }
        int st = pos;
        while (pos < src.length() && "+-0123456789.eE".indexOf(src.charAt(pos)) >= 0) pos++;
        return Long.parseLong(src.substring(st, pos));
    }
    static int toInt(Object o) { return (int) (long) (Long) o; }
    static boolean toBool(Object o) { return (Boolean) o; }
    static String toStr(Object o) { return (String) o; }
    static int[] toIntArr(Object o) {
        java.util.List<?> l = (java.util.List<?>) o; int[] r = new int[l.size()];
        for (int i = 0; i < r.length; i++) r[i] = toInt(l.get(i)); return r;
    }
    static int[][] toIntArr2(Object o) {
        java.util.List<?> l = (java.util.List<?>) o; int[][] r = new int[l.size()][];
        for (int i = 0; i < r.length; i++) r[i] = toIntArr(l.get(i)); return r;
    }
    // ---------------- JSON writer for whatever the student returned
    static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 0x20 || c > 0x7e) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }
    static void ser(StringBuilder b, Object o) {
        if (o == null) { b.append("null"); return; }
        if (o instanceof Boolean || o instanceof Integer || o instanceof Long || o instanceof Short || o instanceof Byte) { b.append(o); return; }
        if (o instanceof Double || o instanceof Float) { double d = ((Number) o).doubleValue(); b.append(Double.isFinite(d) ? Double.toString(d) : "null"); return; }
        if (o instanceof Character || o instanceof CharSequence) { b.append(q(o.toString())); return; }
        if (o instanceof int[]) { int[] a = (int[]) o; b.append('['); for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } b.append(']'); return; }
        if (o instanceof long[]) { long[] a = (long[]) o; b.append('['); for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } b.append(']'); return; }
        if (o instanceof boolean[]) { boolean[] a = (boolean[]) o; b.append('['); for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } b.append(']'); return; }
        if (o instanceof Object[]) { Object[] a = (Object[]) o; b.append('['); for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); ser(b, a[i]); } b.append(']'); return; }
        if (o instanceof java.util.Collection) { b.append('['); boolean f = true; for (Object x : (java.util.Collection<?>) o) { if (!f) b.append(','); f = false; ser(b, x); } b.append(']'); return; }
        b.append(q(o.toString()));
    }
    static String ser(Object o) { StringBuilder b = new StringBuilder(); ser(b, o); return b.toString(); }
    static Object call(java.util.List<?> a) throws Throwable {
        Solution sol = new Solution();
        return __CALL__;
    }
    static void emit(String nonce, String json) { OUT.print(nonce + json + "\n"); OUT.flush(); }
    static String err(Throwable e) {
        int line = -1;
        for (StackTraceElement f : e.getStackTrace()) {
            if ("Main.java".equals(f.getFileName()) && f.getLineNumber() > 0 && f.getLineNumber() <= SOL_LINES) { line = f.getLineNumber(); break; }
        }
        String msg = String.valueOf(e.getMessage());
        if (msg.length() > 300) msg = msg.substring(0, 300);
        return "{\"type\":" + q(e.getClass().getSimpleName()) + ",\"message\":" + q(msg) + ",\"line\":" + (line > 0 ? line : "null") + "}";
    }
    static double[] timed(java.util.List<?> args, Object[] box, long limitMs) throws InterruptedException {
        final double[] ms = {0};
        Thread th = new Thread(null, () -> {
            try { long t0 = System.nanoTime(); box[0] = call(args); ms[0] = (System.nanoTime() - t0) / 1e6; }
            catch (Throwable e) { box[1] = e; }
        }, "solution", 512L << 20);
        th.setDaemon(true); th.start(); th.join(limitMs);
        return th.isAlive() ? null : ms;
    }
    public static void main(String[] argv) throws Exception {
        OUT = new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), false, "UTF-8");
        Bounded cap = new Bounded();
        java.io.PrintStream capPs = new java.io.PrintStream(cap, true, "UTF-8");
        System.setOut(capPs); System.setErr(capPs);
        java.io.BufferedReader in = new java.io.BufferedReader(new java.io.InputStreamReader(System.in, "UTF-8"));
        String nonce = in.readLine(), mode = in.readLine();
        int n = Integer.parseInt(in.readLine().trim());
        String[] ids = new String[n]; long[] lim = new long[n]; String[] raw = new String[n];
        for (int i = 0; i < n; i++) { ids[i] = in.readLine(); lim[i] = Long.parseLong(in.readLine().trim()); raw[i] = in.readLine(); }
        for (int i = 0; i < n; i++) {
            java.util.List<?> args = (java.util.List<?>) parse(raw[i]);
            Object[] box = new Object[2];
            if (mode.equals("bench")) {
                double[] w = timed((java.util.List<?>) parse(raw[i]), box, lim[i]);
                if (w == null) { emit(nonce, "{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"timeout\",\"time_ms\":" + lim[i] + "}"); break; }
                double total = 0; int reps = 0; java.util.ArrayList<Double> times = new java.util.ArrayList<>();
                while (reps < 3 || (total < 20 && reps < 200)) {
                    double[] m = timed((java.util.List<?>) parse(raw[i]), box, lim[i]);
                    if (m == null) break;
                    times.add(m[0]); total += m[0]; reps++;
                }
                java.util.Collections.sort(times);
                if (!times.isEmpty()) emit(nonce, "{\"kind\":\"bench\",\"id\":" + q(ids[i]) + ",\"per_call_ms\":" + times.get(times.size() / 2) + ",\"reps\":" + reps + "}");
                continue;
            }
            double[] ms = timed(args, box, lim[i]);
            if (ms == null) {
                emit(nonce, "{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"timeout\",\"time_ms\":" + lim[i] + "}");
                for (int j = i + 1; j < n; j++) emit(nonce, "{\"kind\":\"test\",\"id\":" + q(ids[j]) + ",\"status\":\"skipped\"}");
                break;
            }
            if (box[1] != null) emit(nonce, "{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"error\",\"error\":" + err((Throwable) box[1]) + ",\"time_ms\":0}");
            else emit(nonce, "{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"ok\",\"got\":" + ser(box[0]) + ",\"time_ms\":" + ms[0] + "}");
        }
        capPs.flush();
        String out = new String(cap.buf.toByteArray(), "UTF-8");
        emit(nonce, "{\"kind\":\"done\",\"stdout\":" + q(out) + ",\"stdout_bytes\":" + cap.total + "}");
        Runtime.getRuntime().halt(0);
    }
}
'''


def java_program(code: str, fn: str, params: list[tuple[str, str]]) -> str:
    # Solution must not be public in a single-file program; blank the keyword so columns survive.
    code = re.sub(r"(?m)^(\s*)public(\s+(?:final\s+)?class\s+Solution\b)", lambda m: m.group(1) + "      " + m.group(2), code)
    code = code.rstrip("\n") + "\n"
    sol_lines = code.count("\n")
    name = function_name(fn, "java")
    call = f"sol.{name}(" + ", ".join(f"{JAVA_CONV[t]}(a.get({i}))" for i, (_, t) in enumerate(params)) + ")"
    return code + JAVA_DRIVER.replace("__SOL_LINES__", str(sol_lines)).replace("__CALL__", call)


# --------------------------------------------------------------------------- c++

CPP_PRELUDE = """#include <bits/stdc++.h>
#include <unistd.h>
using namespace std;
#line 1 "solution.cpp"
"""

CPP_DRIVER = r'''
#line 1 "driver.cpp"
namespace lcsd {
struct V { int k = 0; long long n = 0; bool b = false; std::string s; std::vector<V> a; };
struct Reader {
    const std::string& src; size_t i = 0;
    explicit Reader(const std::string& s) : src(s) {}
    void ws() { while (i < src.size() && isspace((unsigned char)src[i])) i++; }
    static void put(std::string& o, unsigned cp) {
        if (cp < 256) { o += (char)cp; return; }           // byte-per-char for code points < 256
        if (cp < 0x800) { o += (char)(0xC0 | (cp >> 6)); o += (char)(0x80 | (cp & 0x3F)); return; }
        o += (char)(0xE0 | (cp >> 12)); o += (char)(0x80 | ((cp >> 6) & 0x3F)); o += (char)(0x80 | (cp & 0x3F));
    }
    V val() {
        ws(); V v; char c = src[i];
        if (c == '[') { i++; v.k = 4; ws(); if (src[i] == ']') { i++; return v; }
            while (true) { v.a.push_back(val()); ws(); char d = src[i++]; if (d == ']') return v; } }
        if (c == '"') { i++; v.k = 3;
            while (true) { char d = src[i++]; if (d == '"') break;
                if (d == '\\') { char e = src[i++];
                    switch (e) { case 'n': v.s += '\n'; break; case 't': v.s += '\t'; break; case 'r': v.s += '\r'; break;
                        case 'b': v.s += '\b'; break; case 'f': v.s += '\f'; break;
                        case 'u': put(v.s, (unsigned)std::stoul(src.substr(i, 4), nullptr, 16)); i += 4; break;
                        default: v.s += e; } }
                else v.s += d; }
            return v; }
        if (src.compare(i, 4, "true") == 0) { i += 4; v.k = 1; v.b = true; return v; }
        if (src.compare(i, 5, "false") == 0) { i += 5; v.k = 1; return v; }
        if (src.compare(i, 4, "null") == 0) { i += 4; return v; }
        size_t st = i; while (i < src.size() && strchr("+-0123456789", src[i])) i++;
        v.k = 2; v.n = std::stoll(src.substr(st, i - st)); return v;
    }
};
inline int toInt(const V& v) { return (int)v.n; }
inline bool toBool(const V& v) { return v.b; }
inline std::string toStr(const V& v) { return v.s; }
inline std::vector<int> toIntArr(const V& v) { std::vector<int> r; for (auto& x : v.a) r.push_back(toInt(x)); return r; }
inline std::vector<std::vector<int>> toIntArr2(const V& v) { std::vector<std::vector<int>> r; for (auto& x : v.a) r.push_back(toIntArr(x)); return r; }
inline std::string q(const std::string& s) {
    std::string o = "\"";
    for (unsigned char c : s) { if (c == '"' || c == '\\') { o += '\\'; o += (char)c; }
        else if (c < 0x20 || c > 0x7e) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); o += b; } else o += (char)c; }
    return o + "\"";
}
inline void ser(std::string& o, bool x) { o += x ? "true" : "false"; }
inline void ser(std::string& o, int x) { o += std::to_string(x); }
inline void ser(std::string& o, long x) { o += std::to_string(x); }
inline void ser(std::string& o, long long x) { o += std::to_string(x); }
inline void ser(std::string& o, unsigned x) { o += std::to_string(x); }
inline void ser(std::string& o, unsigned long x) { o += std::to_string(x); }
inline void ser(std::string& o, double x) { o += std::isfinite(x) ? std::to_string(x) : std::string("null"); }
inline void ser(std::string& o, char x) { o += q(std::string(1, x)); }
inline void ser(std::string& o, const std::string& x) { o += q(x); }
inline void ser(std::string& o, const char* x) { o += q(x ? x : ""); }
template <class T> void ser(std::string& o, const std::vector<T>& v) {
    o += '['; bool f = true; for (const auto& x : v) { if (!f) o += ','; f = false; ser(o, x); } o += ']';
}
inline std::string ser(const auto& x) { std::string o; ser(o, x); return o; }
FILE* RES;
std::string NONCE;
inline void emit(const std::string& json) { std::string l = NONCE + json + "\n"; fwrite(l.data(), 1, l.size(), RES); fflush(RES); }
struct Outcome { std::mutex m; std::condition_variable cv; bool done = false; std::string json, err; double ms = 0; };
inline std::string call(const std::vector<V>& a, double& ms) {
    Solution sol;
    __CONVERT__
    auto t0 = std::chrono::steady_clock::now();
    auto r = __CALL__;
    ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    return ser(r);
}
// returns false on timeout
inline bool timed(const std::vector<V>& a, long long limit_ms, std::shared_ptr<Outcome> out) {
    std::thread([a, out]() {
        std::string json, err; double ms = 0;
        try { json = call(a, ms); }
        catch (const std::out_of_range& e) { err = "{\"type\":\"out_of_range\",\"message\":" + q(e.what()) + ",\"line\":null}"; }
        catch (const std::bad_alloc& e) { err = "{\"type\":\"bad_alloc\",\"message\":\"ran out of memory\",\"line\":null}"; }
        catch (const std::exception& e) { err = "{\"type\":\"exception\",\"message\":" + q(e.what()) + ",\"line\":null}"; }
        catch (...) { err = "{\"type\":\"exception\",\"message\":\"unknown exception\",\"line\":null}"; }
        std::lock_guard<std::mutex> g(out->m); out->json = json; out->err = err; out->ms = ms; out->done = true; out->cv.notify_all();
    }).detach();
    std::unique_lock<std::mutex> g(out->m);
    return out->cv.wait_for(g, std::chrono::milliseconds(limit_ms), [&] { return out->done; });
}
}  // namespace lcsd

int main() {
    using namespace lcsd;
    RES = fdopen(dup(1), "w");
    if (!freopen("stdout.txt", "w", stdout)) freopen("/dev/null", "w", stdout);
    std::string mode, line; std::getline(std::cin, NONCE); std::getline(std::cin, mode);
    std::getline(std::cin, line); int n = std::stoi(line);
    std::vector<std::string> ids(n), raw(n); std::vector<long long> lim(n);
    for (int i = 0; i < n; i++) { std::getline(std::cin, ids[i]); std::getline(std::cin, line); lim[i] = std::stoll(line); std::getline(std::cin, raw[i]); }
    for (int i = 0; i < n; i++) {
        Reader rd(raw[i]); V args = rd.val();
        if (mode == "bench") {
            auto w = std::make_shared<Outcome>();
            if (!timed(args.a, lim[i], w)) { emit("{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"timeout\",\"time_ms\":" + std::to_string(lim[i]) + "}"); break; }
            std::vector<double> times; double total = 0; int reps = 0;
            while (reps < 3 || (total < 20 && reps < 200)) {
                auto o = std::make_shared<Outcome>();
                if (!timed(args.a, lim[i], o)) break;
                times.push_back(o->ms); total += o->ms; reps++;
            }
            std::sort(times.begin(), times.end());
            if (!times.empty()) emit("{\"kind\":\"bench\",\"id\":" + q(ids[i]) + ",\"per_call_ms\":" + std::to_string(times[times.size() / 2]) + ",\"reps\":" + std::to_string(reps) + "}");
            continue;
        }
        auto o = std::make_shared<Outcome>();
        if (!timed(args.a, lim[i], o)) {
            emit("{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"timeout\",\"time_ms\":" + std::to_string(lim[i]) + "}");
            for (int j = i + 1; j < n; j++) emit("{\"kind\":\"test\",\"id\":" + q(ids[j]) + ",\"status\":\"skipped\"}");
            break;
        }
        std::lock_guard<std::mutex> g(o->m);
        if (!o->err.empty()) emit("{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"error\",\"error\":" + o->err + ",\"time_ms\":0}");
        else emit("{\"kind\":\"test\",\"id\":" + q(ids[i]) + ",\"status\":\"ok\",\"got\":" + o->json + ",\"time_ms\":" + std::to_string(o->ms) + "}");
    }
    fflush(stdout);
    std::string cap; long long total = 0;
    if (FILE* f = fopen("stdout.txt", "rb")) {
        char buf[65536]; size_t k = fread(buf, 1, sizeof buf, f); cap.assign(buf, k);
        fseek(f, 0, SEEK_END); total = ftell(f); fclose(f);
    }
    emit("{\"kind\":\"done\",\"stdout\":" + q(cap) + ",\"stdout_bytes\":" + std::to_string(total) + "}");
    _Exit(0);
}
'''


def cpp_program(code: str, fn: str, params: list[tuple[str, str]]) -> str:
    name = function_name(fn, "cpp")
    convert = " ".join(f"auto x{i} = {CPP_CONV[t]}(a[{i}]);" for i, (_, t) in enumerate(params))
    call = f"sol.{name}(" + ", ".join(f"x{i}" for i in range(len(params))) + ")"
    return CPP_PRELUDE + code.rstrip("\n") + "\n" + CPP_DRIVER.replace("__CONVERT__", convert).replace("__CALL__", call)

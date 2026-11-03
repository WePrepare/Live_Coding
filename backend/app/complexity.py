"""Complexity estimation (FR-7.8, FR-7.9, §6.6) and approach concepts.

Two independent estimates, because students state the complexity they meant to write (Trap 3):
  static     from the AST: loop nesting, halving loops, recursion shape, hidden O(n) operations
             inside loops (`x in list`, `list.index`, slicing, sort). Python uses `ast`;
             Java / C++ / JavaScript use tree-sitter. Low confidence by construction: a hypothesis.
  empirical  from timed runs at n in {100..1600}: fit log t = k log n + c and classify by k,
             only when R^2 > 0.9 (EC-7.12: otherwise "inconclusive", never a guess).

Concepts ("hash_map", "sorting", "nested_loops", ...) are shared with phase labelling and
narration alignment, so code and speech are mapped onto the same vocabulary.
"""
from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass, field, asdict

# --------------------------------------------------------------------------- classes

ORDER = ["O(1)", "O(log n)", "O(n)", "O(n log n)", "O(n^2)", "O(n^2 log n)", "O(n^3)", "O(2^n)"]


def rank(c: str | None) -> int | None:
    if not c:
        return None
    c = normalize(c)
    return ORDER.index(c) if c in ORDER else None


def normalize(c: str) -> str:
    s = c.replace(" ", "").replace("²", "^2").replace("³", "^3").replace("*", "").lower()
    s = s.replace("logn", "log n").replace("nlog n", "n log n")
    table = {"o(1)": "O(1)", "o(log n)": "O(log n)", "o(n)": "O(n)", "o(n log n)": "O(n log n)",
             "o(n^2)": "O(n^2)", "o(nn)": "O(n^2)", "o(n2)": "O(n^2)", "o(n^2log n)": "O(n^2 log n)",
             "o(n^2 log n)": "O(n^2 log n)", "o(n^3)": "O(n^3)", "o(n3)": "O(n^3)", "o(2^n)": "O(2^n)"}
    return table.get(s, c)


@dataclass(order=True, frozen=True)
class Cost:
    poly: int = 0          # power of n
    logs: int = 0          # power of log n
    exp: bool = False      # exponential

    def __mul__(self, o: "Cost") -> "Cost":
        return Cost(self.poly + o.poly, self.logs + o.logs, self.exp or o.exp)

    def label(self) -> str:
        if self.exp:
            return "O(2^n)"
        if self.poly == 0:
            return "O(1)" if self.logs == 0 else "O(log n)"
        p = "n" if self.poly == 1 else f"n^{self.poly}"
        lab = f"O({p}{' log n' if self.logs else ''})"
        return lab if lab in ORDER else (f"O(n^{self.poly})" if self.poly > 3 else lab)

    def key(self):
        return (self.exp, self.poly, self.logs)


ONE, LOG, N, NLOGN = Cost(), Cost(0, 1), Cost(1), Cost(1, 1)


def _max(a: Cost, b: Cost) -> Cost:
    return a if a.key() >= b.key() else b


@dataclass
class StaticEstimate:
    complexity: str | None
    confidence: float
    reasons: list[str] = field(default_factory=list)
    hotspot_line: int | None = None       # where the dominant cost sits (for "look at line 5" probes)
    loop_depth: int = 0
    parser: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- python static

_SEQ_PARAM_TYPES = {"int[]", "int[][]", "str"}


class _PyCost:
    def __init__(self, fn: ast.FunctionDef, seq_params: set[str]):
        self.fn = fn
        self.lists: set[str] = set(seq_params)
        self.hashes: set[str] = set()
        self.reasons: list[str] = []
        self.hot: tuple[Cost, int] = (ONE, fn.lineno)
        self.uncertain = 0
        self._collect_types(fn)

    def _collect_types(self, fn):
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign):
                kind = self._kind(node.value)
                for t in node.targets:
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name) and kind:
                            (self.lists if kind == "list" else self.hashes).add(n.id)

    @staticmethod
    def _kind(v) -> str | None:
        if isinstance(v, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)):
            return "hash"
        if isinstance(v, (ast.List, ast.ListComp, ast.JoinedStr)) or (isinstance(v, ast.Constant) and isinstance(v.value, str)):
            return "list"
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name):
            if v.func.id in ("dict", "set", "defaultdict", "Counter", "frozenset", "OrderedDict"):
                return "hash"
            if v.func.id in ("list", "sorted", "str", "tuple"):
                return "list"
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr in ("defaultdict", "Counter"):
            return "hash"
        return None

    def _note(self, cost: Cost, line: int, reason: str):
        self.reasons.append(f"line {line}: {reason}")
        if cost.key() > self.hot[0].key():
            self.hot = (cost, line)

    # expression-level costs (things that are O(n) or O(n log n) per evaluation)
    def expr_cost(self, node: ast.AST, outer: Cost) -> Cost:
        best = ONE
        for n in ast.walk(node):
            c = ONE
            if isinstance(n, ast.Compare) and any(isinstance(op, (ast.In, ast.NotIn)) for op in n.ops):
                right = n.comparators[-1]
                if isinstance(right, ast.Name) and right.id in self.lists and right.id not in self.hashes:
                    c = N
                    if outer.poly >= 1:
                        self._note(outer * c, n.lineno, f"`in {right.id}` scans a list inside a loop (hidden O(n))")
                elif isinstance(right, (ast.List, ast.Tuple)) and len(getattr(right, "elts", [])) > 8:
                    c = N
            elif isinstance(n, ast.Call):
                f = n.func
                name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
                recv = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else None
                if name in ("sorted",) or (name == "sort" and isinstance(f, ast.Attribute)):
                    c = NLOGN
                    self._note(outer * c, n.lineno, "sorting is O(n log n)")
                elif name in ("index", "count", "remove") and recv in self.lists:
                    c = N
                    if outer.poly >= 1:
                        self._note(outer * c, n.lineno, f"`{recv}.{name}()` is O(n) inside a loop")
                elif name == "insert" and recv in self.lists and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == 0:
                    c = N
                    self._note(outer * c, n.lineno, f"`{recv}.insert(0, ...)` shifts the whole list")
                elif name == "pop" and recv in self.lists and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == 0:
                    c = N
                    self._note(outer * c, n.lineno, f"`{recv}.pop(0)` shifts the whole list")
                elif name in ("sum", "min", "max", "any", "all", "list", "set", "dict", "reversed", "len") and len(n.args) == 1 \
                        and not isinstance(n.args[0], ast.Constant) and name != "len":
                    a = n.args[0]
                    if isinstance(a, (ast.Name, ast.Subscript, ast.GeneratorExp, ast.ListComp, ast.Call)):
                        c = N
                        if outer.poly >= 1:
                            self._note(outer * c, n.lineno, f"`{name}(...)` walks the whole sequence inside a loop")
            elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice) and isinstance(n.ctx, ast.Load):
                c = N
                if outer.poly >= 1:
                    self._note(outer * c, n.lineno, "slicing copies the sequence inside a loop")
            elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                c = Cost(len(n.generators))
            best = _max(best, c)
        return best

    def loop_factor(self, node) -> Cost:
        if isinstance(node, ast.For):
            it = node.iter
            if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range":
                args = it.args
                if all(isinstance(a, ast.Constant) for a in args):
                    return ONE
                if len(args) == 3 and isinstance(args[2], ast.Constant) and isinstance(args[2].value, int) \
                        and abs(args[2].value) > 1 and False:
                    return N
            if isinstance(it, (ast.List, ast.Tuple, ast.Constant)):
                return ONE
            return N
        if isinstance(node, ast.While):
            if self._halving(node):
                return LOG
            self.uncertain += 1
            return N
        return N

    @staticmethod
    def _halving(node) -> bool:
        for n in ast.walk(node):
            if isinstance(n, ast.AugAssign) and isinstance(n.op, (ast.FloorDiv, ast.RShift, ast.Mult, ast.LShift, ast.Div)) \
                    and isinstance(n.value, ast.Constant) and n.value.value == 2 or \
                    isinstance(n, ast.AugAssign) and isinstance(n.op, ast.RShift):
                return True
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.BinOp) and isinstance(n.value.op, (ast.FloorDiv, ast.RShift)):
                return True
            if isinstance(n, ast.Name) and n.id in ("mid", "middle", "m") and isinstance(n.ctx, ast.Store):
                return True
        return False

    def block(self, stmts, outer: Cost) -> Cost:
        best = ONE
        for s in stmts:
            best = _max(best, self.stmt(s, outer))
        return best

    def stmt(self, s, outer: Cost) -> Cost:
        if isinstance(s, (ast.For, ast.While, ast.AsyncFor)):
            f = self.loop_factor(s)
            inner = outer * f
            if f.key() > ONE.key():
                self._note(inner, s.lineno, f"loop at depth {inner.poly}" + (" halves the range" if f == LOG else ""))
            body = self.block(s.body, inner)
            if isinstance(s, ast.While):        # the condition runs every iteration
                return _max(f * _max(self.expr_cost(s.test, inner), body), self.block(s.orelse, outer))
            # the iterable is evaluated once, before the loop
            return _max(_max(self.expr_cost(s.iter, outer), f * body), self.block(s.orelse, outer))
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return ONE                 # nested definitions are costed where they are called (not modelled)
        cost = ONE
        for field_name in ("test", "value", "targets", "target", "iter", "exc"):
            v = getattr(s, field_name, None)
            if v is None:
                continue
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, ast.AST):
                    cost = _max(cost, self.expr_cost(x, outer))
        for blk in ("body", "orelse", "finalbody", "handlers"):
            b = getattr(s, blk, None)
            if b:
                cost = _max(cost, self.block(b, outer))
        return cost

    def recursion(self) -> Cost | None:
        name = self.fn.name
        calls = [n for n in ast.walk(self.fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]
        if not calls:
            return None
        memo = any(isinstance(d, (ast.Name, ast.Attribute, ast.Call)) and "cache" in ast.unparse(d) for d in self.fn.decorator_list) \
            or "memo" in ast.unparse(self.fn)
        halving = any(re.search(r"//\s*2|>>\s*1|\bmid\b", ast.unparse(c)) for c in calls)
        self.uncertain += 1
        if len(calls) >= 2 and not memo:
            if halving:
                self._note(NLOGN, calls[0].lineno, "two recursive calls on halves (divide and conquer)")
                return NLOGN
            self._note(Cost(exp=True), calls[0].lineno, "two recursive calls per frame without memoisation")
            return Cost(exp=True)
        if halving:
            self._note(LOG, calls[0].lineno, "one recursive call on half the input")
            return LOG
        self._note(N, calls[0].lineno, "one recursive call per element" + (" (memoised)" if memo else ""))
        return N


def static_python(code: str, function: str, params: list[tuple[str, str]] | None = None) -> StaticEstimate:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return StaticEstimate(None, 0.0, ["code doesn't parse"], parser="ast")
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == function), None)
    if fn is None:
        return StaticEstimate(None, 0.0, [f"function {function} not found"], parser="ast")
    seq = {p for p, t in (params or []) if t in _SEQ_PARAM_TYPES}
    pc = _PyCost(fn, seq)
    cost = pc.block(fn.body, ONE)
    rec = pc.recursion()
    if rec is not None:
        cost = _max(cost, rec)
    # helper functions defined at module level and called from the target: take the max
    helpers = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name != function}
    for call in (n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in helpers):
        h = _PyCost(helpers[call.func.id], seq)
        cost = _max(cost, h.block(helpers[call.func.id].body, ONE))
        pc.reasons += h.reasons
    conf = max(0.3, 0.75 - 0.15 * pc.uncertain)
    depth = _py_loop_depth(fn)
    return StaticEstimate(cost.label(), round(conf, 2), pc.reasons[:6], pc.hot[1], depth, "ast")


def _py_loop_depth(node, depth=0) -> int:
    best = depth
    for c in ast.iter_child_nodes(node):
        inc = 1 if isinstance(c, (ast.For, ast.While, ast.comprehension)) else 0
        best = max(best, _py_loop_depth(c, depth + inc))
    return best


# --------------------------------------------------------------------------- tree-sitter static (Java / C++ / JS)

_TS = {}


def _parser(lang: str):
    if lang in _TS:
        return _TS[lang]
    try:
        from tree_sitter import Language, Parser
        if lang == "java":
            import tree_sitter_java as m
        elif lang == "cpp":
            import tree_sitter_cpp as m
        elif lang == "javascript":
            import tree_sitter_javascript as m
        else:
            return None
        _TS[lang] = Parser(Language(m.language()))
    except Exception:
        _TS[lang] = None
    return _TS[lang]


LOOP_NODES = {"for_statement", "enhanced_for_statement", "while_statement", "do_statement",
              "for_range_loop", "for_in_statement"}
FUNC_NODES = {"method_declaration", "function_definition", "function_declaration", "method_definition",
              "arrow_function", "function_expression", "lambda_expression"}
CALL_NODES = {"method_invocation", "call_expression"}
HASH_TYPES = re.compile(r"\b(Hash|Tree|Linked)?(Map|Set)\b|unordered_(map|set)|\bmap<|\bset<|new (Map|Set)\(|HashMap|HashSet")
LIST_TYPES = re.compile(r"\b(Array)?List<|\bvector<|\bdeque<|\[\]\s*\w+|= \[|new Array")


def _text(n) -> str:
    return n.text.decode("utf-8", "replace")


class _TsCost:
    def __init__(self, lang: str, fn_node, src: str):
        self.lang = lang
        self.fn = fn_node
        self.reasons: list[str] = []
        self.hot = (ONE, fn_node.start_point[0] + 1)
        self.uncertain = 0
        self.lists, self.hashes = self._types(src)

    @staticmethod
    def _types(src: str):
        lists, hashes = set(), set()
        for m in re.finditer(r"([\w<>,\s:\[\]]+?)\s+(\w+)\s*(=|;|\)|,)", src):
            decl, name = m.group(1), m.group(2)
            if HASH_TYPES.search(decl):
                hashes.add(name)
            elif LIST_TYPES.search(decl + " ") or decl.strip().endswith("[]") or "vector" in decl or "List" in decl:
                lists.add(name)
        for m in re.finditer(r"(?:const|let|var)\s+(\w+)\s*=\s*(new (Map|Set)\(|\[|\{)", src):
            (hashes if m.group(3) or m.group(2) == "{" else lists).add(m.group(1))
        return lists, hashes

    def _note(self, cost, line, reason):
        self.reasons.append(f"line {line}: {reason}")
        if cost.key() > self.hot[0].key():
            self.hot = (cost, line)

    def loop_factor(self, node) -> Cost:
        t = _text(node)
        head = t.split("{", 1)[0]
        if node.type in ("enhanced_for_statement", "for_range_loop", "for_in_statement"):
            return N
        if node.type == "for_statement":
            if re.search(r"(\*=|/=|>>=|<<=)\s*2|>>=\s*1|<<=\s*1", head):
                return LOG
            if re.search(r"<=?\s*\d+\s*;", head) and not re.search(r"<=?\s*\d{4,}", head):
                return ONE
            return N
        if re.search(r"\bmid\b|/\s*2|>>\s*1|(/=|>>=)\s*[12]", t):
            return LOG
        self.uncertain += 1
        return N

    @staticmethod
    def call_parts(node) -> tuple[str, str]:
        """(receiver, method name) of a call node, e.g. ('Arrays', 'sort') or ('nums', 'indexOf')."""
        if node.type == "method_invocation":                       # java
            nm, obj = node.child_by_field_name("name"), node.child_by_field_name("object")
            return (_text(obj) if obj else "", _text(nm) if nm else "")
        fn = node.child_by_field_name("function")
        if fn is None:
            return "", ""
        if fn.type in ("member_expression", "field_expression"):  # js / c++ obj.m(...)
            prop = fn.child_by_field_name("property") or fn.child_by_field_name("field")
            obj = fn.child_by_field_name("object") or fn.child_by_field_name("argument")
            return (_text(obj) if obj else "", _text(prop) if prop else "")
        if fn.type == "qualified_identifier":                      # c++ std::sort
            nm = fn.child_by_field_name("name")
            scope = fn.child_by_field_name("scope")
            return (_text(scope) if scope else "", _text(nm) if nm else _text(fn))
        if fn.type == "template_function":
            nm = fn.child_by_field_name("name")
            return "", _text(nm) if nm else ""
        return "", _text(fn)

    def call_cost(self, node, outer: Cost) -> Cost:
        t = _text(node)
        line = node.start_point[0] + 1
        recv, name = self.call_parts(node)
        base = re.split(r"[.\[(]", recv)[-1] if recv else ""
        base = recv.rsplit(".", 1)[-1] if "." in recv else recv
        if name in ("sort", "stable_sort"):
            self._note(outer * NLOGN, line, "sorting is O(n log n)")
            return NLOGN
        literal = bool(re.match(r"""^\s*["'`\[]""", recv)) and len(recv) < 40     # "([{".includes(ch) is O(1)
        if name in ("contains", "indexOf", "includes", "lastIndexOf", "remove", "count") and base and not literal \
                and base not in self.hashes:
            if base in self.lists or self.lang == "javascript" or base.endswith("s"):
                if outer.poly >= 1:
                    self._note(outer * N, line, f"`{base}.{name}()` scans a list inside a loop (hidden O(n))")
                return N
        if name == "find" and recv in ("", "std") and self.lang == "cpp":
            if outer.poly >= 1:
                self._note(outer * N, line, "std::find scans the range inside a loop")
            return N
        if name in ("slice", "splice", "substring", "substr", "concat", "shift", "unshift") and outer.poly >= 1:
            self._note(outer * N, line, f"`{name}()` copies or shifts the sequence inside a loop")
            return N
        if name in ("insert", "erase") and ".begin()" in t and outer.poly >= 1:
            self._note(outer * N, line, f"`{name}` at the front shifts the whole vector")
            return N
        return ONE

    def walk(self, node, outer: Cost) -> Cost:
        best = ONE
        for c in node.children:
            if c.type in FUNC_NODES and c is not self.fn:
                continue
            if c.type in LOOP_NODES:
                f = self.loop_factor(c)
                inner = outer * f
                if f.key() > ONE.key():
                    self._note(inner, c.start_point[0] + 1, f"loop at depth {inner.poly}" + (" halves the range" if f == LOG else ""))
                best = _max(best, f * self.walk(c, inner))
                continue
            if c.type in CALL_NODES:
                best = _max(best, self.call_cost(c, outer))
            if c.type == "spread_element" and outer.poly >= 1:
                self._note(outer * N, c.start_point[0] + 1, "spread copies the array inside a loop")
                best = _max(best, N)
            best = _max(best, self.walk(c, outer))
        return best

    def recursion(self, name: str) -> Cost | None:
        calls = []

        def visit(n):
            if n.type in CALL_NODES and re.match(rf"(this\.)?{re.escape(name)}\s*\(", _text(n)):
                calls.append(n)
            for c in n.children:
                visit(c)
        visit(self.fn)
        if not calls:
            return None
        self.uncertain += 1
        memo = "memo" in _text(self.fn) or "dp[" in _text(self.fn)
        halving = any(re.search(r"/\s*2|>>\s*1|\bmid\b", _text(c)) for c in calls)
        line = calls[0].start_point[0] + 1
        if len(calls) >= 2 and not memo:
            if halving:
                self._note(NLOGN, line, "two recursive calls on halves (divide and conquer)")
                return NLOGN
            self._note(Cost(exp=True), line, "two recursive calls per frame without memoisation")
            return Cost(exp=True)
        if halving:
            self._note(LOG, line, "one recursive call on half the input")
            return LOG
        self._note(N, line, "one recursive call per element")
        return N


def _fn_name_of(node) -> str:
    for c in node.children:
        if c.type in ("identifier", "property_identifier", "field_identifier"):
            return _text(c)
        if c.type in ("function_declarator",):
            return _fn_name_of(c)
    return ""


def static_ts(code: str, function: str, lang: str) -> StaticEstimate:
    parser = _parser(lang)
    if parser is None:
        return _static_braces(code, lang)
    src = code.encode("utf-8")
    tree = parser.parse(src)
    target = None
    funcs = []

    def find(n):
        nonlocal target
        if n.type in ("method_declaration", "function_definition", "function_declaration", "method_definition"):
            nm = _fn_name_of(n)
            funcs.append((nm, n))
            if nm == function and target is None:
                target = n
        if n.type == "variable_declarator" and target is None:
            kids = n.children
            if kids and _text(kids[0]) == function and any(k.type in ("arrow_function", "function_expression") for k in kids):
                target = next(k for k in kids if k.type in ("arrow_function", "function_expression"))
        for c in n.children:
            find(c)
    find(tree.root_node)
    if target is None:
        return StaticEstimate(None, 0.0, [f"function {function} not found"], parser="tree-sitter")
    tc = _TsCost(lang, target, code)
    cost = tc.walk(target, ONE)
    rec = tc.recursion(function)
    if rec is not None:
        cost = _max(cost, rec)
    for nm, node in funcs:
        if nm and nm != function and re.search(rf"\b{re.escape(nm)}\s*\(", _text(target)):
            h = _TsCost(lang, node, code)
            cost = _max(cost, h.walk(node, ONE))
            tc.reasons += h.reasons
    depth = _ts_depth(target)
    conf = max(0.25, 0.65 - 0.15 * tc.uncertain)
    return StaticEstimate(cost.label(), round(conf, 2), tc.reasons[:6], tc.hot[1], depth, "tree-sitter")


def _ts_depth(node, d=0) -> int:
    best = d
    for c in node.children:
        best = max(best, _ts_depth(c, d + (1 if c.type in LOOP_NODES else 0)))
    return best


def _static_braces(code: str, lang: str) -> StaticEstimate:
    """Fallback when tree-sitter isn't installed: loop keywords by brace depth."""
    depth = best = 0
    stack = []
    for tok in re.finditer(r"\b(for|while)\b|[{}]", re.sub(r"//.*|/\*.*?\*/|\"(\\.|[^\"])*\"", "", code, flags=re.S)):
        t = tok.group(0)
        if t in ("for", "while"):
            stack.append("loop?")
        elif t == "{":
            if stack and stack[-1] == "loop?":
                stack[-1] = "loop"
                depth += 1
                best = max(best, depth)
            else:
                stack.append("{")
        elif stack:
            if stack.pop() == "loop":
                depth -= 1
    return StaticEstimate(Cost(best).label(), 0.25, [f"{best} nested loop level(s), counted by braces"], None, best, "braces")


def static_estimate(code: str, function: str, lang: str, params=None) -> StaticEstimate:
    from .languages import function_name
    if lang == "python":
        return static_python(code, function, params)
    if lang in ("java", "cpp", "javascript"):
        return static_ts(code, function_name(function, lang), lang)
    return _static_braces(code, lang)


# --------------------------------------------------------------------------- empirical

@dataclass
class EmpiricalEstimate:
    complexity: str | None
    k: float | None
    r2: float
    points: list[tuple[int, float]]
    state: str            # measured | inconclusive | skipped
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def fit(points: list[tuple[int, float]]) -> tuple[float, float]:
    """Least squares on log t = k log n + c. Returns (k, R^2)."""
    pts = [(math.log(n), math.log(max(t, 1e-6))) for n, t in points if t > 0]
    if len(pts) < 3:
        return 0.0, 0.0
    xs, ys = zip(*pts)
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in pts)
    k = sxy / sxx if sxx else 0.0
    c = my - k * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (k * x + c)) ** 2 for x, y in pts)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return k, r2


def classify_k(k: float) -> str:
    if k < 0.4:
        return "O(log n)"
    if k < 1.1:
        return "O(n)"
    if k < 1.5:
        return "O(n log n)"
    if k < 2.5:
        return "O(n^2)"
    if k < 3.5:
        return "O(n^3)"
    return "O(2^n)"


def empirical_from_points(points: list[tuple[int, float]]) -> EmpiricalEstimate:
    points = sorted(points)
    if len(points) < 4:
        return EmpiricalEstimate(None, None, 0.0, points, "inconclusive", "not enough sizes finished")
    k, r2 = fit(points)
    times = [t for _, t in points]
    # A flat curve has no trend for R^2 to explain. If time barely moves across a 16x size range,
    # the slope is bounded near zero: report "O(log n) or better" rather than refusing outright.
    if k < 0.3 and max(times) / max(min(times), 1e-6) < 2.0:
        return EmpiricalEstimate("O(log n)", round(k, 3), round(r2, 3), points, "measured",
                                 "time barely grows with n (O(log n) or better)")
    if r2 <= 0.9:
        return EmpiricalEstimate(None, round(k, 3), round(r2, 3), points, "inconclusive",
                                 f"timings too noisy to fit (R² = {r2:.2f})")
    return EmpiricalEstimate(classify_k(k), round(k, 3), round(r2, 3), points, "measured")


# --------------------------------------------------------------------------- stated + agreement

_STATED = [
    (r"\bn\s*log\s*n\b|\bn\s*log\b|linearithmic", "O(n log n)"),
    (r"\bn\s*(\^|\*\*)\s*2\b|\bn\s*squared\b|quadratic|n\s*\*\s*n\b|\bn2\b", "O(n^2)"),
    (r"\bn\s*(\^|\*\*)\s*3\b|\bn\s*cubed\b|cubic", "O(n^3)"),
    (r"\b2\s*(\^|\*\*)\s*n\b|exponential", "O(2^n)"),
    (r"\blog\s*n\b|logarithmic", "O(log n)"),
    (r"\blinear\b|o\s*\(\s*n\s*\)|\bo of n\b|big o n\b|order n\b", "O(n)"),
    (r"constant time|o\s*\(\s*1\s*\)|o of one\b|o of 1\b", "O(1)"),
]


def stated_complexity(text: str) -> str | None:
    """The most recent complexity the student said out loud or typed (§6.6 `stated`)."""
    t = text.lower()
    found: list[tuple[int, int, str]] = []
    for m in re.finditer(r"o\s*\(\s*([^)]{1,15})\)", t):
        found.append((m.start(), m.end(), normalize("O(" + m.group(1) + ")")))
    for pat, label in _STATED:
        for m in re.finditer(pat, t):
            found.append((m.start(), m.end(), label))
    # a match inside a longer one ("log n" inside "n log n") is not a separate statement
    kept = [f for f in found if not any(o is not f and o[0] <= f[0] and f[1] <= o[1] and (o[1] - o[0]) > (f[1] - f[0])
                                        for o in found)]
    kept = [f for f in kept if f[2] in ORDER]
    return max(kept, key=lambda f: (f[0], f[1] - f[0]))[2] if kept else None


def agreement(stated: str | None, measured: str | None) -> str:
    rs, rm = rank(stated), rank(measured)
    if rs is None or rm is None:
        return "unknown"
    if rs == rm:
        return "agree"
    return "student_optimistic" if rs < rm else "student_pessimistic"


# --------------------------------------------------------------------------- concepts

CONCEPTS = ["hash_map", "set", "sorting", "stack", "queue", "two_pointers", "sliding_window", "binary_search",
            "recursion", "nested_loops", "dynamic_programming", "linear_scan", "brute_force"]

CONCEPT_LABELS = {
    "hash_map": "hash map", "set": "set", "sorting": "sorting", "stack": "stack", "queue": "queue",
    "two_pointers": "two pointers", "sliding_window": "sliding window", "binary_search": "binary search",
    "recursion": "recursion", "nested_loops": "nested loops", "dynamic_programming": "running best (DP)",
    "linear_scan": "single pass", "brute_force": "brute force",
}

_TEXT_LEXICON = {
    "hash_map": r"hash ?map|hash ?table|dictionar|\bdict\b|\bmap\b|look ?up|\bseen\b|complement|key.{0,12}value|index of each",
    "set": r"\bset\b|hash ?set|unique|duplicate",
    "sorting": r"\bsort|\border(ed)? (them|it|by)|sorted",
    "stack": r"\bstack\b|\bpush\b|\bpop\b|last in|lifo|most recent(ly)? open",
    "queue": r"\bqueue\b|\bbfs\b|first in|fifo|deque",
    "two_pointers": r"two pointers?|left (and|&) right|pointer at (each|both) end|from both ends",
    "sliding_window": r"window|sliding|shrink|expand the (left|right)|left edge|right edge|start pointer",
    "binary_search": r"binary search|\bmiddle\b|\bmid\b|halv|half|divide the (range|array)|log n",
    "recursion": r"recurs|call itself|base case",
    "nested_loops": r"nested|every pair|all pairs|two loops|double loop|for each .{0,20} for each|n squared|quadratic",
    "dynamic_programming": r"dynamic programming|\bdp\b|kadane|running (sum|total|best)|best (ending|so far)|current sum|max ending",
    "linear_scan": r"one pass|single pass|linear|go through (the|each)|iterate|loop (through|over)|walk (through|over)|scan",
    "brute_force": r"brute ?force|try (all|every)|check (all|every)",
}


def concepts_in_text(text: str) -> set[str]:
    t = text.lower()
    return {c for c, pat in _TEXT_LEXICON.items() if re.search(pat, t)}


_CODE_PATTERNS = {
    "hash_map": r"\bdict\(|\{\s*\}|defaultdict|Counter\(|HashMap|TreeMap|\bMap<|unordered_map|\bmap<|new Map\(",
    "set": r"\bset\(|HashSet|TreeSet|\bSet<|unordered_set|\bset<|new Set\(",
    "sorting": r"\bsorted\(|\.sort\(|Arrays\.sort|Collections\.sort|\bsort\(",
    "stack": r"\bstack\b|Deque|ArrayDeque|Stack<|push_back[\s\S]*pop_back|\.push\([\s\S]*\.pop\(\)|\.append\([\s\S]*\.pop\(\)",
    "queue": r"\bdeque\(|\bqueue\b|Queue<|LinkedList<|popleft|\.shift\(\)",
    "binary_search": r"\bmid\b\s*=|bisect|binarySearch|lower_bound|upper_bound",
    "sliding_window": r"\b(start|left|lo)\b\s*=\s*.*\+\s*1|i\s*-\s*(start|left)\s*\+\s*1|window",
    "two_pointers": r"\b(left|lo|l)\b.*\b(right|hi|r)\b.*(\+\+|\+=|-=|--)",
    "dynamic_programming": r"\bdp\b|\bmemo\b|max\(\s*[\w\[\].]+\s*,\s*\w+\s*\+\s*[\w\[\].]+\s*\)",
}


def concepts_in_code(code: str, function: str, lang: str, params=None) -> set[str]:
    out = {c for c, pat in _CODE_PATTERNS.items() if re.search(pat, code)}
    est = static_estimate(code, function, lang, params)
    if est.loop_depth >= 2:
        out.add("nested_loops")
        if not out & {"hash_map", "set", "sorting", "binary_search", "sliding_window", "dynamic_programming"}:
            out.add("brute_force")
    elif est.loop_depth == 1:
        out.add("linear_scan")
    if est.reasons and any("recursive" in r for r in est.reasons):
        out.add("recursion")
    return out


def describe_approach(code: str, function: str, lang: str, params=None) -> str:
    """Short label for a phase of the replay, from an AST snapshot (§6.5 phases)."""
    c = concepts_in_code(code, function, lang, params)
    for key in ("binary_search", "sliding_window", "two_pointers", "dynamic_programming", "stack", "sorting",
                "hash_map", "set", "recursion", "nested_loops", "linear_scan"):
        if key in c:
            label = CONCEPT_LABELS[key]
            if key == "nested_loops":
                return "brute force: nested loops"
            if key == "sorting" and "linear_scan" in c:
                return "sort, then scan"
            return f"{label} approach"
    return "getting started"

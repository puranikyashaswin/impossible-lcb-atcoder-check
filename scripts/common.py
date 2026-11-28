"""Shared helpers. No dataset code is executed anywhere. Tests are parsed with ast, never run."""
import ast, base64, hashlib, io, itertools, json, pickle, zlib


class _NoGlobals(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError("global refused: %s.%s" % (module, name))


def safe_unpickle(b):
    return _NoGlobals(io.BytesIO(b)).load()


def decode_private(s):
    """LCB private tests: JSON list, or base64(zlib(pickle(JSON string))). Unpickler refuses every global."""
    if not s:
        return []
    s = s.strip()
    if s.startswith("["):
        return json.loads(s)
    obj = safe_unpickle(zlib.decompress(base64.b64decode(s)))
    if isinstance(obj, (bytes, bytearray)):
        obj = obj.decode()
    return json.loads(obj) if isinstance(obj, str) else obj


def flat(x, split_str):
    """Flatten a python value into a list of string tokens."""
    out = []
    if isinstance(x, bool):
        out.append(str(x))
    elif isinstance(x, int):
        out.append(str(x))
    elif isinstance(x, float):
        out.append(repr(x))
    elif isinstance(x, str):
        out.extend(x.split() if split_str else [x])
    elif isinstance(x, (list, tuple)):
        for y in x:
            out.extend(flat(y, split_str))
    elif isinstance(x, dict):
        for k, v in x.items():
            out.extend(flat(k, split_str)); out.extend(flat(v, split_str))
    elif x is None:
        pass
    else:
        out.append(str(x))
    return out


def h(tokens):
    return hashlib.blake2b("\x1f".join(tokens).encode(), digest_size=8).hexdigest()


def variants(tokens, maxdrop=3, window=4):
    """Hashes of the token list and of lists with up to maxdrop of the first `window` tokens dropped (counts such as N, M),
    plus the list with its last token dropped."""
    if not tokens:
        return set()
    res = {h(tokens)}
    head = min(window, len(tokens))
    for k in range(1, maxdrop + 1):
        for idx in itertools.combinations(range(head), k):
            rest = [t for i, t in enumerate(tokens) if i not in idx]
            if rest:
                res.add(h(rest))
    if len(tokens) > 1:
        res.add(h(tokens[:-1]))
    return res


def lcb_tokens(platform, inp):
    """Token list of an LCB test input. LeetCode: one JSON value per line. AtCoder: whitespace tokens."""
    if platform == "leetcode":
        toks = []
        for line in inp.split("\n"):
            line = line.strip()
            if not line:
                continue
            try:
                toks.extend(flat(json.loads(line), False))
            except Exception:
                toks.append(line)
        return toks
    return inp.split()


# ---- restricted literal evaluation of assert arguments (no exec, no eval) ----
class NotLiteral(Exception):
    pass


def ev(node, env):
    """Evaluate a small subset of python expressions: constants, containers, + - * ** //, names bound earlier."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        if node.id in ("None", "True", "False"):
            return {"None": None, "True": True, "False": False}[node.id]
        raise NotLiteral(node.id)
    if isinstance(node, (ast.List, ast.Tuple)):
        v = [ev(e, env) for e in node.elts]
        return v if isinstance(node, ast.List) else tuple(v)
    if isinstance(node, ast.Set):
        return set(ev(e, env) for e in node.elts)
    if isinstance(node, ast.Dict):
        return {ev(k, env): ev(v, env) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = ev(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else +v
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Pow, ast.FloorDiv, ast.Mod)):
        a, b = ev(node.left, env), ev(node.right, env)
        if isinstance(node.op, ast.Pow):
            if not (isinstance(a, int) and isinstance(b, int) and abs(a) < 10**6 and 0 <= b < 200):
                raise NotLiteral("pow")
            return a ** b
        if isinstance(node.op, ast.Mult):
            for x, y in ((a, b), (b, a)):
                if isinstance(x, (str, list, tuple)) and isinstance(y, int) and len(x) * max(y, 0) > 2_000_000:
                    raise NotLiteral("big")
            return a * b
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.FloorDiv):
            return a // b
        return a % b
    if isinstance(node, ast.Subscript) and isinstance(node.slice, (ast.Constant, ast.Slice)):
        base = ev(node.value, env)
        if isinstance(node.slice, ast.Constant):
            return base[node.slice.value]
        sl = node.slice
        lo = ev(sl.lower, env) if sl.lower else None
        hi = ev(sl.upper, env) if sl.upper else None
        return base[lo:hi]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("list", "tuple") and len(node.args) == 1 and not node.keywords:
        return (list if node.func.id == "list" else tuple)(ev(node.args[0], env))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range" and 1 <= len(node.args) <= 3:
        a = [ev(x, env) for x in node.args]
        r = range(*a)
        if len(r) > 2_000_000:
            raise NotLiteral("big")
        return r
    if isinstance(node, ast.ListComp):
        raise NotLiteral("listcomp")
    raise NotLiteral(type(node).__name__)


def parse_asserts(test_src):
    """Return list of dicts for each top-level statement-level `assert candidate(...) <op> expected` in check().
    Does not run anything. Keys: lineno, src, call_src, args (list) or None, kwargs, op, expected (value or None), status."""
    try:
        tree = ast.parse(test_src)
    except SyntaxError as e:
        return None, "SyntaxError: %s" % e.msg
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"), None)
    if fn is None:
        return None, "no check function"
    env = {}
    out = []
    for st in ast.walk(fn):
        pass
    last = {}  # variable name -> (args, kwargs) of `name = candidate(...)`
    for st in fn.body:
        # simple assignments to build env
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            v = st.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "candidate":
                try:
                    last[st.targets[0].id] = ([ev(a, env) for a in v.args], {k.arg: ev(k.value, env) for k in v.keywords})
                except Exception:
                    last.pop(st.targets[0].id, None)
                continue
            try:
                env[st.targets[0].id] = ev(st.value, env)
            except Exception:
                env.pop(st.targets[0].id, None)
            continue
        if isinstance(st, ast.Assert):
            t = st.test
            if (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.Is, ast.IsNot)) and isinstance(t.left, ast.Name)
                    and t.left.id in last and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value is None):
                a, kw = last[t.left.id]
                out.append({"lineno": st.lineno, "src": "%s = candidate(...); %s" % (t.left.id, ast.get_source_segment(test_src, st)), "args": a, "kwargs": kw,
                            "op": type(t.ops[0]).__name__, "expected": None, "expected_src": "None", "status": "none_check"})
                continue
            out.append(_one_assert(st, env, test_src))
    return out, "ok"


def _one_assert(st, env, src):
    seg = ast.get_source_segment(src, st) or ""
    rec = {"lineno": st.lineno, "src": seg, "args": None, "kwargs": None, "op": None, "expected": None, "expected_src": None, "status": "other"}
    t = st.test
    if isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.left, ast.Call) and isinstance(t.left.func, ast.Name) and t.left.func.id == "candidate":
        rec["op"] = type(t.ops[0]).__name__
        rec["expected_src"] = ast.get_source_segment(src, t.comparators[0])
        try:
            rec["args"] = [ev(a, env) for a in t.left.args]
            rec["kwargs"] = {k.arg: ev(k.value, env) for k in t.left.keywords}
            rec["status"] = "call_ok"
        except Exception as e:
            rec["status"] = "args_not_literal"
            return rec
        if rec["op"] in ("Is", "IsNot") and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value is None:
            rec["status"] = "none_check"
        if rec["op"] == "Eq":
            try:
                rec["expected"] = ev(t.comparators[0], env)
                rec["status"] = "eq_literal"
            except Exception:
                rec["status"] = "eq_expected_not_literal"
    return rec

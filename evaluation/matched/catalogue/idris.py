"""Idris: the shared trees as one Idris 2 module, compiled through Chez Scheme by idris2.

Idris 2 is pure, so each kernel is the statement tree in continuation-passing form. A name is
bound once per assignment with a typed `let` that shadows the previous value. A `while` becomes a
local tail-recursive function whose parameters are the names the loop body stores, called again at
the end of the body and falling through to the rest of the kernel when its test fails. An `if`
whose branches both fall through gets a local join function over the names they store, so the
rest of the kernel is written once. A `return` is the value of its branch, and every call sits in
tail position, which Chez runs in constant stack. Integers are `Int64`, which Idris wraps on
overflow, and its `div` and `mod` are Euclidean, which agrees with Python's for the positive
divisors the study uses. A string is the argument's `String`; the inputs are ASCII, so a
character's code point is its byte. Kernels that use the 257-entry table run in `IO` over a
`Data.Buffer` of 257 `Int64`s, reading it with `!` and wrapping a read that sits right of a
short-circuit `&&` or `||` in its own `do`, so it happens only when the left side asks for it.
The module is `%default partial`, because a loop need not terminate and `div` has no case for zero.
The suite is built by the documented route, `idris2 --codegen chez -o suite`, which compiles the
Scheme at optimize level 3 (so a bad index is not caught), and the launch is the shell script it
writes in `build/exec`.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Idris"
KEY = "idris"
NOTE = (
    "Idris 2 on Chez Scheme, built by idris2 --codegen chez. Loops are tail-recursive local"
    " functions over Int64, which wraps on overflow, and the table is a Data.Buffer."
)
VERSION = "0.8.0"
SOURCE = "https://github.com/idris-lang/Idris2/releases/tag/v0.8.0"
REVISION = "15a3e4e70843f7a34100f6470c04b791330788df"
LICENSE = "BSD-3-Clause"
TOOL = "idris2/bin/idris2_app/idris2.so"
DIGEST = "ff814cff56d5c428b4b2a6b345bc1cf08858d421d03f0f21636e4b201b935e0b"
ARTIFACT = "build/exec/suite_app/suite.so"
LAUNCH = ["./build/exec/suite"]
# Chez Scheme 10.3.0 from the tools folder; idris2 writes its path into the shebang of each `.so`.
CHEZ = "{tools}/chez/bin/scheme"
RUN_ENV = {}

INDENT = "  "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "`div`",
    ast.Mod: "`mod`",
    ast.Eq: "==",
    ast.NotEq: "/=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
# Idris's fixities from Prelude.Ops: `||` 4, `&&` 5, comparisons 6 (non-associative), `+` 8, `*` 9.
LEVEL = {
    ast.Or: 4,
    ast.And: 5,
    ast.Eq: 6,
    ast.NotEq: 6,
    ast.Lt: 6,
    ast.LtE: 6,
    ast.Gt: 6,
    ast.GtE: 6,
    ast.Add: 8,
    ast.Sub: 8,
    ast.Mult: 9,
    ast.FloorDiv: 9,
    ast.Mod: 9,
}
APPLY, ATOM = 10, 11


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    if isinstance(node, ast.UnaryOp | ast.Call):
        return APPLY
    if isinstance(node, ast.Subscript) and node.value.id == "s":
        return APPLY
    return ATOM


def reads(node):
    """True when the expression reads the table, which only an IO kernel can do."""
    return any(
        isinstance(n, ast.Subscript) and n.value.id == "table" and isinstance(n.ctx, ast.Load)
        for n in ast.walk(node)
    )


def stored(nodes):
    """Names a statement list assigns, in first-store order."""
    out = []
    for n in ast.walk(ast.Module(nodes, [])):
        target = n.targets[0] if isinstance(n, ast.Assign) else getattr(n, "target", None)
        if isinstance(n, ast.Assign | ast.AugAssign) and isinstance(target, ast.Name):
            if target.id != "table" and target.id not in out:
                out.append(target.id)
    return out


def falls(nodes):
    """True when control can reach the end of the statement list."""
    if not nodes:
        return True
    last = nodes[-1]
    if isinstance(last, ast.Return):
        return False
    if isinstance(last, ast.If):
        return falls(last.body) or falls(last.orelse)
    return True


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        self.io = "table = [0] * 257" in ast.unparse(ast.Module(self.nodes, []))
        self.lines = []
        self.loops = 0
        self.joins = 0

    def operand(self, node, parent, tight, env):
        """Parenthesize only where Idris's fixities would regroup the tree."""
        text = self.expr(node, env)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def arg(self, node, env):
        return self.operand(node, ATOM, False, env)

    def boolean(self, node, env):
        word = "andIO" if isinstance(node.op, ast.And) else "orIO"
        mine = level(node)
        first, *rest = node.values
        left = self.operand(first, mine, True, env)
        if not rest:
            return left
        tail = rest[0] if len(rest) == 1 else ast.BoolOp(node.op, rest)
        if reads(tail):
            # A `!` lifts its read to the start of the nearest `do`, so the right side gets its own.
            return f"!({word} ({left}) (do pure ({self.expr(tail, env)})))"
        return f"{left} {OPS[type(node.op)]} {self.operand(tail, mine, False, env)}"

    def expr(self, node, env):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            if node.id not in env:
                raise ValueError(f"{node.id} read before it is bound")
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "size vs"
        if isinstance(node, ast.Subscript):
            at = self.arg(node.slice, env)
            if node.value.id == "s":
                return f"byte vs {at}"
            return f"!(peek vtable {at})"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "negate " + self.arg(node.operand, env)
        if isinstance(node, ast.BoolOp):
            return self.boolean(node, env)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        compare = isinstance(node, ast.Compare)
        mine = level(node)
        first = self.operand(left, mine, compare, env)
        return f"{first} {OPS[type(op)]} {self.operand(right, mine, True, env)}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def bind(self, depth, name, value):
        """One assignment: a typed `let` that shadows the name's previous value."""
        if self.io:
            self.put(depth, f"let v{name} : Int64 = {value}")
        else:
            self.put(depth, f"let v{name} : Int64 = {value} in")

    def open(self, depth, head):
        """Start a block of statements: an IO block is a `do`."""
        self.put(depth, f"{head} do" if self.io else head)

    def local(self, depth, name, params):
        """Open a local function over params; give its body depth and the call that enters it."""
        result = "IO Int64" if self.io else "Int64"
        sig = " -> ".join(["Int64"] * len(params) or ["()"])
        names = " ".join("v" + p for p in params) or "()"
        self.put(depth, f"let {name} : {sig} -> {result}")
        self.open(depth + 2, f"{name} {names} =")
        return depth + 3, f"{name} {names}"

    def call(self, text):
        return lambda env, depth: self.put(depth, text)

    def loop(self, depth, node, rest, env, k):
        name = f"loop{self.loops}"
        self.loops += 1
        params = [p for p in stored(node.body) if p in env]
        inner, again = self.local(depth, name, params)
        self.put(inner, f"if {self.expr(node.test, env)}")
        self.open(inner + 1, "then")
        self.block(inner + 2, node.body, env, self.call(again))
        self.open(inner + 1, "else")
        self.block(inner + 2, rest, env, k)
        self.put(depth, f"in {again}" if not self.io else again)

    def branch(self, depth, node, rest, env, k):
        test = self.expr(node.test, env)
        both = falls(node.body) and falls(node.orelse)
        after = lambda env2, d: self.block(d, rest, env2, k)
        if both and (rest or k is None):
            name = f"join{self.joins}"
            self.joins += 1
            fresh = [p for p in stored(node.body) if p in stored(node.orelse) and p not in env]
            params = [p for p in stored([node]) if p in env] + fresh
            inner, join = self.local(depth, name, params)
            self.block(inner, rest, (*env, *fresh), k)
            if not self.io:
                self.put(depth, "in")
            after = self.call(join)
        self.put(depth, f"if {test}")
        self.open(depth + 1, "then")
        self.block(depth + 2, node.body, env, after)
        self.open(depth + 1, "else")
        self.block(depth + 2, node.orelse, env, after)

    def block(self, depth, nodes, env, k):
        """Statements then the continuation k, all as one expression in tail position."""
        if not nodes:
            if k is None:
                raise ValueError("a kernel must end in return")
            return k(env, depth)
        node, *rest = nodes
        if isinstance(node, ast.Return):
            if self.io:
                return self.put(depth, "pure " + self.arg(node.value, env))
            return self.put(depth, self.expr(node.value, env))
        if isinstance(node, ast.While):
            return self.loop(depth, node, rest, env, k)
        if isinstance(node, ast.If):
            return self.branch(depth, node, rest, env, k)
        if ast.unparse(node) == "table = [0] * 257":
            self.put(depth, "vtable <- table")
            return self.block(depth, rest, (*env, "table"), k)
        if isinstance(node, ast.AugAssign):
            target = node.target
            value = ast.BinOp(ast.parse(ast.unparse(target), mode="eval").body, node.op, node.value)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        else:
            raise ValueError(ast.dump(node))
        if isinstance(target, ast.Subscript):
            at, put = self.arg(target.slice, env), self.arg(value, env)
            self.put(depth, f"poke vtable {at} {put}")
            return self.block(depth, rest, env, k)
        self.bind(depth, target.id, self.expr(value, env))
        return self.block(depth, rest, (*env, target.id), k)

    def render(self, index):
        arg = "Int64" if self.numeric else "String"
        result = "IO Int64" if self.io else "Int64"
        self.put(0, f"q{index} : {arg} -> {result}")
        self.open(0, f"q{index} {'vn' if self.numeric else 'vs'} =")
        self.block(1, self.nodes, ("n",) if self.numeric else ("s",), None)
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


HEADER = """module Main

import Data.Buffer
import System

%default partial

size : String -> Int64
size s = cast (prim__strLength s)

byte : String -> Int64 -> Int64
byte s i = cast (ord (prim__strIndex s (cast i)))

table : IO Buffer
table = do
  Just b <- newBuffer (257 * 8)
    | Nothing => pure (assert_total (idris_crash "no memory for the table"))
  pure b

peek : Buffer -> Int64 -> IO Int64
peek b i = getInt64 b (cast (i * 8))

poke : Buffer -> Int64 -> Int64 -> IO ()
poke b i v = setInt64 b (cast (i * 8)) v

andIO : Bool -> IO Bool -> IO Bool
andIO a b = if a then b else pure False

orIO : Bool -> IO Bool -> IO Bool
orIO a b = if a then pure True else b
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "(cast a)" if task in NUMERIC else "a"
        call = f"q{i} {arg}" if Kernel(task).io else f"pure (q{i} {arg})"
        arms.append(f"    {i} => {call}")
    lines = "\n".join(arms)
    return f"""run : Int64 -> String -> IO Int64
run k a = case k of
{lines}
    _ => pure 0

main : IO ()
main = do
  (_ :: k :: inputs) <- getArgs
    | _ => pure ()
  let task : Int64 = cast k
  traverse_ (\\a => run task a >>= printLn) inputs
"""


def files():
    return {"Main.idr": "\n\n".join([HEADER, *kernels().values(), driver()])}


def build(folder, tools):
    """The documented route: `idris2 --codegen chez -o suite`, a script and a compiled `.so`."""
    chez = CHEZ.format(tools=tools)
    env = {"CHEZ": chez, "IDRIS2_PREFIX": str(tools / "idris2")}
    idris2 = tools / "idris2/bin/idris2"
    step([idris2, "--codegen", "chez", "-o", "suite", "Main.idr"], cwd=folder, env=env)
    return [LAUNCH[0]]

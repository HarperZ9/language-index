"""Ultraviolet: the shared trees as one executable assembly, built at O3 by `uvc build`.

Ultraviolet panics on integer overflow and on a zero divisor, so `i64` arithmetic matches the
study with no extra checks. Kernels are procedures over `i64`, statement for statement: `let` with
a type at each first assignment (`var` when it is stored again), compound assignment, `loop <cond>`
for `while` (the language has no `while` keyword), `if`/`else if` chains and `[i64; 257]` for the
table. A non-constant index into a fixed array is legal only in a `#dynamic` scope, where a bad
index panics at run time, so the kernels that use the table carry `#dynamic`. A string is the
`bytes@View` of the argument: `s[i]` indexes the `const [u8]` from `bytes::as_slice` (a slice index
is checked at run time without `#dynamic`) and widens with `as i64`, and `len(s)` is
`bytes::length`, O(1). The standard library has no integer parser or printer, so the driver parses
each decimal argument by hand and appends the digits of each answer to one managed string written
once to stdout. Arguments come from `context.sys~>argument`, which starts at the first user word.
Every integer literal in a kernel carries the `i64` suffix. uvc 0.4.0-alpha types an unsuffixed
literal as `i32` in some positions instead of taking the type of the other operand: `vx /= 5` is
rejected (E-SEM-3133), and `let vd: i64 = 0 - vn` compiles but computes in 32 bits and
zero-extends, so `vn = 2` gives 4294967294. Index constants stay plain, as `usize` literals.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Ultraviolet"
KEY = "ultraviolet"
NOTE = "Built at O3 by uvc 0.4.0-alpha (LLVM). Overflow, a zero divisor and bad indices panic at run time."
VERSION = "0.4.0-alpha"
SOURCE = "https://github.com/blacklight-foundation/ultraviolet"
REVISION = "2880fdd5255b38ad42462103aa8a7573ee9391ca"
LICENSE = "Apache-2.0"
TOOL = "ultraviolet/uvc"
DIGEST = "6620bc6b688706d8841f0eff7a1c185842c4021cfbe656792252b75efd62b671"
ARTIFACT = "Build/Binary/suite"
LAUNCH = ["./Build/Binary/suite"]
RUN_ENV = {}

INDENT = "    "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
# Rust's binding strength; comparisons don't chain.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 3,
    ast.LtE: 3,
    ast.Gt: 3,
    ast.GtE: 3,
    ast.Add: 4,
    ast.Sub: 4,
    ast.Mult: 5,
    ast.FloorDiv: 5,
    ast.Mod: 5,
}
CAST, UNARY, ATOM = 6, 7, 8


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    if isinstance(node, ast.UnaryOp):
        return UNARY
    if isinstance(node, ast.Call) or isinstance(node, ast.Subscript) and node.value.id == "s":
        return CAST
    return ATOM


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        stores = [
            n.id
            for n in ast.walk(ast.Module(self.nodes, []))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutable = {n for n in stores if stores.count(n) > 1}
        self.dynamic = "table" in stores
        self.declared = set()
        self.lines = []

    def operand(self, node, parent, tight):
        """Parenthesize only where Ultraviolet's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def index(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        return self.operand(node, CAST, False) + " as usize"

    def expr(self, node):
        if isinstance(node, ast.Constant):
            # uvc 0.4.0 gives an unsuffixed literal i32 in some places: see the module docstring.
            return f"{node.value}i64"
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "bytes::length(text) as i64"
        if isinstance(node, ast.Subscript):
            at = self.index(node.slice)
            if node.value.id == "s":
                return f"vs[{at}] as i64"
            return f"vtable[{at}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, UNARY, False)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, level(node), True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        compare = isinstance(node, ast.Compare)
        mine = level(node)
        first = self.operand(left, mine, compare)
        # `x as i64 < y` could read `i64<` as the start of generic arguments.
        if isinstance(op, ast.Lt | ast.LtE) and first.endswith(" as i64"):
            first = f"({first})"
        return f"{first} {OPS[type(op)]} {self.operand(right, mine, True)}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def assign(self, depth, target, value):
        name = self.expr(target)
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return self.put(depth, f"{name} = {value}")
        self.declared.add(target.id)
        keyword = "var" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name}: i64 = {value}")

    def tail(self, depth, rest):
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            self.block(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if rest:
            self.put(depth, "} else {")
            self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)}")
            elif isinstance(node, ast.While):
                self.put(depth, f"loop {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif isinstance(node, ast.AugAssign):
                op = OPS[type(node.op)]
                self.put(depth, f"{self.expr(node.target)} {op}= {self.expr(node.value)}")
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "var vtable: [i64; 257] = [0i64; 257]")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        if self.dynamic:
            self.put(0, "#dynamic")
        arg = "vn: i64" if self.numeric else "text: bytes@View"
        self.put(0, f"procedure q{index}({arg}) -> i64 {{")
        if not self.numeric:
            self.put(1, "let vs: const [u8] = bytes::as_slice(text)")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


SUPPORT = """procedure parse(a: string@View) -> i64 {
    let b: const [u8] = bytes::as_slice(bytes::view_string(a))
    let n: usize = string::length(a)
    var i: usize = 0
    var negative: bool = false
    if n > 0 && b[0] == 45u8 {
        negative = true
        i = 1
    }
    // Accumulate downwards so the most negative i64 parses too.
    var v: i64 = 0
    loop i < n {
        v = v * 10 - ((b[i] - 48u8) as i64)
        i = i + 1
    }
    if negative {
        return v
    }
    return -v
}

#dynamic
procedure emit(out: unique string@Managed, x: i64, heap: $HeapAllocator) -> Outcome<(), AllocationError> {
    let digits: string@View = "0123456789"
    var buf: [usize; 20] = [0usize; 20]
    var n: usize = 0
    var v: i64 = x
    if v < 0 {
        string::append(out, "-", heap)?
    } else {
        v = -v
    }
    loop {
        buf[n] = (-(v % 10)) as usize
        n = n + 1
        v = v / 10
        if v == 0 {
            break
        }
    }
    loop n > 0 {
        n = n - 1
        let d: usize = buf[n]
        string::append(out, string::slice(digits, d, d + 1), heap)?
    }
    string::append(out, "\\n", heap)?
    return Outcome::Value(())
}
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "parse(a)" if task in NUMERIC else "bytes::view_string(a)"
        word = "if" if i == 0 else "} else if"
        arms.append(f"    {word} k == {i} {{\n        return q{i}({arg})")
    lines = "\n".join(arms)
    return f"""procedure run(k: i64, a: string@View) -> i64 {{
{lines}
    }}
    return 0
}}

procedure drive(context: Context) -> Outcome<(), AllocationError> {{
    let count: usize = context.sys~>argument_count()
    let k: i64 = parse(context.sys~>argument(0))
    var out: unique string@Managed = string::from("", context.heap)?
    var i: usize = 1
    loop i < count {{
        emit(out, run(k, context.sys~>argument(i)), context.heap)?
        i = i + 1
    }}
    let _ = context.io~>write_stdout(string::as_view(out))
    return Outcome::Value(())
}}

public procedure main(context: Context) -> i32 {{
    let _ = drive(context)
    return 0
}}
"""


MANIFEST = """[[assembly]]
name = "suite"
kind = "executable"
root = "."

[build]
incremental = false
progress = false
"""


def files():
    main = "\n\n".join([*kernels().values(), SUPPORT, driver()])
    return {"Ultraviolet.toml": MANIFEST, "Main.uv": main}


def build(folder, tools):
    """The documented optimized build: `uvc build` of the project at `--opt-level O3`."""
    uvc = tools / TOOL
    flags = ["--opt-level", "O3", "--target-profile", "x86_64-sysv", "--build-progress", "off"]
    step([uvc, "build", ".", *flags, "--out-dir", "Build"], cwd=folder, timeout=1800)
    # The binary and the runtime libraries it loads through $ORIGIN stay; objects go.
    step(["rm", "-rf", "Build/Intermediate"], cwd=folder)
    return [ARTIFACT]

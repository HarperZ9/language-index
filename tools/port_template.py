"""__NAME__: the shared programs as one file, built with its own compiler.

This file starts as a working port that writes C, so `make try NAME=__KEY__`
passes before you change anything. Turn it into __NAME__ one piece at a time:
the operators, then `expr`, then the statements in `block`, then `render`,
`dispatch`, `MAIN`, `files` and `build`. Run `make try` after each change. It
names every program that gives a wrong answer and shows the first difference.

Replace this text with a few lines on the choices you made: how integers
behave, how a string is read, which build flags you used and where the
language's own documentation recommends them.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "__NAME__"  # the name shown on the board
KEY = "__KEY__"  # this file's name, and the build folder
NOTE = "One or two plain sentences the site shows beside the entry."
VERSION = "0.0.0"  # release or short commit of the toolchain
SOURCE = "https://example.org/"  # repository or release page of the toolchain
REVISION = ""  # full commit of that toolchain or of its release tag
LICENSE = ""  # SPDX identifier, for example MIT
TOOL = "bin/cc"  # the compiler or interpreter, relative to the folder passed as TOOLS
DIGEST = ""  # sha256 of TOOL. `make try` fills this in the first time.
ARTIFACT = "suite"  # the file in the build folder that identifies the built program
LAUNCH = ["./suite"]  # how one launch starts. "{tools}/bin/x" names a file in TOOLS.
RUN_ENV = {}  # extra environment a launch needs
# INPUT = "stdin"  # or "env", for a language that cannot read process arguments

OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",  # must match C: division drops the fraction
    ast.Mod: "%",  # and the remainder takes the sign of the left side
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&&",  # must not evaluate the right side when the left decides
    ast.Or: "||",
}


class Kernel:
    """Writes one program. The shared definition arrives as a small syntax tree."""

    def __init__(self, task):
        self.task = task
        self.lines = []
        self.scopes = [set()]

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id  # keep the shared names: n, s, i, total and so on
        if isinstance(node, ast.Call):  # the only call is len(s)
            return "vlength"
        if isinstance(node, ast.Subscript):  # table[i], or one byte of the text s[i]
            return f"v{node.value.id}[{self.expr(node.slice)}]"
        if isinstance(node, ast.UnaryOp):  # the only unary operator is minus
            return "-" + self.expr(node.operand)
        if isinstance(node, ast.BinOp):
            return f"({self.expr(node.left)} {OPS[type(node.op)]} {self.expr(node.right)})"
        if isinstance(node, ast.Compare):
            return f"({self.expr(node.left)} {OPS[type(node.ops[0])]} {self.expr(node.comparators[0])})"
        if isinstance(node, ast.BoolOp):
            return "(" + f" {OPS[type(node.op)]} ".join(self.expr(v) for v in node.values) + ")"
        raise ValueError(ast.dump(node))

    def put(self, depth, text):
        self.lines.append("  " * depth + text)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            self.put(depth, f"vtable[{self.expr(target.slice)}] = {value};")
            return
        name = "v" + target.id
        known = any(name in scope for scope in self.scopes)
        self.scopes[-1].add(name)
        # A name is declared where it is first assigned and ends with its block.
        self.put(depth, f"{name} = {value};" if known else f"long {name} = {value};")

    def nested(self, depth, statements):
        self.scopes.append(set())
        self.block(depth + 1, statements)
        self.scopes.pop()

    def block(self, depth, statements):
        for st in statements:
            if isinstance(st, ast.Return):
                self.put(depth, f"return {self.expr(st.value)};")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                self.put(depth, "long vtable[257] = {0};")  # 257 zeroed integers, new on every call
            elif isinstance(st, ast.Assign):
                self.assign(depth, st.targets[0], self.expr(st.value))
            elif isinstance(st, ast.AugAssign):  # x += y, x -= y, x *= y
                value = f"({self.expr(st.target)} {OPS[type(st.op)]} {self.expr(st.value)})"
                self.assign(depth, st.target, value)
            elif isinstance(st, ast.While):
                self.put(depth, f"while {self.expr(st.test)} {{")
                self.nested(depth, st.body)
                self.put(depth, "}")
            elif isinstance(st, ast.If):
                self.put(depth, f"if {self.expr(st.test)} {{")
                self.nested(depth, st.body)
                if st.orelse:
                    self.put(depth, "} else {")
                    self.nested(depth, st.orelse)
                self.put(depth, "}")
            else:
                raise ValueError(ast.dump(st))

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        if self.task in NUMERIC:  # the program takes one integer, n
            param = "long vn"
        else:  # or one text, s. Its length is read once.
            param = "const char *vs"
            self.put(1, "long vlength = strlen(vs);")
        self.block(1, body(self.task))
        return "\n".join([f"static long {name}({param}) {{", *self.lines, "}"])


@cache
def kernels():
    """Every program's text, in order. Each must appear once, unchanged, in files()."""
    return {t: Kernel(t).render() for t in TASKS}


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "atol(a)" if t in NUMERIC else "a"
        arms.append(f'    if (k == {i}) printf("%ld\\n", q{i}({arg}));')
    return "\n".join(arms)


# One launch gets the program's number, then one input per argument,
# and prints one answer per line.
MAIN = """int main(int argc, char **argv) {
  long k = atol(argv[1]);
  for (int i = 2; i < argc; i++) {
    const char *a = argv[i];
%s
  }
  return 0;
}"""

HEAD = "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>"


def files():
    """Every source file of the suite, by name."""
    parts = [HEAD, *kernels().values(), MAIN % dispatch()]
    return {"suite.c": "\n\n".join(parts) + "\n"}


def build(folder, tools):
    """Compile in folder with the documented release settings and return the launch command."""
    step([tools / TOOL, "-O2", "suite.c", "-o", ARTIFACT], cwd=folder)
    return [ARTIFACT]

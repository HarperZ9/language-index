"""V uses checked byte indexing, fixed i64 arrays and the production C backend.

Integer inputs use string.i64(). Arithmetic uses V's default signed i64 operations.
Only bindings written more than once need mut. The driver reads OS arguments.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from . import goose, step

NAME = "V"
KEY = "vlang"
NOTE = "V production build with GCC, default garbage collection and bounds checks."
VERSION = "weekly.2026.50"
SOURCE = "https://github.com/vlang/v"
REVISION = "c5e0272babe8d4f2fba14b627c2c889b7be4d6da"
LICENSE = "MIT"
TOOL = "v"
DIGEST = "537295451aeec7d128ef8ff9f3640437e0ce5485a2105b19edf1dda99de38109"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}


class Kernel(goose.Kernel):
    def put(self, depth, line):
        self.lines.append("\t" * depth + line.removesuffix(";"))

    def expr(self, node):
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "i64(vs.len)"
        if isinstance(node, ast.Subscript) and node.value.id == "s":
            return f"i64(vs[{self.expr(node.slice)}])"
        return super().expr(node)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return super().assign(depth, target, value)
        self.declared.add(target.id)
        keyword = "mut " if target.id in self.mutable else ""
        if value.lstrip("-").isdigit():
            value = f"i64({value})"
        self.put(depth, f"{keyword}{self.expr(target)} := {value}")

    def render(self, index):
        arg = "vn i64" if self.numeric else "vs string"
        self.put(0, f"fn q{index}({arg}) i64 {{")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)}")
            elif isinstance(node, ast.While):
                self.put(depth, f"for {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif isinstance(node, ast.AugAssign):
                op = goose.OPS[type(node.op)]
                self.put(depth, f"{self.expr(node.target)} {op}= {self.expr(node.value)}")
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "mut vtable := [257]i64{}")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a.i64()" if task in NUMERIC else "a"
        arms.append(f"\t\t{i} {{ q{i}({arg}) }}")
    lines = "\n".join(arms)
    return f"""fn run(k int, a string) i64 {{
\treturn match k {{
{lines}
\t\telse {{ i64(0) }}
\t}}
}}

fn main() {{
\tk := os.args[1].int()
\tfor a in os.args[2..] {{
\t\tprintln(run(k, a))
\t}}
}}
"""


def files():
    return {"suite.v": "\n\n".join(["module main", "import os", *kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "-prod", "-cc", "gcc", "-o", ARTIFACT, "suite.v"], folder)
    return [folder / ARTIFACT]

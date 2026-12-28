"""Galaxy 片段解释器（仅用于单元测试）。

只支持测试需要的那一小部分语法：整数 / 布尔局部变量声明、赋值、``+=``、
``if`` / ``else``、``for``、``continue`` / ``break`` / ``return``、函数调用、
数组下标以及 C 风格的四则和逻辑运算。遇到不支持的语法直接抛
``GalaxySyntaxError``，避免脚本被改写后测试悄悄失效。

数组按声明长度做越界检查（对齐 Galaxy 的运行时行为），所以脚本里写坏下标
会以 ``GalaxyRuntimeError`` 的形式让测试失败，而不是读到一个默认值。
"""

from __future__ import annotations

import re
from typing import Callable, Iterable


class GalaxySyntaxError(Exception):
    pass


class GalaxyRuntimeError(Exception):
    pass


class Array:
    """定长数组：越界读写都报错，默认值 0 / false。"""

    def __init__(self, size: int, label: str = "") -> None:
        self.size = size
        self.label = label
        self.data: list[int | bool] = [0] * size

    def _check(self, index: int) -> None:
        if not isinstance(index, int):
            raise GalaxyRuntimeError(f"{self.label} 下标不是整数：{index!r}")
        if index < 0 or index >= self.size:
            raise GalaxyRuntimeError(
                f"{self.label} 下标越界：{index}（长度 {self.size}）"
            )

    def get(self, index: int) -> int | bool:
        self._check(index)
        return self.data[index]

    def set(self, index: int, value: int | bool) -> None:
        self._check(index)
        self.data[index] = value


TOKEN_RE = re.compile(
    r"""
      (?P<space>\s+)
    | (?P<number>\d+)
    | (?P<string>"(?:\\.|[^"\\\n])*")
    | (?P<name>[A-Za-z_][A-Za-z_0-9]*)
    | (?P<op>==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|[+\-*/%<>=!(){}\[\];,])
    """,
    re.VERBOSE,
)

KEYWORDS = {"if", "else", "for", "while", "continue", "break", "return", "int", "bool", "true", "false"}


def unescape_string(raw: str) -> str:
    """把字面量里的 `\\"` / `\\\\` 还原成 `"` / `\\`（Galaxy 用反斜杠转义引号）。"""
    out: list[str] = []
    index = 0
    while index < len(raw):
        char = raw[index]
        if char == "\\" and index + 1 < len(raw):
            out.append(raw[index + 1])
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        match = TOKEN_RE.match(text, pos)
        if not match:
            raise GalaxySyntaxError(f"无法识别的字符：{text[pos:pos + 24]!r}")
        pos = match.end()
        kind = match.lastgroup or ""
        value = match.group()
        if kind == "space":
            continue
        tokens.append((kind, value))
    tokens.append(("eof", ""))
    return tokens


class Parser:
    """把 token 流解成元组形式的 AST。"""

    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.pos = 0

    # ── 基础工具 ──────────────────────────────────────────────────
    def peek(self) -> tuple[str, str]:
        return self.tokens[self.pos]

    def next(self) -> tuple[str, str]:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def accept(self, value: str) -> bool:
        if self.peek()[1] == value:
            self.pos += 1
            return True
        return False

    def expect(self, value: str) -> None:
        token = self.next()
        if token[1] != value:
            raise GalaxySyntaxError(f"期望 {value!r}，实际 {token[1]!r}")

    def expect_name(self) -> str:
        kind, value = self.next()
        if kind != "name" or value in KEYWORDS:
            raise GalaxySyntaxError(f"期望标识符，实际 {value!r}")
        return value

    # ── 语句 ──────────────────────────────────────────────────────
    def parse_program(self) -> list[tuple]:
        statements = []
        while self.peek()[0] != "eof":
            statements.append(self.parse_statement())
        return statements

    def parse_block(self) -> list[tuple]:
        self.expect("{")
        statements = []
        while not self.accept("}"):
            if self.peek()[0] == "eof":
                raise GalaxySyntaxError("代码块没有闭合")
            statements.append(self.parse_statement())
        return statements

    def parse_statement(self) -> tuple:
        kind, value = self.peek()
        if value == "{":
            return ("block", self.parse_block())
        if value in ("int", "bool", "string", "bank"):
            self.next()
            if value == "int" and self.accept("["):
                # 定长局部数组：int[175] seen;
                size = self.parse_expression()
                self.expect("]")
                name = self.expect_name()
                self.expect(";")
                return ("decl_array", name, size)
            name = self.expect_name()
            if value == "bool":
                literal_kind = "bool"
            elif value == "string":
                literal_kind = "string"
            else:
                literal_kind = "int"
            init = None
            if self.accept("="):
                init = self.parse_expression()
            self.expect(";")
            return ("decl", name, literal_kind, init)
        if value == "if":
            self.next()
            self.expect("(")
            cond = self.parse_expression()
            self.expect(")")
            then_body = self.parse_statement()
            else_body = None
            if self.accept("else"):
                else_body = self.parse_statement()
            return ("if", cond, then_body, else_body)
        if value == "for":
            return self.parse_for()
        if value == "while":
            self.next()
            self.expect("(")
            cond = self.parse_expression()
            self.expect(")")
            return ("while", cond, self.parse_statement())
        if value in ("continue", "break"):
            self.next()
            self.expect(";")
            return (value,)
        if value == "return":
            self.next()
            expr = None
            if not self.accept(";"):
                expr = self.parse_expression()
                self.expect(";")
            return ("return", expr)
        if kind == "name":
            return self.parse_expression_statement()
        raise GalaxySyntaxError(f"不支持的语句起始：{value!r}")

    def parse_for(self) -> tuple:
        self.expect("for")
        self.expect("(")
        init = None if self.accept(";") else self.parse_expression_statement()
        cond = None if self.peek()[1] == ";" else self.parse_expression()
        self.expect(";")
        step = None if self.peek()[1] == ")" else self.parse_expression_statement(False)
        self.expect(")")
        return ("for", init, cond, step, self.parse_statement())

    def parse_expression_statement(self, need_semicolon: bool = True) -> tuple:
        """赋值或函数调用语句。"""
        target = self.parse_unary()
        kind, value = self.peek()
        if value in ("=", "+=", "-=", "*=", "/="):
            self.next()
            expr = self.parse_expression()
            if need_semicolon:
                self.expect(";")
            return ("assign", value, target, expr)
        if kind == "eof":
            raise GalaxySyntaxError("语句没有结束")
        if target[0] != "call":
            raise GalaxySyntaxError("只支持把函数调用当成表达式语句")
        if need_semicolon:
            self.expect(";")
        return ("expr", target)

    # ── 表达式 ────────────────────────────────────────────────────
    def parse_expression(self) -> tuple:
        return self.parse_or()

    def parse_or(self) -> tuple:
        node = self.parse_and()
        while self.peek()[1] == "||":
            self.next()
            node = ("binary", "||", node, self.parse_and())
        return node

    def parse_and(self) -> tuple:
        node = self.parse_equality()
        while self.peek()[1] == "&&":
            self.next()
            node = ("binary", "&&", node, self.parse_equality())
        return node

    def parse_equality(self) -> tuple:
        node = self.parse_relational()
        while self.peek()[1] in ("==", "!="):
            op = self.next()[1]
            node = ("binary", op, node, self.parse_relational())
        return node

    def parse_relational(self) -> tuple:
        node = self.parse_additive()
        while self.peek()[1] in ("<", ">", "<=", ">="):
            op = self.next()[1]
            node = ("binary", op, node, self.parse_additive())
        return node

    def parse_additive(self) -> tuple:
        node = self.parse_multiplicative()
        while self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            node = ("binary", op, node, self.parse_multiplicative())
        return node

    def parse_multiplicative(self) -> tuple:
        node = self.parse_unary()
        while self.peek()[1] in ("*", "/", "%"):
            op = self.next()[1]
            node = ("binary", op, node, self.parse_unary())
        return node

    def parse_unary(self) -> tuple:
        if self.peek()[1] in ("!", "-", "+"):
            op = self.next()[1]
            return ("unary", op, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self) -> tuple:
        node = self.parse_primary()
        while True:
            if self.peek()[1] == "[":
                self.next()
                index = self.parse_expression()
                self.expect("]")
                node = ("index", node, index)
            elif self.peek()[1] == "(":
                self.next()
                args = []
                if not self.accept(")"):
                    args.append(self.parse_expression())
                    while self.accept(","):
                        args.append(self.parse_expression())
                    self.expect(")")
                if node[0] != "name":
                    raise GalaxySyntaxError("只有具名函数可以被调用")
                node = ("call", node[1], args)
            else:
                return node

    def parse_primary(self) -> tuple:
        kind, value = self.next()
        if kind == "number":
            return ("number", int(value))
        if kind == "string":
            return ("str", unescape_string(value[1:-1]))
        if kind == "name":
            if value == "true":
                return ("bool", True)
            if value == "false":
                return ("bool", False)
            if value in KEYWORDS:
                raise GalaxySyntaxError(f"关键字不能当表达式：{value!r}")
            return ("name", value)
        if value == "(":
            node = self.parse_expression()
            self.expect(")")
            return node
        raise GalaxySyntaxError(f"不支持的表达式起始：{value!r}")


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class Frame:
    """一层作用域：``vars`` 是这一层声明的局部变量，``parent`` 指向上层（全局）。"""

    __slots__ = ("vars", "parent")

    def __init__(self, vars: dict | None = None, parent: "Frame | None" = None) -> None:
        self.vars = {} if vars is None else vars
        self.parent = parent

    def lookup(self, name: str) -> tuple[object, "Frame"]:
        frame: Frame | None = self
        while frame is not None:
            if name in frame.vars:
                return frame.vars[name], frame
            frame = frame.parent
        raise GalaxyRuntimeError(f"未声明的变量：{name}")

    def lookup_optional(self, name: str) -> "Frame | None":
        frame: Frame | None = self
        while frame is not None:
            if name in frame.vars:
                return frame
            frame = frame.parent
        return None


# --------------------------------------------------------------------------------------------------
# 【默认替身】只放「与用例断言无关、但仍被脚本内部调用」的函数，沙箱没显式提供时才生效。
#   BOTC_RoleNameStyled：角色名显示访问器（自定义角色名双色逐字渐变）。展开规则由
#   tools/tests/test_custom_role_gradient*.py 单独覆盖；其它用例只关心角色名原文，
#   这里按 scope 里的 g_roleName 原样返回，避免几十个既有沙箱重复写同一份替身。
#   需要真实展开的用例请在 funcs 里显式提供，显式优先。
# --------------------------------------------------------------------------------------------------
def _scope_role_name(scope: dict, role: object) -> object:
    names = scope.get("g_roleName")
    if names is None:
        return ""
    try:
        if isinstance(names, Array):
            return names.get(int(role))
        getter = getattr(names, "get", None)
        if getter is not None:
            return getter(int(role))
        return names[int(role)]
    except (KeyError, IndexError, TypeError, ValueError):
        return ""


DEFAULT_FUNCS: dict[str, Callable[[dict, list], object]] = {
    "BOTC_RoleNameStyled": lambda scope, args: _scope_role_name(scope, args[0]),
}


class Interpreter:
    """执行解析后的 AST。

    每个函数调用都从 ``run_function_body`` 新建一层 ``Frame``，
    局部变量不会互相覆盖；上层 ``scope`` 充当全局变量。
    """
    MAX_STEPS = 200000

    def __init__(self, scope: dict | Frame, funcs: dict[str, Callable], lenient: bool = True) -> None:
        root = scope if isinstance(scope, Frame) else Frame(scope)
        self.scope = root.vars
        self.frame = Frame({}, root)
        self.funcs = funcs
        self.steps = 0
        # 老测试直接跑函数体、不绑定形参：读不到的名字按 0 处理（Galaxy 里形参就是局部变量）。
        # 需要严格校验时传 lenient=False。
        self.lenient = lenient

    def run(self, statements: Iterable[tuple]):
        self.steps = 0
        try:
            for statement in statements:
                self.exec(statement)
        except _Return as done:
            return done.value
        return None

    def tick(self) -> None:
        self.steps += 1
        if self.steps > self.MAX_STEPS:
            raise GalaxyRuntimeError("执行步数过多，疑似死循环")

    # ── 语句执行 ──────────────────────────────────────────────────
    def exec(self, node: tuple) -> None:
        self.tick()
        kind = node[0]
        if kind == "block":
            for statement in node[1]:
                self.exec(statement)
        elif kind == "decl":
            _, name, literal_kind, init = node
            if literal_kind == "bool":
                default = False
            elif literal_kind == "string":
                default = ""
            else:
                default = 0
            self.frame.vars[name] = default if init is None else self.eval(init)
        elif kind == "decl_array":
            _, name, size = node
            self.frame.vars[name] = Array(self.eval(size), name)
        elif kind == "assign":
            _, op, target, expr = node
            value = self.eval(expr)
            if op != "=":
                current = self.eval(target)
                if op == "+=":
                    value = current + value
                elif op == "-=":
                    value = current - value
                elif op == "*=":
                    value = current * value
                else:
                    value = int(current / value)
            self.store(target, value)
        elif kind == "if":
            _, cond, then_body, else_body = node
            if self.eval(cond):
                self.exec(then_body)
            elif else_body is not None:
                self.exec(else_body)
        elif kind == "for":
            _, init, cond, step, body = node
            if init is not None:
                self.exec(init)
            while True:
                self.tick()
                if cond is not None and not self.eval(cond):
                    break
                try:
                    self.exec(body)
                except _Continue:
                    pass
                except _Break:
                    break
                if step is not None:
                    self.exec(step)
        elif kind == "while":
            _, cond, body = node
            while True:
                self.tick()
                if not self.eval(cond):
                    break
                try:
                    self.exec(body)
                except _Continue:
                    pass
                except _Break:
                    break
        elif kind == "continue":
            raise _Continue()
        elif kind == "break":
            raise _Break()
        elif kind == "return":
            raise _Return(None if node[1] is None else self.eval(node[1]))
        elif kind == "expr":
            self.eval(node[1])
        else:
            raise GalaxySyntaxError(f"未知语句：{kind!r}")

    def store(self, target: tuple, value) -> None:
        if target[0] == "name":
            owner = self.frame.lookup_optional(target[1])
            if owner is None:
                raise GalaxyRuntimeError(f"未声明的变量：{target[1]}")
            owner.vars[target[1]] = value
            return
        if target[0] == "index":
            container = self.eval(target[1])
            if not isinstance(container, Array):
                raise GalaxyRuntimeError("下标赋值的目标不是数组")
            container.set(int(self.eval(target[2])), value)
            return
        raise GalaxySyntaxError("不支持的赋值目标")

    # ── 表达式求值 ────────────────────────────────────────────────
    def eval(self, node: tuple):
        self.tick()
        kind = node[0]
        if kind == "number":
            return node[1]
        if kind == "bool":
            return node[1]
        if kind == "str":
            return node[1]
        if kind == "name":
            if self.lenient and self.frame.lookup_optional(node[1]) is None:
                self.frame.vars[node[1]] = 0
                return 0
            value, _ = self.frame.lookup(node[1])
            return value
        if kind == "index":
            container = self.eval(node[1])
            if not isinstance(container, Array):
                raise GalaxyRuntimeError("下标读取的目标不是数组")
            return container.get(int(self.eval(node[2])))
        if kind == "unary":
            value = self.eval(node[2])
            if node[1] == "!":
                return not value
            if node[1] == "-":
                return -value
            return value
        if kind == "binary":
            return self.eval_binary(node[1], node[2], node[3])
        if kind == "call":
            name = node[1]
            if name not in self.funcs:
                default = DEFAULT_FUNCS.get(name)
                if default is None:
                    raise GalaxyRuntimeError(f"测试没有提供函数：{name}")
                return default(self.scope, [self.eval(arg) for arg in node[2]])
            return self.funcs[name](*[self.eval(arg) for arg in node[2]])
        raise GalaxySyntaxError(f"未知表达式：{kind!r}")

    def eval_binary(self, op: str, left_node: tuple, right_node: tuple):
        if op == "&&":
            return bool(self.eval(left_node)) and bool(self.eval(right_node))
        if op == "||":
            return bool(self.eval(left_node)) or bool(self.eval(right_node))
        left = self.eval(left_node)
        right = self.eval(right_node)
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if op == "<":
            return left < right
        if op == ">":
            return left > right
        if op == "<=":
            return left <= right
        if op == ">=":
            return left >= right
        if op == "+":
            if isinstance(left, str) or isinstance(right, str):
                return f"{left}{right}"
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            return int(left / right)
        if op == "%":
            return left % right
        raise GalaxySyntaxError(f"未知运算符：{op!r}")


def run_function_body(
    body: str,
    scope: dict,
    funcs: dict[str, Callable],
    params: Iterable[str] | None = None,
    args: Iterable = (),
    lenient: bool = False,
) -> object:
    """解析并执行一段 Galaxy 函数体（不含最外层大括号）。

    ``params`` / ``args`` 用于绑定形参；不传时按严格模式执行，
    读到未声明的名字会直接报错（避免写坏变量名后测试悄悄失效）。
    """
    statements = Parser(tokenize(body)).parse_program()
    interp = Interpreter(scope, funcs, lenient=lenient)
    if params is not None:
        for name, value in zip(params, args):
            interp.frame.vars[name] = value
    return interp.run(statements)


SIG_DEF = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*\{",
    re.MULTILINE,
)


def param_names(source: str, name: str) -> list[str]:
    """从（已遮罩字符串的）脚本源码里取某个函数的形参名。"""
    for match in SIG_DEF.finditer(source):
        if match.group(1) != name:
            continue
        names = []
        for part in match.group(2).split(","):
            part = part.strip()
            if part:
                names.append(part.split()[-1])
        return names
    return []

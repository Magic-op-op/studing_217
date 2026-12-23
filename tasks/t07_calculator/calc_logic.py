import math
import re

TOKEN_RE = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
    r"|<=|>=|==|!=|\S"
)


def eval_logic(expr, env=None):
    env = env or {}
    tokens = TOKEN_RE.findall(expr)
    i = 0

    def peek():
        return tokens[i] if i < len(tokens) else None

    def take():
        nonlocal i
        t = peek()
        i += 1
        return t

    def parse_or():
        v = parse_and()
        while peek() and peek().upper() == "OR":
            take()
            r = parse_and()
            if not isinstance(v, bool) or not isinstance(r, bool):
                raise ValueError("логическая операция требует boolean")
            v = v or r
        return v

    def parse_and():
        v = parse_not()
        while peek() and peek().upper() == "AND":
            take()
            r = parse_not()
            if not isinstance(v, bool) or not isinstance(r, bool):
                raise ValueError("логическая операция требует boolean")
            v = v and r
        return v

    def parse_not():
        if peek() and peek().upper() == "NOT":
            take()
            v = parse_not()
            if not isinstance(v, bool):
                raise ValueError("NOT требует boolean")
            return not v
        return parse_cmp()

    def parse_cmp():
        left = parse_atom()
        if peek() in ("<", "<=", ">", ">=", "==", "!="):
            op = take()
            right = parse_atom()
            return compare(left, op, right)
        return left

    def parse_atom():
        t = take()
        if t is None:
            raise ValueError("неожиданный конец")
        if t == "(":
            v = parse_or()
            if take() != ")":
                raise ValueError("не закрыта скобка")
            return v
        if t in ("+", "-"):
            v = parse_atom()
            if isinstance(v, bool):
                raise ValueError("знак допустим только перед числом")
            return -v if t == "-" else v
        low = t.lower()
        if low == "true":
            return True
        if low == "false":
            return False
        if t in env:
            return env[t]
        if t[0] in "0123456789.":
            value = float(t) if any(c in t for c in ".eE") else int(t)
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("некорректное число")
            return value
        raise ValueError("неизвестное имя или некорректный символ")

    def compare(a, op, b):
        if isinstance(a, bool) or isinstance(b, bool):
            if isinstance(a, bool) and isinstance(b, bool) and op in ("==", "!="):
                return (a == b) if op == "==" else (a != b)
            raise ValueError("некорректное сравнение")
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "==": a == b, "!=": a != b}[op]

    result = parse_or()
    if peek() is not None:
        raise ValueError("лишние символы в логическом выражении")
    if not isinstance(result, bool):
        raise ValueError("ожидалось логическое выражение")
    return result

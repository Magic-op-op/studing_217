import math
import re

NUMBER_PATTERN = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
SIGNED_NUMBER_RE = re.compile(rf"[+-]?{NUMBER_PATTERN}")
TOKEN_RE = re.compile(rf"{NUMBER_PATTERN}|[A-Za-z_][A-Za-z0-9_]*|\*\*|[(),+\-*/^]")
MAX_INT = 10 ** 1000


def check_number(value):
    if isinstance(value, int):
        if abs(value) >= MAX_INT:
            raise ValueError("слишком большое целое число")
    elif not isinstance(value, float) or not math.isfinite(value):
        raise ValueError("результат должен быть конечным действительным числом")
    return value


def parse_number(text):
    if not SIGNED_NUMBER_RE.fullmatch(text):
        raise ValueError("некорректное число")
    value = float(text) if any(c in text for c in ".eE") else int(text)
    return check_number(value)


def tokenize(expr):
    tokens = []
    pos = 0
    while pos < len(expr):
        if expr[pos].isspace():
            pos += 1
            continue
        m = TOKEN_RE.match(expr, pos)
        if not m:
            raise ValueError("некорректный символ")
        tokens.append(m.group(0))
        pos = m.end()
    return tokens


class Parser:
    def __init__(self, tokens, env):
        self.tokens = tokens
        self.i = 0
        self.env = env

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def parse(self):
        val = self.parse_add()
        if self.peek() is not None:
            raise ValueError("лишние символы")
        return val

    def parse_add(self):
        val = self.parse_mul()
        while self.peek() in ("+", "-"):
            op = self.take()
            rhs = self.parse_mul()
            val = check_number(val + rhs if op == "+" else val - rhs)
        return val

    def parse_mul(self):
        val = self.parse_unary()
        while self.peek() in ("*", "/"):
            op = self.take()
            rhs = self.parse_unary()
            if op == "*":
                val = val * rhs
            else:
                if rhs == 0:
                    raise ZeroDivisionError("деление на ноль")
                val = val / rhs
            val = check_number(val)
        return val

    def parse_unary(self):
        if self.peek() == "-":
            self.take()
            return -self.parse_unary()
        if self.peek() == "+":
            self.take()
            return self.parse_unary()
        return self.parse_pow()

    def parse_pow(self):
        val = check_number(self.parse_atom())
        if self.peek() in ("^", "**"):
            self.take()
            rhs = self.parse_unary()
            if val == 0 and rhs == 0:
                raise ValueError("ноль в нулевой степени не определён")
            if isinstance(val, int) and isinstance(rhs, int) and abs(val) > 1:
                # Для степени двойки это нижняя оценка размера результата.
                power_bits = (abs(val).bit_length() - 1) * rhs
                if power_bits >= MAX_INT.bit_length():
                    raise ValueError("слишком большое целое число")
                if rhs < 0:
                    if power_bits <= -1075:
                        return 0.0
                    return 1 / (val ** -rhs)
            return check_number(val ** rhs)
        return val

    def parse_atom(self):
        t = self.take()
        if t is None:
            raise ValueError("неожиданный конец выражения")
        if t == "(":
            val = self.parse_add()
            if self.take() != ")":
                raise ValueError("не закрыта скобка")
            return val
        if t[0] in "0123456789.":
            return parse_number(t)
        if t in self.env:
            if isinstance(self.env[t], bool):
                raise ValueError("логическое значение в числовом выражении")
            return self.env[t]
        if t in ("sqrt", "ln", "log", "abs", "sin", "cos", "tan", "exp"):
            if self.take() != "(":
                raise ValueError("ожидалась скобка")
            arg = self.parse_add()
            if t == "log" and self.peek() == ",":
                self.take()
                base = self.parse_add()
                if self.take() != ")":
                    raise ValueError("не закрыта скобка")
                if arg <= 0 or base <= 0 or base == 1:
                    raise ValueError("некорректный логарифм")
                return math.log(arg, base)
            if self.take() != ")":
                raise ValueError("не закрыта скобка")
            if t == "sqrt":
                if arg < 0:
                    raise ValueError("корень из отрицательного числа")
                return math.sqrt(arg)
            if t in ("ln", "log"):
                if arg <= 0:
                    raise ValueError("логарифм определён только для положительных чисел")
                return math.log(arg) if t == "ln" else math.log10(arg)
            if t == "abs":
                return abs(arg)
            if t == "tan" and abs(math.remainder(arg, math.pi)) == math.pi / 2:
                raise ValueError("тангенс не определён")
            result = getattr(math, t)(arg)
            if t in ("sin", "cos", "tan") and abs(result) < 1e-12:
                return 0.0
            return result
        if t == "pi":
            return math.pi
        if t == "e":
            return math.e
        raise ValueError("неизвестное имя")


def evaluate(expr, env=None):
    return Parser(tokenize(expr), env or {}).parse()

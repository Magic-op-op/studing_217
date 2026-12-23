import math
import re
from decimal import Decimal, localcontext
from fractions import Fraction

NUMBER_RE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
ROW_PATTERN = r"\[[^\[\]]*\]"


def parse_matrix_number(text, exact=False):
    if not NUMBER_RE.fullmatch(text):
        raise ValueError("некорректное число в матрице")
    if not any(c in text for c in ".eE"):
        return int(text)
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("число в матрице должно быть конечным")
    if exact:
        return Decimal(text) if value != 0 else Decimal(0)
    return value


def parse_matrix(text, exact=False):
    text = text.strip()
    if not (text.startswith("[") and text.endswith("]")):
        raise ValueError("матрица в скобках")
    inner = text[1:-1].strip()
    if not re.fullmatch(rf"{ROW_PATTERN}(?:\s*,\s*{ROW_PATTERN})*", inner):
        raise ValueError("некорректные строки матрицы")
    result = [
        [parse_matrix_number(v.strip(), exact) for v in row[1:-1].split(",")]
        for row in re.findall(ROW_PATTERN, inner)
    ]
    if any(len(r) != len(result[0]) for r in result):
        raise ValueError("некорректная матрица")
    return result


def add(a, b):
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ValueError(f"несовместимые размеры матриц {len(a)}×{len(a[0])} и {len(b)}×{len(b[0])}")
    return [[x + y for x, y in zip(r1, r2)] for r1, r2 in zip(a, b)]


def sub(a, b):
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ValueError(f"несовместимые размеры матриц {len(a)}×{len(a[0])} и {len(b)}×{len(b[0])}")
    return [[x - y for x, y in zip(r1, r2)] for r1, r2 in zip(a, b)]


def mul(a, b):
    if not a or not b or len(a[0]) != len(b):
        raise ValueError(f"несовместимые размеры матриц {len(a)}×{len(a[0])} и {len(b)}×{len(b[0])}")
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def mul_scalar(a, k):
    return [[x * k for x in row] for row in a]


def det(a):
    n = len(a)
    if n == 0 or any(len(r) != n for r in a):
        raise ValueError("матрица должна быть квадратной")
    integer = all(isinstance(value, int) for row in a for value in row)
    rows = [row[:] for row in a] if integer else [[Fraction(str(v)) for v in row] for row in a]
    sign = previous = 1
    # Алгоритм Барейса сохраняет точность при исключении элементов столбца.
    for k in range(n - 1):
        pivot_row = next((i for i in range(k, n) if rows[i][k] != 0), None)
        if pivot_row is None:
            return 0 if integer else Decimal(0)
        if pivot_row != k:
            rows[k], rows[pivot_row] = rows[pivot_row], rows[k]
            sign = -sign
        pivot = rows[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                numerator = pivot * rows[i][j] - rows[i][k] * rows[k][j]
                rows[i][j] = numerator // previous if integer else numerator / previous
            rows[i][k] = 0
        previous = pivot
    result = sign * rows[-1][-1]
    if integer:
        return result
    # В знаменателе десятичной дроби есть только множители 2 и 5.
    numerator = Decimal(result.numerator)
    with localcontext() as context:
        context.prec = max(context.prec, numerator.adjusted() + result.denominator.bit_length() + 1)
        return numerator / result.denominator


def transpose(a):
    if not a:
        raise ValueError("пустая матрица")
    return [list(r) for r in zip(*a)]

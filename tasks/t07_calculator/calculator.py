#Задача 7. Калькулятор
import re
import sys
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext
from calc_math import SIGNED_NUMBER_RE, TOKEN_RE, evaluate, parse_number
from calc_convert import convert, format_conversion
from calc_matrix import parse_matrix, parse_matrix_number, add, sub, mul, mul_scalar, det, transpose
from calc_logic import eval_logic

DEFAULT_PRECISION = 10
LOGIC_RE = re.compile(r"\b(?:and|or|not|true|false)\b|[<>]|==|!=", re.IGNORECASE | re.ASCII)


def fmt_num(value, precision, scientific=True):
    if isinstance(value, int):
        return str(value)
    d = Decimal(str(value))
    if not d.is_finite():
        raise ValueError("результат должен быть конечным числом")
    if d == 0:
        return "0.0"
    exponent = d.adjusted()
    q = Decimal(1).scaleb(-precision)
    if scientific and (exponent >= 15 or exponent < -6):
        with localcontext() as context:
            context.prec = max(context.prec, len(d.as_tuple().digits))
            rounded = d.scaleb(-exponent).quantize(q, rounding=ROUND_HALF_UP)
        if rounded.adjusted() == 1:
            rounded = rounded.scaleb(-1)
            exponent += 1
        return f"{rounded.normalize():f}e{exponent:+d}"
    with localcontext() as context:
        context.prec = max(context.prec, exponent + precision + 2)
        rounded = d.quantize(q, rounding=ROUND_HALF_UP)
    if rounded == 0:
        return "0.0"
    s = format(rounded, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if "." in s else s + ".0"


def parse_vars(line):
    parts = re.split(r",\s*где\b", line, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        return line, {}
    expr, tail = parts
    env = {}
    for part in tail.split(","):
        if "=" not in part:
            raise ValueError("некорректная переменная")
        k, v = part.split("=", 1)
        k = k.strip()
        v = v.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
            raise ValueError("некорректная переменная")
        vl = v.lower()
        if vl in ("true", "false"):
            env[k] = vl == "true"
        else:
            env[k] = parse_number(v)
    return expr, env


def process(line, state):
    line = line.strip()
    if not line:
        return None
    parts = line.split()
    command = parts[0].lower()
    if command in ("exit", "quit") and len(parts) == 1:
        return "EXIT"
    if command == "precision":
        if len(parts) == 1:
            p = state["precision"]
            message = "Текущая точность"
        elif len(parts) == 2 and re.fullmatch(r"[+-]?[0-9]+", parts[1]):
            try:
                p = int(parts[1])
            except ValueError:
                return "ОШИБКА: некорректная точность"
            if not 0 <= p <= 15:
                return "ОШИБКА: точность вне диапазона"
            state["precision"] = p
            message = "Точность установлена"
        else:
            return "ОШИБКА: некорректная точность"
        word = "знак" if p % 10 == 1 and p % 100 != 11 else ("знака" if 2 <= p % 10 <= 4 and not (12 <= p % 100 <= 14) else "знаков")
        return f"{message}: {p} {word} после запятой"
    if command == "convert":
        if len(parts) != 5 or parts[3].lower() not in ("to", "in"):
            return "ОШИБКА: некорректный convert"
        if not SIGNED_NUMBER_RE.fullmatch(parts[1]):
            return "ОШИБКА: некорректное число"
        try:
            res = format_conversion(convert(parts[1], parts[2], parts[4]))
        except DecimalException:
            return "ОШИБКА: число вне диапазона"
        except ValueError as e:
            return f"ОШИБКА: {e}"
        return f"= {res} {parts[4]}"
    if command == "matrix":
        return process_matrix(line, state)
    if command == "history" and len(parts) == 1:
        if not state["history"]:
            return "История пуста"
        return "\n".join(f"  {i}. {h}" for i, h in enumerate(state["history"], 1))
    if command == "save":
        return process_save(line, state)
    if command == "help" and len(parts) == 1:
        return "Команды:\n  convert, matrix, precision, history, save, help"
    try:
        expr, env = parse_vars(line)
        if LOGIC_RE.search(expr) or any(isinstance(env.get(token), bool) for token in TOKEN_RE.findall(expr)):
            val = eval_logic(expr, env)
            res = "true" if val else "false"
        else:
            val = evaluate(expr, env)
            res = fmt_num(val, state["precision"])
    except ZeroDivisionError:
        return "ОШИБКА: деление на ноль"
    except (ValueError, OverflowError, RecursionError, DecimalException) as e:
        return f"ОШИБКА: {e}"
    return f"= {res}"


def format_matrix(m, precision):
    rows = [", ".join(fmt_num(x, precision, scientific=False) for x in row) for row in m]
    return "= [" + ",\n   ".join("[" + r + "]" for r in rows) + "]"


def find_matrix_end(s, start):
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "[":
            depth += 1
        elif s[i] == "]":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("не закрыта скобка матрицы")


def process_matrix(line, state):
    rest = line[len("matrix"):].strip()
    if not rest:
        return "ОШИБКА: некорректная матрица"
    parts = rest.split(None, 1)
    operation = parts[0].lower()
    precision = state["precision"]
    try:
        if operation in ("det", "transpose", "t"):
            if len(parts) != 2:
                raise ValueError("не указана матрица")
            mat = parse_matrix(parts[1], exact=operation == "det")
            if operation == "det":
                return f"= {fmt_num(det(mat), precision)}"
            return format_matrix(transpose(mat), precision)
        idx = rest.find("[")
        if idx == -1:
            raise ValueError("некорректная матрица")
        end = find_matrix_end(rest, idx)
        left_txt = rest[:idx].strip()
        mat_txt = rest[idx:end + 1]
        right_txt = rest[end + 1:].strip()
        mat = parse_matrix(mat_txt)
        if left_txt:
            if right_txt or not left_txt.endswith("*"):
                raise ValueError("некорректная операция с матрицей")
            k = parse_matrix_number(left_txt[:-1].strip())
            return format_matrix(mul_scalar(mat, k), precision)
        if right_txt:
            op, rhs = right_txt[0], right_txt[1:].strip()
            operations = {"+": add, "-": sub, "*": mul}
            if rhs.startswith("[") and op in operations:
                mat = operations[op](mat, parse_matrix(rhs))
            elif op == "*":
                mat = mul_scalar(mat, parse_matrix_number(rhs))
            else:
                raise ValueError("некорректная операция с матрицей")
        return format_matrix(mat, precision)
    except (ValueError, OverflowError, DecimalException) as e:
        return f"ОШИБКА: {e}"


def process_save(line, state):
    parts = line.split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        return "ОШИБКА: не указан файл"
    path = parts[1].strip()
    try:
        with open(path, "w", encoding="utf-8") as f:
            for i, h in enumerate(state["history"], 1):
                f.write(f"{i}. {h}\n")
    except (OSError, ValueError):
        return "ОШИБКА: не удалось сохранить"
    return f"История сохранена: {path}"


def main():
    state = {"precision": DEFAULT_PRECISION, "history": []}
    if len(sys.argv) > 1:
        line = " ".join(sys.argv[1:])
        res = process(line, state)
        if res is None or res == "EXIT":
            return 0
        print(res)
        return 1 if res.startswith("ОШИБКА") else 0
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        res = process(line, state)
        if res == "EXIT":
            break
        print(res)
        command = line.split(None, 1)[0].lower()
        if command in ("precision", "save") or line.lower() in ("history", "help"):
            continue
        if res.startswith("= "):
            value = res[2:].replace("\n   ", " ")
            state["history"].append(f"{line} = {value}")
        elif res.startswith("ОШИБКА:"):
            state["history"].append(f"{line} → ОШИБКА")
    return 0


if __name__ == "__main__":
    sys.exit(main())

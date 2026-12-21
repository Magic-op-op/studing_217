# Задача №1. Расписание поездов
import re
import sys

TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def fail(msg, code=1):
    print(f"Ошибка: {msg}", file=sys.stderr)
    sys.exit(code)


def fail_line(line_no, msg, code=1):
    print(f"Ошибка: строка {line_no}: {msg}", file=sys.stderr)
    sys.exit(code)


def parse_time(value, is_departure=False):
    m = TIME_RE.match(value)
    if not m:
        raise ValueError(f"некорректное время {value}")
    h, mi = int(m.group(1)), int(m.group(2))
    if h == 24 and mi == 0 and is_departure:
        return 24 * 60
    if h > 23 or mi > 59:
        raise ValueError(f"время вне диапазона {value}")
    return h * 60 + mi


def format_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def read_lines():
    if len(sys.argv) > 2:
        fail("слишком много аргументов", 2)
    if len(sys.argv) == 2:
        try:
            with open(sys.argv[1], "r", encoding="utf-8") as f:
                return f.readlines()
        except OSError:
            fail(f"файл не найден: {sys.argv[1]}", 1)
    return sys.stdin.readlines()


def parse_schedule(lines):
    trains = []
    names_seen = set()

    for idx, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        low = line.lower()
        if "прибытие" not in low or "отправление" not in low:
            fail_line(idx, "не удалось разобрать строку")

        pos = low.find("прибытие")
        head = line[:pos].strip()
        if head.endswith(":"):
            head = head[:-1].strip()
        name = head
        if not name:
            fail_line(idx, "пустое название")

        if name in names_seen:
            fail_line(idx, f"поезд {name} встречается дважды")
        names_seen.add(name)

        tail = line[pos:]
        tail2 = re.sub(r"^прибытие\s*", "", tail, flags=re.IGNORECASE).lstrip()
        if re.match(r"^:\s*\d{1,2}:\d{2}", tail2):
            tail2 = tail2[1:].lstrip()

        parts = tail2.split(",", 1)
        if len(parts) != 2:
            fail_line(idx, "не удалось разобрать строку")

        arr_str = parts[0].strip()
        dep_part = re.sub(r"^\s*отправление\s*", "", parts[1].strip(), flags=re.IGNORECASE).lstrip()
        if re.match(r"^:\s*\d{1,2}:\d{2}", dep_part):
            dep_part = dep_part[1:].lstrip()
        dep_str = dep_part.strip()

        try:
            arr = parse_time(arr_str, is_departure=False)
            dep = parse_time(dep_str, is_departure=True)
        except ValueError as e:
            fail_line(idx, f"{name}: {e}")

        overnight = dep < arr
        if overnight:
            dep += 24 * 60

        if dep - arr > 120:
            fail_line(idx, f"{name}: стоянка больше 2 часов: {arr_str}–{dep_str}")
        if dep == arr:
            fail_line(idx, f"{name}: нулевая стоянка: {arr_str}–{dep_str}")

        trains.append((arr, idx, name, dep, dep_str, overnight))
    return trains


def main():
    lines = read_lines()
    trains = parse_schedule(lines)

    if not trains:
        print("Минимальное количество платформ: 0")
        return

    trains.sort(key=lambda x: (x[0], x[1]))
    platforms = []

    for arr, _, name, dep, dep_str, overnight in trains:
        placed = False
        for p in platforms:
            if p["free"] <= arr:
                p["free"] = dep
                p["trains"].append((name, arr, dep_str, overnight))
                placed = True
                break
        if not placed:
            platforms.append({
                "free": dep,
                "trains": [(name, arr, dep_str, overnight)],
            })

    print(f"Минимальное количество платформ: {len(platforms)}")
    print()
    print("Распределение по платформам:")
    for i, p in enumerate(platforms, start=1):
        items = []
        for name, arr, dep_str, overnight in p["trains"]:
            dep_out = dep_str if (overnight or dep_str == "24:00") else format_time(parse_time(dep_str))
            items.append(f"{name} ({format_time(arr)}–{dep_out})")
        print(f"  Платформа {i}: {', '.join(items)}")


if __name__ == "__main__":
    main()
import argparse
import re
import sys
from collections import Counter, OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path

TIME_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})[ T](?P<time>\d{2}:\d{2}:\d{2})"
    r"(?:\.\d+)?(?P<tz>Z|[+-]\d{2}:?\d{2})?$"
)
CODE_RE = re.compile(
    r"(?:^|[\s,;|])code\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^,\s;|]+))",
    re.IGNORECASE,
)
LINE_RE = re.compile(
    r"^(?P<stamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
    r"\s*(?P<sep>[|;\t])\s*(?P<kind>[A-Za-z][A-Za-z0-9_]*)"
    r"(?:\s*(?P=sep)\s*(?P<desc>.*))?$"
)
EPOCH_DATE = datetime(1970, 1, 1, tzinfo=timezone.utc).date()


class CliParser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write(f"Ошибка: {message}\n")
        raise SystemExit(2)


def fmt_num(n):
    return f"{n:,}".replace(",", " ")


def plural_ru(n, one, few, many):
    mod100 = abs(n) % 100
    if 11 <= mod100 <= 19:
        word = many
    else:
        mod10 = mod100 % 10
        if mod10 == 1:
            word = one
        elif 2 <= mod10 <= 4:
            word = few
        else:
            word = many
    return f"{fmt_num(n)} {word}"


def fmt_bytes(size):
    if size < 1024:
        return f"{size} Б"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} КБ"
    return f"{size / (1024 * 1024):.1f} МБ"


def parse_tz(raw):
    if not raw or raw == "Z":
        return timezone.utc
    sign = -1 if raw.startswith("-") else 1
    digits = raw[1:].replace(":", "")
    if len(digits) != 4 or not digits.isdigit():
        raise ValueError("bad tz")
    hours, minutes = int(digits[:2]), int(digits[2:])
    if hours > 14 or minutes > 59:
        raise ValueError("bad tz range")
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def parse_dt(text):
    m = TIME_RE.match(text.strip())
    if not m:
        raise ValueError("bad dt")
    hh, mm, ss = map(int, m.group("time").split(":"))
    if hh > 23 or mm > 59 or ss > 59:
        raise ValueError("bad time range")
    tz = parse_tz(m.group("tz"))
    dt = datetime.strptime(f"{m.group('date')} {m.group('time')}", "%Y-%m-%d %H:%M:%S")
    return dt.replace(tzinfo=tz).astimezone(timezone.utc)


def parse_line(line):
    m = LINE_RE.match(line.strip())
    if not m:
        return None
    try:
        dt = parse_dt(m.group("stamp"))
    except ValueError:
        return None
    desc = m.group("desc") or ""
    return dt, m.group("kind").upper(), desc


def extract_codes(desc):
    codes = []
    for m in CODE_RE.finditer(desc):
        val = next((g for g in m.groups() if g), None)
        if val:
            codes.append(val)
    return codes


def sort_codes(codes):
    return sorted(codes, key=lambda c: (not c.isdigit(), int(c) if c.isdigit() else c))


def fmt_dt(dt, with_date):
    return dt.strftime("%Y-%m-%d %H:%M:%S" if with_date else "%H:%M:%S")


def fmt_slot(slot_idx, bucket_mins, day, with_date):
    start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(
        minutes=slot_idx * bucket_mins
    )
    end = start + timedelta(minutes=bucket_mins)
    if not with_date:
        return f"{start:%H:%M}–{end:%H:%M}"
    return f"{start:%Y-%m-%d %H:%M}–{end:%H:%M}"


def build_report(file_path, bucket_mins, gap_mins):
    path = Path(file_path)
    file_size = path.stat().st_size

    total = parsed = broken = out_of_order = 0
    broken_samples = []
    by_type = OrderedDict()
    days = set()

    first_dt = last_dt = None
    gaps = []
    buckets = Counter()
    slots_per_day = (24 * 60) // bucket_mins

    streaks = []
    streak = None

    def flush_streak():
        nonlocal streak
        if streak and streak["count"] >= 3:
            streaks.append(streak)
        streak = None

    with path.open("r", encoding="utf-8-sig", errors="replace") as fh:
        for line_no, raw in enumerate(fh, start=1):
            line = raw.rstrip("\r\n")
            if not line.strip():
                continue

            total += 1
            parsed_line = parse_line(line)
            if not parsed_line:
                broken += 1
                if len(broken_samples) < 10:
                    broken_samples.append((line_no, line))
                continue

            dt, kind, desc = parsed_line
            parsed += 1
            by_type[kind] = by_type.get(kind, 0) + 1
            days.add(dt.date())

            if first_dt is None or dt < first_dt:
                first_dt = dt

            if last_dt is None:
                last_dt = dt
            elif dt < last_dt:
                out_of_order += 1
            else:
                delta = dt - last_dt
                gap_min = int(delta.total_seconds() // 60)
                if delta > timedelta(minutes=gap_mins):
                    gaps.append((last_dt, dt, gap_min))
                last_dt = dt

            day_idx = (dt.date() - EPOCH_DATE).days
            slot_idx = (dt.hour * 60 + dt.minute) // bucket_mins
            buckets[(day_idx, slot_idx)] += 1

            if kind == "ERROR":
                codes = extract_codes(desc)
                if streak is None:
                    streak = {"start": dt, "end": dt, "count": 1, "codes": set(codes)}
                else:
                    streak["end"] = dt
                    streak["count"] += 1
                    streak["codes"].update(codes)
            else:
                flush_streak()

    flush_streak()

    with_date = len(days) > 1
    lines = [
        f"Отчёт по файлу {path.name}:",
        f"  Размер файла: {fmt_bytes(file_size)}",
        f"  Всего строк: {fmt_num(total)}",
        f"  Успешно разобрано: {fmt_num(parsed)}",
        "  Битых строк: 0" if broken == 0 else f"  Битых строк: {fmt_num(broken)} (пропущены)",
    ]
    if out_of_order:
        lines.append(f"  Записано не по порядку времени: {fmt_num(out_of_order)}")

    if broken_samples:
        lines.extend(["", "Примеры битых строк:"])
        for line_no, text in broken_samples:
            lines.append(f"  строка {line_no}: {text}")

    lines.extend(["", "Статистика по типам событий:"])
    if not by_type:
        lines.append("  нет событий")
    else:
        pad = max(len(k) for k in by_type) + 2
        formatted_counts = {k: fmt_num(v) for k, v in by_type.items()}
        num_width = max(len(s) for s in formatted_counts.values())
        for kind, cnt in by_type.items():
            pct = (cnt / parsed * 100.0) if parsed else 0.0
            lines.append(f"  {kind:<{pad}}: {formatted_counts[kind]:>{num_width}} ({pct:.1f}%)")

    lines.extend(["", "Пики активности:"])
    if not parsed or first_dt is None or last_dt is None:
        lines.append("  нет данных")
    else:
        start_day = (first_dt.date() - EPOCH_DATE).days
        start_slot = (first_dt.hour * 60 + first_dt.minute) // bucket_mins
        end_day = (last_dt.date() - EPOCH_DATE).days
        end_slot = (last_dt.hour * 60 + last_dt.minute) // bucket_mins

        slots = []
        for d in range(start_day, end_day + 1):
            s0 = start_slot if d == start_day else 0
            s1 = end_slot if d == end_day else slots_per_day - 1
            for s in range(s0, s1 + 1):
                key = (d, s)
                slots.append((key, buckets.get(key, 0)))

        peak_key, peak_cnt = max(slots, key=lambda item: (item[1], -item[0][0], -item[0][1]))
        quiet_key, quiet_cnt = min(slots, key=lambda item: (item[1], item[0][0], item[0][1]))
        avg = parsed / len(slots)

        peak_day = EPOCH_DATE + timedelta(days=peak_key[0])
        quiet_day = EPOCH_DATE + timedelta(days=quiet_key[0])

        lines.append(
            f"  Максимальная нагрузка: {fmt_slot(peak_key[1], bucket_mins, peak_day, with_date)} "
            f"({plural_ru(peak_cnt, 'событие', 'события', 'событий')})"
        )
        lines.append(
            f"  Минимальная нагрузка: {fmt_slot(quiet_key[1], bucket_mins, quiet_day, with_date)} "
            f"({plural_ru(quiet_cnt, 'событие', 'события', 'событий')})"
        )
        lines.append(f"  Среднее за {bucket_mins} мин: {avg:.1f}")

    lines.extend(["", f"Подозрительные промежутки (более {gap_mins} мин без событий):"])
    if not gaps:
        lines.append("  не обнаружено")
    else:
        for start_gap, end_gap, mins in gaps:
            lines.append(f"  {fmt_dt(start_gap, with_date)} – {fmt_dt(end_gap, with_date)} ({mins} мин)")

    lines.extend(["", "Серии ошибок:"])
    if not streaks:
        lines.append("  не обнаружено")
    else:
        for st in streaks:
            codes_part = f" (code={', '.join(sort_codes(st['codes']))})" if st["codes"] else ""
            lines.append(
                f"  {fmt_dt(st['start'], with_date)}–{fmt_dt(st['end'], with_date)}: "
                f"{plural_ru(st['count'], 'ошибка', 'ошибки', 'ошибок')} подряд{codes_part} - ВОЗМОЖНЫЙ СБОЙ"
            )

    return "\n".join(lines)


def main():
    parser = CliParser(description="Анализатор дневника событий")
    parser.add_argument("file")
    parser.add_argument("--bucket", type=int, default=60)
    parser.add_argument("--gap", type=int, default=30)
    args = parser.parse_args()

    if args.bucket <= 0 or 1440 % args.bucket != 0:
        parser.error("--bucket должен быть положительным делителем 1440 минут")
    if args.gap < 0:
        parser.error("--gap не может быть отрицательным")

    path = Path(args.file)
    if not path.is_file():
        sys.stderr.write(f"Ошибка: файл не найден: {path}\n")
        raise SystemExit(1)

    report = build_report(path, args.bucket, args.gap)
    sys.stdout.write(report + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
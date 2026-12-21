# Задача 4. Симулятор очереди в магазине
import argparse
import heapq
import math
import random
import sys
from collections import deque


def format_int(n):
    return f"{n:,}".replace(",", " ")


def plural_people(n):
    if n % 10 == 1 and n % 100 != 11:
        word = "человек"
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = "человека"
    else:
        word = "человек"
    return f"{format_int(n)} {word}"


def plural_buyers(n):
    if n % 100 == 11:
        word = "покупателей"
    elif n % 10 == 1:
        word = "покупателя"
    else:
        word = "покупателей"

    return f"{format_int(n)} {word}"


def simulate(arrivals, cashiers=3, max_queue=10, close_time=None):
    events = [
        (float(t), order, float(service))
        for order, (t, service) in enumerate(arrivals)
        if close_time is None or t < close_time
    ]
    events.sort(key=lambda item: (item[0], item[1]))

    free = list(range(1, cashiers + 1))
    heapq.heapify(free)

    busy = []
    waiting = deque()

    arrived = len(events)
    balked = 0
    max_q = 0
    waits = []

    served_by_cashier = [0] * (cashiers + 1)
    busy_by_cashier = [0.0] * (cashiers + 1)

    total_service = 0.0
    last_finish = 0.0

    def begin_service(cashier, start, service, arrival_time):
        nonlocal total_service, last_finish

        waits.append(start - arrival_time)
        served_by_cashier[cashier] += 1
        busy_by_cashier[cashier] += service
        total_service += service

        finish = start + service
        last_finish = max(last_finish, finish)
        heapq.heappush(busy, (finish, cashier))

    def release_until(moment):
        while busy and busy[0][0] <= moment:
            finish, cashier = heapq.heappop(busy)

            if waiting:
                arrival_time, service = waiting.popleft()
                begin_service(cashier, finish, service, arrival_time)
            else:
                heapq.heappush(free, cashier)

    for arrival_time, _, service in events:
        release_until(arrival_time)

        if cashiers == 0:
            balked += 1
        elif free:
            cashier = heapq.heappop(free)
            begin_service(cashier, arrival_time, service, arrival_time)
        elif max_queue is not None and len(waiting) >= max_queue:
            balked += 1
        else:
            waiting.append((arrival_time, service))
            max_q = max(max_q, len(waiting))

    while busy:
        finish, cashier = heapq.heappop(busy)

        if waiting:
            arrival_time, service = waiting.popleft()
            begin_service(cashier, finish, service, arrival_time)
        else:
            heapq.heappush(free, cashier)

    served = sum(served_by_cashier[1:])
    avg_wait = sum(waits) / len(waits) if waits else 0.0
    stats_end = max(last_finish, close_time or 0.0)

    loads = [
        busy_by_cashier[c] / stats_end * 100.0
        if stats_end > 0 else 0.0
        for c in range(1, cashiers + 1)
    ]

    return {
        "arrived": arrived,
        "served": served,
        "balked": balked,
        "avg_wait": avg_wait,
        "max_wait": max(waits, default=0.0),
        "min_wait": min(waits, default=0.0),
        "max_queue": max_q,
        "avg_service": total_service / served if served else 0.0,
        "cashier_served": served_by_cashier,
        "loads": loads,
        "cashiers": cashiers,
    }


def print_report(stats, seed=None):
    if seed is None:
        print("Результаты симуляции:")
    else:
        print(f"Результаты симуляции (семя: {seed}):")

    print()
    print("Общая статистика:")
    print(f"  Всего пришло покупателей: {format_int(stats['arrived'])}")
    print(f"  Обслужено покупателей: {format_int(stats['served'])}")
    print(f"  Ушло из-за длинной очереди: {format_int(stats['balked'])}")

    print()
    print("Время ожидания:")
    print(f"  Среднее время ожидания: {stats['avg_wait']:.1f} мин")
    print(f"  Максимальное время ожидания: {stats['max_wait']:.1f} мин")
    print(f"  Минимальное время ожидания: {stats['min_wait']:.1f} мин")

    print()
    print("Очередь:")
    print(f"  Максимальная длина очереди: {plural_people(stats['max_queue'])}")
    print(
        f"  Среднее время обслуживания: "
        f"{stats['avg_service']:.1f} мин на покупателя"
    )

    print()
    print("Загрузка кассиров:")

    if stats["cashiers"] == 0:
        print("  кассиров нет")
    else:
        for cashier in range(1, stats["cashiers"] + 1):
            count = stats["cashier_served"][cashier]
            print(
                f"  Кассир {cashier}: обслужил {plural_buyers(count)}, "
                f"загрузка {stats['loads'][cashier - 1]:.0f}%"
            )


def error(message, code=2):
    print(f"Ошибка: {message}", file=sys.stderr)
    raise SystemExit(code)


def parse_int(value, name):
    try:
        return int(value)
    except (TypeError, ValueError):
        error(f"некорректное значение {name}: {value}")


def parse_float(value, name, code=2):
    try:
        result = float(value)
    except (TypeError, ValueError):
        error(f"некорректное значение {name}: {value}", code)

    if not math.isfinite(result):
        error(f"некорректное значение {name}: {value}", code)

    return result


def parse_service_range(value):
    if value.count("-") == 0:
        error("--service должен иметь формат MIN-MAX")

    if value.startswith("-"):
        split_at = value.find("-", 1)
    else:
        split_at = value.find("-")

    if split_at < 0:
        error("--service должен иметь формат MIN-MAX")

    low = parse_float(value[:split_at], "--service")
    high = parse_float(value[split_at + 1:], "--service")

    return low, high


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        error(message, 2)


def main(argv=None):
    parser = ArgumentParser(allow_abbrev=False)

    parser.add_argument("--cashiers", action="append")
    parser.add_argument("--max-queue", default="10")
    parser.add_argument("--close")
    parser.add_argument("--seed")
    parser.add_argument("--minutes")
    parser.add_argument("--interval")
    parser.add_argument("--service")

    parser.add_argument("--service-min")
    parser.add_argument("--service-max")

    args = parser.parse_args(argv)

    if args.cashiers is not None and len(args.cashiers) > 1:
        error("--cashiers нельзя указывать несколько раз")

    cashiers_value = args.cashiers[0] if args.cashiers else "3"
    cashiers = parse_int(cashiers_value, "--cashiers")

    if cashiers < 0:
        error("--cashiers должен быть >= 0")

    if args.max_queue.lower() == "none":
        max_queue = None
    else:
        max_queue = parse_int(args.max_queue, "--max-queue")

        if max_queue < 0:
            error("--max-queue должен быть >= 0")

    close_time = (
        parse_float(args.close, "--close")
        if args.close is not None else None
    )

    if close_time is not None and close_time < 0:
        error("--close должен быть >= 0")

    seed = parse_int(args.seed, "--seed") if args.seed is not None else None

    random_options_used = (
        args.minutes is not None
        or args.interval is not None
        or args.service is not None
        or args.service_min is not None
        or args.service_max is not None
    )

    if seed is None and random_options_used:
        error("--minutes, --interval и --service требуют указания --seed")

    if seed is not None and close_time is not None:
        error("--seed нельзя использовать вместе с --close")

    minutes = (
        parse_float(args.minutes, "--minutes")
        if args.minutes is not None else 720.0
    )

    interval = (
        parse_float(args.interval, "--interval")
        if args.interval is not None else 0.5
    )

    if minutes < 0:
        error("--minutes должен быть >= 0")

    if interval <= 0:
        error("--interval должен быть > 0")

    if args.service is not None:
        service_min, service_max = parse_service_range(args.service)
    else:
        service_min, service_max = 2.0, 5.0

    if args.service_min is not None:
        service_min = parse_float(args.service_min, "--service-min")

    if args.service_max is not None:
        service_max = parse_float(args.service_max, "--service-max")

    if service_min <= 0 or service_max <= 0:
        error("время обслуживания должно быть > 0")

    if service_min > service_max:
        error(
            "--service: минимальное время не может быть "
            "больше максимального"
        )

    arrivals = []

    if seed is not None:
        rng = random.Random(seed)
        current_time = 0.0

        while True:
            current_time += rng.expovariate(1.0 / interval)

            if current_time >= minutes:
                break

            service = rng.uniform(service_min, service_max)
            arrivals.append((current_time, service))

    else:
        for line_no, line in enumerate(sys.stdin, 1):
            stripped = line.strip()

            if not stripped or stripped.startswith("#"):
                continue

            parts = stripped.split()

            if len(parts) != 2:
                error(
                    f"строка {line_no}: ожидались два числа",
                    1
                )

            arrival_time = parse_float(
                parts[0],
                f"строка {line_no}, приход",
                1
            )

            service = parse_float(
                parts[1],
                f"строка {line_no}, обслуживание",
                1
            )

            if arrival_time < 0 or service <= 0:
                error(
                    f"строка {line_no}: значения не должны "
                    f"быть отрицательными",
                    1
                )

            arrivals.append((arrival_time, service))

    stats = simulate(arrivals, cashiers, max_queue, close_time)
    print_report(stats, seed)


if __name__ == "__main__":
    main()


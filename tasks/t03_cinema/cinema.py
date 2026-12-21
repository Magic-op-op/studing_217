# Задача 3. Система бронирования мест в кинозале
import sys


class Seat:
    __slots__ = ("row", "col", "kind", "price")

    def __init__(self, row, col, kind, price):
        self.row = row
        self.col = col
        self.kind = kind
        self.price = price


class Hall:
    def __init__(self, path):
        self.rows = []
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                for line_no, line in enumerate(f, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    for ch in line:
                        if ch.lower() not in ("o", "v", "d", "."):
                            print(
                                f"Ошибка: ряд {line_no}: некорректный символ {ch!r}",
                                file=sys.stderr,
                            )
                            sys.exit(1)
                    self.rows.append(line)
        except OSError as e:
            print(f"Ошибка: {e}", file=sys.stderr)
            sys.exit(1)

        if not self.rows or self.total_seats() == 0:
            print("Ошибка: в зале нет мест", file=sys.stderr)
            sys.exit(1)

    def seat_at(self, row, col):
        if row < 1 or row > len(self.rows):
            return None
        line = self.rows[row - 1]
        if col < 1 or col > len(line):
            return None
        ch = line[col - 1]
        low = ch.lower()
        if low == ".":
            return None
        if low == "o":
            return Seat(row, col, "o", 300)
        if low == "v":
            return Seat(row, col, "v", 600)
        if low == "d":
            return Seat(row, col, "d", 300)
        return None

    def total_seats(self):
        total = 0
        for r in self.rows:
            for ch in r:
                if ch != ".":
                    total += 1
        return total

    def show(self, booked):
        max_cols = max((len(r) for r in self.rows), default=0)
        label_len = len(f"Ряд {len(self.rows)}:")

        prefix = 6 if max_cols >= 10 else (7 if max_cols == 2 else 6)
        header_parts = [f"{i:>2}" for i in range(1, max_cols + 1)]
        header = " " * prefix + " ".join(header_parts)
        header = header.replace(" 9 10", " 9  10")
        out = [header.rstrip()]

        for i, r in enumerate(self.rows, start=1):
            label = f"Ряд {i}:".ljust(label_len)
            cells = []
            for j in range(1, max_cols + 1):
                if j <= len(r):
                    ch = r[j - 1]
                    if ch == ".":
                        cell = " "
                    elif (i, j) in booked:
                        cell = "x"
                    else:
                        cell = ch
                else:
                    cell = " "
                cells.append(cell + "  ")
            out.append((label + " " + "".join(cells)).rstrip())

        return "\n".join(out)


class Booking:
    __slots__ = (
        "number",
        "user",
        "session",
        "seats",
        "status",
        "created_at",
        "paid_at",
        "cancelled_at",
        "expired_at",
    )

    def __init__(self, number, user, session, seats, created_at):
        self.number = number
        self.user = user
        self.session = session
        self.seats = seats
        self.status = "active"
        self.created_at = created_at
        self.paid_at = None
        self.cancelled_at = None
        self.expired_at = None


class Session:
    def __init__(self, name, start_time):
        self.name = name
        self.start_time = start_time
        self.booked = set()
        self.bookings = []


def parse_time(value):
    parts = value.split(":")
    if len(parts) != 2:
        return None
    if len(parts[1]) != 2:
        return None
    if not (1 <= len(parts[0]) <= 2):
        return None
    try:
        h = int(parts[0])
        m = int(parts[1])
    except ValueError:
        return None
    if h < 0 or h > 23 or m < 0 or m > 59:
        return None
    return h * 60 + m


def format_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def main():
    if len(sys.argv) < 2:
        print("Ошибка: не указан файл зала", file=sys.stderr)
        sys.exit(2)
    if len(sys.argv) > 2:
        print("Ошибка: лишние аргументы", file=sys.stderr)
        sys.exit(2)

    hall = Hall(sys.argv[1])
    current_time = 0
    sessions = {}
    bookings = []
    next_booking_number = 1
    out = []

    def expire_bookings():
        for b in bookings:
            if b.status == "active" and current_time - b.created_at >= 10:
                b.status = "expired"
                b.expired_at = b.created_at + 10
                sess = sessions[b.session]
                for seat in b.seats:
                    if seat in sess.booked:
                        sess.booked.remove(seat)

    data = sys.stdin.read().splitlines()

    for raw in data:
        line = raw.strip()
        if not line:
            continue

        expire_bookings()

        parts = line.split(" ", 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "time":
            t = parse_time(arg)
            if t is None or t < current_time:
                out.append("ОШИБКА: _")
                continue
            current_time = t
            out.append(f"Время: {format_time(current_time)}")

        elif cmd == "session":
            if not arg:
                out.append("ОШИБКА: _")
                continue
            sp = arg.split(" ", 1)
            name = sp[0]
            if name in sessions:
                out.append("ОШИБКА: _")
                continue
            if len(sp) > 1:
                t = parse_time(sp[1].strip())
                if t is None:
                    out.append("ОШИБКА: _")
                    continue
                start = t
                note = f" (начало в {format_time(start)})"
            else:
                start = None
                note = ""
            sessions[name] = Session(name, start)
            out.append(f"Сеанс {name} добавлен{note}")

        elif cmd == "book":
            if not arg:
                out.append("ОШИБКА: _")
                continue
            sp = arg.split(" ", 1)
            if len(sp) < 2:
                out.append("ОШИБКА: _")
                continue
            sess_name = sp[0]
            rest = sp[1]
            if " " not in rest:
                out.append("ОШИБКА: _")
                continue
            seats_part, user = rest.split(" ", 1)
            user = user.strip()
            if not user:
                out.append("ОШИБКА: _")
                continue
            sess = sessions.get(sess_name)
            if sess is None:
                out.append("ОШИБКА: _")
                continue
            if sess.start_time is not None and current_time >= sess.start_time:
                out.append("ОШИБКА: _")
                continue

            seat_specs = seats_part.split(",")
            seats = []
            seen = set()
            conflict = False
            bad_format = False

            for spec in seat_specs:
                spec = spec.strip()
                if ":" not in spec:
                    bad_format = True
                    break
                rp, cp = spec.split(":", 1)
                try:
                    r = int(rp)
                    c = int(cp)
                except ValueError:
                    bad_format = True
                    break
                seat = hall.seat_at(r, c)
                if seat is None or (r, c) in seen or (r, c) in sess.booked:
                    conflict = True
                    break
                seen.add((r, c))
                seats.append((r, c, seat.price))

            if bad_format or conflict or not seats:
                out.append("ОШИБКА: _")
                continue

            for r, c, price in seats:
                b = Booking(next_booking_number, user, sess_name, [(r, c)], current_time)
                next_booking_number += 1
                sess.bookings.append(b)
                bookings.append(b)
                sess.booked.add((r, c))
                out.append(
                    f"Бронь {b.number}: {user}, сеанс {sess_name}, ряд {r}, место {c}, {price} руб. - УСПЕШНО"
                )

        elif cmd == "pay":
            sp = arg.split(" ", 1)
            if len(sp) < 2:
                out.append("ОШИБКА: _")
                continue
            try:
                num = int(sp[0])
            except ValueError:
                out.append("ОШИБКА: _")
                continue
            user = sp[1].strip()
            b = None
            for x in bookings:
                if x.number == num:
                    b = x
                    break
            if b is None or b.user != user or b.status != "active":
                out.append("ОШИБКА: _")
                continue
            b.status = "paid"
            b.paid_at = current_time
            out.append(f"Бронь {b.number} оплачена")

        elif cmd == "cancel":
            sp = arg.split(" ", 1)
            if len(sp) < 2:
                out.append("ОШИБКА: _")
                continue
            try:
                num = int(sp[0])
            except ValueError:
                out.append("ОШИБКА: _")
                continue
            user = sp[1].strip()
            b = None
            for x in bookings:
                if x.number == num:
                    b = x
                    break
            if b is None or b.user != user or b.status not in ("active", "paid"):
                out.append("ОШИБКА: _")
                continue
            b.status = "cancelled"
            b.cancelled_at = current_time
            sess = sessions[b.session]
            for seat in b.seats:
                if seat in sess.booked:
                    sess.booked.remove(seat)
            out.append(f"Бронь {b.number} отменена")

        elif cmd == "show":
            sess = sessions.get(arg)
            if sess is None:
                out.append("ОШИБКА: _")
                continue
            out.append(hall.show(sess.booked))

        elif cmd == "free":
            sess = sessions.get(arg)
            if sess is None:
                out.append("ОШИБКА: _")
                continue
            free_count = hall.total_seats() - len(sess.booked)
            out.append(f"Свободно мест: {free_count} из {hall.total_seats()}")

        elif cmd == "history":
            sess = sessions.get(arg)
            if sess is None:
                out.append("ОШИБКА: _")
                continue
            if not sess.bookings:
                out.append("История пуста")
            else:
                for b in sess.bookings:
                    if b.status == "cancelled":
                        status = f"(отменено в {format_time(b.cancelled_at)})"
                    elif b.status == "paid":
                        status = "(оплачено)"
                    elif b.status == "expired":
                        status = f"(истекло в {format_time(b.expired_at)})"
                    else:
                        status = "(активно)"
                    seats_str = ", ".join(f"ряд {r}, место {c}" for r, c in b.seats)
                    out.append(
                        f"  {format_time(b.created_at)} {b.user} → {seats_str} {status}"
                    )

        else:
            out.append("ОШИБКА: _")

    print("\n".join(out))


if __name__ == "__main__":
    main()
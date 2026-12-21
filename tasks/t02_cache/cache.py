import sys
import time


def format_number(n):
    return f"{n:,}".replace(",", " ")


class CatalogTable:
    def __init__(self, size=4096):
        self.size = max(2, size)
        self.keys = [None] * self.size
        self.values = [None] * self.size
        self.count = 0

    def _hash(self, key):
        return hash(key) % self.size

    def _resize(self):
        old_keys = self.keys
        old_values = self.values
        self.size *= 2
        self.keys = [None] * self.size
        self.values = [None] * self.size
        self.count = 0
        for i in range(len(old_keys)):
            if old_keys[i] is not None:
                self.put(old_keys[i], old_values[i])

    def put(self, key, value):
        if (self.count + 1) * 2 > self.size:
            self._resize()
        idx = self._hash(key)
        while self.keys[idx] is not None:
            if self.keys[idx] == key:
                self.values[idx] = value
                return
            idx = (idx + 1) % self.size
        self.keys[idx] = key
        self.values[idx] = value
        self.count += 1

    def get(self, key):
        idx = self._hash(key)
        while self.keys[idx] is not None:
            if self.keys[idx] == key:
                return self.values[idx]
            idx = (idx + 1) % self.size
        return None


class Catalog:
    def __init__(self, path, delay=0.0):
        self.delay = delay
        pairs = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.rstrip("\n")
                    if not line.strip():
                        continue
                    if ";" not in line:
                        continue
                    sku, name = line.split(";", 1)
                    sku = sku.strip()
                    name = name.strip()
                    if sku:
                        pairs.append((sku, name))
        except OSError as e:
            print(f"Ошибка: {e}", file=sys.stderr)
            sys.exit(1)

        self.table = CatalogTable(max(4096, len(pairs) * 2))
        for sku, name in pairs:
            self.table.put(sku, name)

    def get(self, sku):
        if self.delay > 0:
            time.sleep(self.delay)
        return self.table.get(sku)


class Node:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key=None, value=None):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LRUCache:
    def __init__(self, capacity, table_size=None):
        self.capacity = capacity
        self.small = capacity <= 64
        if self.small:
            self.items = []
        else:
            if table_size is None:
                table_size = max(2048, capacity * 4)
            self.table_size = max(2, table_size)
            self.keys = [None] * self.table_size
            self.nodes = [None] * self.table_size
            self.deleted = [False] * self.table_size
            self.deleted_count = 0
            self.size = 0
            self.head = Node()
            self.tail = Node()
            self.head.next = self.tail
            self.tail.prev = self.head

    def _hash(self, key):
        return hash(key) % self.table_size

    def _find_slot(self, key):
        idx = self._hash(key)
        first_deleted = None
        for _ in range(self.table_size):
            k = self.keys[idx]
            if k is None:
                if not self.deleted[idx]:
                    return idx, False, first_deleted
                if first_deleted is None:
                    first_deleted = idx
            elif k == key and self.nodes[idx] is not None:
                return idx, True, first_deleted
            idx = (idx + 1) % self.table_size
        return first_deleted if first_deleted is not None else -1, False, first_deleted

    def _rehash(self):
        old_keys = self.keys
        old_nodes = self.nodes
        self.keys = [None] * self.table_size
        self.nodes = [None] * self.table_size
        self.deleted = [False] * self.table_size
        self.deleted_count = 0
        for i in range(len(old_keys)):
            k = old_keys[i]
            n = old_nodes[i]
            if k is not None and n is not None:
                idx, _, _ = self._find_slot(k)
                self.keys[idx] = k
                self.nodes[idx] = n

    def _remove_node(self, node):
        if node is None or node.prev is None or node.next is None:
            return
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None

    def _add_to_front(self, node):
        node.prev = self.head
        node.next = self.head.next
        self.head.next.prev = node
        self.head.next = node

    def get(self, key):
        if self.small:
            for i in range(len(self.items)):
                if self.items[i][0] == key:
                    val = self.items[i][1]
                    del self.items[i]
                    self.items.insert(0, (key, val))
                    return val
            return None

        idx, found, _ = self._find_slot(key)
        if not found:
            return None
        node = self.nodes[idx]
        if node is None:
            return None
        self._remove_node(node)
        self._add_to_front(node)
        return node.value

    def put(self, key, value):
        if self.small:
            for i in range(len(self.items)):
                if self.items[i][0] == key:
                    del self.items[i]
                    self.items.insert(0, (key, value))
                    return
            if len(self.items) >= self.capacity:
                self.items.pop()
            if self.capacity > 0:
                self.items.insert(0, (key, value))
            return

        idx, found, first_deleted = self._find_slot(key)
        if found:
            node = self.nodes[idx]
            node.value = value
            self._remove_node(node)
            self._add_to_front(node)
            return

        if self.capacity == 0:
            return

        if self.size >= self.capacity:
            oldest = self.tail.prev
            old_idx, old_found, _ = self._find_slot(oldest.key)
            self._remove_node(oldest)
            if old_found:
                self.keys[old_idx] = None
                self.nodes[old_idx] = None
                self.deleted[old_idx] = True
                self.deleted_count += 1
            self.size -= 1
            if self.deleted_count * 2 >= self.table_size:
                self._rehash()
                idx, found, first_deleted = self._find_slot(key)

        if idx == -1:
            return
        if self.keys[idx] is None and self.deleted[idx]:
            self.deleted[idx] = False
            self.deleted_count -= 1
        node = Node(key, value)
        self.keys[idx] = key
        self.nodes[idx] = node
        self._add_to_front(node)
        self.size += 1

    def delete(self, key):
        if self.small:
            for i in range(len(self.items)):
                if self.items[i][0] == key:
                    del self.items[i]
                    return True
            return False

        idx, found, _ = self._find_slot(key)
        if not found:
            return False
        node = self.nodes[idx]
        if node is None:
            return False
        self._remove_node(node)
        self.keys[idx] = None
        self.nodes[idx] = None
        self.deleted[idx] = True
        self.deleted_count += 1
        self.size -= 1
        if self.deleted_count * 2 >= self.table_size:
            self._rehash()
        return True

    def items_fresh_to_old(self):
        if self.small:
            return [k for k, _ in self.items]

        result = []
        node = self.head.next
        while node is not self.tail:
            result.append(node.key)
            node = node.next
        return result


def parse_args(argv):
    if len(argv) < 2:
        print("Ошибка: не указан файл каталога", file=sys.stderr)
        sys.exit(2)

    path = None
    capacity = 1000
    delay = 0.0

    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg == "--size":
            i += 1
            if i >= len(argv):
                print("Ошибка: не указано значение --size", file=sys.stderr)
                sys.exit(2)
            try:
                capacity = int(argv[i])
            except ValueError:
                print(f"Ошибка: некорректное значение --size: {argv[i]}", file=sys.stderr)
                sys.exit(2)
        elif arg == "--delay":
            i += 1
            if i >= len(argv):
                print("Ошибка: не указано значение --delay", file=sys.stderr)
                sys.exit(2)
            try:
                delay = float(argv[i])
            except ValueError:
                print(f"Ошибка: некорректное значение --delay: {argv[i]}", file=sys.stderr)
                sys.exit(2)
        elif arg.startswith("--size="):
            val = arg.split("=", 1)[1]
            try:
                capacity = int(val)
            except ValueError:
                print(f"Ошибка: некорректное значение --size: {val}", file=sys.stderr)
                sys.exit(2)
        elif arg.startswith("--delay="):
            val = arg.split("=", 1)[1]
            try:
                delay = float(val)
            except ValueError:
                print(f"Ошибка: некорректное значение --delay: {val}", file=sys.stderr)
                sys.exit(2)
        elif arg.startswith("--"):
            print(f"Ошибка: неизвестный параметр {arg}", file=sys.stderr)
            sys.exit(2)
        elif path is None:
            path = arg
        else:
            print("Ошибка: лишний аргумент", file=sys.stderr)
            sys.exit(2)
        i += 1

    if path is None:
        print("Ошибка: не указан файл каталога", file=sys.stderr)
        sys.exit(2)
    if capacity <= 0:
        print("Ошибка: --size должен быть > 0", file=sys.stderr)
        sys.exit(2)
    if delay < 0:
        print("Ошибка: --delay должен быть >= 0", file=sys.stderr)
        sys.exit(2)

    return path, capacity, delay


def main():
    path, capacity, delay = parse_args(sys.argv)
    catalog = Catalog(path, delay)
    cache = LRUCache(capacity)

    out = []
    data = sys.stdin.read().splitlines()

    for line in data:
        line = line.strip()
        if not line:
            continue

        parts = line.split(" ", 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "get":
            if not arg:
                out.append("Ошибка: пустой артикул")
                continue
            val = cache.get(arg)
            if val is not None:
                out.append(f'{arg}: "{val}"')
                continue
            val = catalog.get(arg)
            if val is None:
                out.append(f"{arg}: [товар не найден]")
            else:
                if capacity > 0:
                    cache.put(arg, val)
                out.append(f'{arg}: "{val}"')

        elif cmd == "put":
            if ";" not in arg:
                out.append("Ошибка: put без значения")
                continue
            sku, val = arg.split(";", 1)
            sku = sku.strip()
            val = val.strip()
            if not sku:
                out.append("Ошибка: пустой артикул")
                continue
            if not val:
                out.append("Ошибка: пустое значение")
                continue
            if capacity > 0:
                cache.put(sku, val)
            out.append(f"{sku}: сохранено")

        elif cmd == "del":
            if not arg:
                out.append("Ошибка: пустой артикул")
                continue
            cache.delete(arg)
            out.append(f"{arg}: удалено")

        elif cmd == "list":
            keys = cache.items_fresh_to_old()
            if not keys:
                out.append(f"Список (0 из {format_number(capacity)}): пусто")
            else:
                out.append(
                    f"Список ({format_number(len(keys))} из {format_number(capacity)}): "
                    + ", ".join(keys)
                )

        else:
            out.append(f"ОШИБКА: неизвестная команда {cmd}")

    sys.stdout.write("\n".join(out))
    if out:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
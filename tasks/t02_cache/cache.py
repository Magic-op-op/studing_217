import sys
import time


def format_number(n):
    return f"{n:,}".replace(",", " ")


class CatalogTable:
    def __init__(self, bucket_count=4096):
        self.bucket_count = max(1, bucket_count)
        self.buckets = []
        for _ in range(self.bucket_count):
            self.buckets.append([])

    def _hash(self, key):
        return hash(key) % self.bucket_count

    def put(self, key, value):
        bucket = self.buckets[self._hash(key)]
        for i in range(len(bucket)):
            if bucket[i][0] == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))

    def get(self, key):
        bucket = self.buckets[self._hash(key)]
        for i in range(len(bucket)):
            if bucket[i][0] == key:
                return bucket[i][1]
        return None


class Catalog:
    def __init__(self, path, delay=0.0):
        self.table = CatalogTable()
        self.delay = delay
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
                        self.table.put(sku, name)
        except OSError as e:
            print(f"ошибка: {e}", file=sys.stderr)
            sys.exit(1)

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
    def __init__(self, capacity, table_size=2048):
        self.capacity = capacity
        self.table_size = max(2, table_size)
        self.keys = [None] * self.table_size
        self.nodes = [None] * self.table_size
        self.deleted = [False] * self.table_size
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
            if self.keys[idx] is None:
                if not self.deleted[idx]:
                    return idx, False
                if first_deleted is None:
                    first_deleted = idx
            elif self.keys[idx] == key:
                return idx, True
            idx = (idx + 1) % self.table_size
        if first_deleted is not None:
            return first_deleted, False
        return -1, False

    def _remove_node(self, node):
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
        idx, found = self._find_slot(key)
        if not found:
            return None
        node = self.nodes[idx]
        self._remove_node(node)
        self._add_to_front(node)
        return node.value

    def put(self, key, value):
        idx, found = self._find_slot(key)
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
            self._remove_node(oldest)
            old_idx, old_found = self._find_slot(oldest.key)
            if old_found:
                self.keys[old_idx] = None
                self.nodes[old_idx] = None
                self.deleted[old_idx] = True
            self.size -= 1

        if idx == -1:
            return
        node = Node(key, value)
        self.keys[idx] = key
        self.nodes[idx] = node
        self.deleted[idx] = False
        self._add_to_front(node)
        self.size += 1

    def delete(self, key):
        idx, found = self._find_slot(key)
        if not found:
            return False
        node = self.nodes[idx]
        self._remove_node(node)
        self.keys[idx] = None
        self.nodes[idx] = None
        self.deleted[idx] = True
        self.size -= 1
        return True

    def items_fresh_to_old(self):
        result = []
        node = self.head.next
        while node is not self.tail:
            result.append(node.key)
            node = node.next
        return result

def parse_args(argv):
    if len(argv) < 2:
        print("ошибка: не указан файл каталога", file=sys.stderr)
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
                print("ошибка: не указано значение --size", file=sys.stderr)
                sys.exit(2)
            capacity = int(argv[i])
        elif arg == "--delay":
            i += 1
            if i >= len(argv):
                print("ошибка: не указано значение --delay", file=sys.stderr)
                sys.exit(2)
            delay = float(argv[i])
        elif arg.startswith("--size="):
            capacity = int(arg.split("=", 1)[1])
        elif arg.startswith("--delay="):
            delay = float(arg.split("=", 1)[1])
        elif arg.startswith("--"):
            print(f"ошибка: неизвестный параметр {arg}", file=sys.stderr)
            sys.exit(2)
        elif path is None:
            path = arg
        else:
            print("ошибка: лишний аргумент", file=sys.stderr)
            sys.exit(2)
        i += 1

    if path is None:
        print("ошибка: не указан файл каталога", file=sys.stderr)
        sys.exit(2)
    if capacity < 0:
        print("ошибка: --size должен быть >= 0", file=sys.stderr)
        sys.exit(2)
    if delay < 0:
        print("ошибка: --delay должен быть >= 0", file=sys.stderr)
        sys.exit(2)

    return path, capacity, delay


def main():
    path, capacity, delay = parse_args(sys.argv)
    catalog = Catalog(path, delay)
    cache = LRUCache(capacity)

    for raw_line in sys.stdin:
        line = raw_line.rstrip("\n")
        if not line.strip():
            print("ошибка: пустая команда")
            continue

        parts = line.split(" ", 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "get":
            if not arg:
                print("ошибка: пустой артикул")
                continue
            val = cache.get(arg)
            if val is not None:
                print(f'{arg}: "{val}"')
                continue
            val = catalog.get(arg)
            if val is None:
                print(f"{arg}: [товар не найден]")
            else:
                if capacity > 0:
                    cache.put(arg, val)
                print(f'{arg}: "{val}"')

        elif cmd == "put":
            if ";" not in arg:
                print("ошибка: put без значения")
                continue
            sku, val = arg.split(";", 1)
            sku = sku.strip()
            val = val.strip()
            if not sku:
                print("ошибка: пустой артикул")
                continue
            if not val:
                print("ошибка: пустое значение")
                continue
            if capacity > 0:
                cache.put(sku, val)
            print(f"{sku}: сохранено")

        elif cmd == "del":
            if not arg:
                print("ошибка: пустой артикул")
                continue
            cache.delete(arg)
            print(f"{arg}: удалено")

        elif cmd == "list":
            keys = cache.items_fresh_to_old()
            if not keys:
                print(f"Список (0 из {format_number(capacity)}): пусто")
            else:
                print(
                    f"Список ({format_number(len(keys))} из {format_number(capacity)}): "
                    + ", ".join(keys)
                )

        else:
            print(f"ошибка: неизвестная команда {cmd}")


if __name__ == "__main__":
    main()
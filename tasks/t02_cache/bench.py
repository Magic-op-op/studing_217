import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from cache import LRUCache


def run_bench():
    for n in (10, 1000, 100000):
        cache = LRUCache(n)
        start = time.perf_counter()
        for i in range(n):
            cache.put(f"SKU-{i}", f"Товар {i}")
        for i in range(n):
            cache.get(f"SKU-{i}")
        elapsed = time.perf_counter() - start
        print(f"{n}: {elapsed:.4f} сек")


if __name__ == "__main__":
    run_bench()
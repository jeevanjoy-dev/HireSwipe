import os
import psutil

process = psutil.Process(os.getpid())


def log_memory_usage(stage: str):
    memory_mb = process.memory_info().rss / (1024 * 1024)

    print(
        f"[RAM USAGE] {stage}: "
        f"{memory_mb:.2f} MB",
        flush=True
    )
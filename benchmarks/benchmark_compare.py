import platform
import time
import tracemalloc

from ruledelta import compare

print(platform.platform(), platform.processor(), platform.python_version())
for n in (10000, 100000):
    for details in (False, True):
        tracemalloc.start()
        start = time.perf_counter()
        report = compare(
            data=({"score": i % 1000, "group": i % 4} for i in range(n)),
            old_rule=lambda r: r["score"] >= 700,
            new_rule=lambda r: r["score"] >= 750,
            group_by="group",
            include_details=details,
        )
        print(
            n,
            details,
            report.summary.changed,
            round(time.perf_counter() - start, 3),
            tracemalloc.get_traced_memory()[1],
            flush=True,
        )
        tracemalloc.stop()
        del report

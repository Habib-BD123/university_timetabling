"""
خوارزميات البحث.
الحالة = الجلسات المجدولة (schedule) + الموارد المحجوزة (busy).
الانتقال = إضافة جلسة واحدة بخيار لا يتعارض مع busy. الهدف = جدولة كل الجلسات.
"""
import time
import tracemalloc


class Timeout(Exception):
    pass


def backtracking(domains, order, deadline, stats, mrv=False):
    """DFS مع التراجع: نسخة واحدة من الحالة، نضيف إليها ثم نلغي الإضافة عند الفشل."""
    schedule, busy = {}, set()

    def valid(s):
        return [o for o in domains[s] if busy.isdisjoint(o[3])]

    def search(left):
        if not left:
            return True
        if time.perf_counter() > deadline:
            raise Timeout
        if mrv:   # اختر الجلسة صاحبة أقل عدد من الخيارات المتبقية
            session, choices = min(((s, valid(s)) for s in left), key=lambda p: len(p[1]))
        else:     # خذ الجلسات بترتيب ثابت
            session, choices = left[0], valid(left[0])
        if not choices:
            stats["dead_ends"] += 1
        rest = [s for s in left if s != session]
        for day, start, room, keys in choices:
            schedule[session] = (day, start, room)
            busy.update(keys)
            stats["states"] += 1
            if search(rest):
                return True
            del schedule[session]            # التراجع
            busy.difference_update(keys)
        return False

    return schedule if search(order) else None


def backtracking_mrv(domains, order, deadline, stats):
    return backtracking(domains, order, deadline, stats, mrv=True)


def dfs_copy(domains, order, deadline, stats):
    """DFS عادي بمكدس: ننسخ الحالة كاملة لكل ابن (للمقارنة فقط)."""
    stack = [({}, set())]
    while stack:
        if time.perf_counter() > deadline:
            raise Timeout
        schedule, busy = stack.pop()
        if len(schedule) == len(order):
            return schedule
        session = order[len(schedule)]
        children = [({**schedule, session: (day, start, room)}, busy | keys)
                    for day, start, room, keys in domains[session] if busy.isdisjoint(keys)]
        stats["states"] += len(children)
        if not children:
            stats["dead_ends"] += 1
        stack.extend(reversed(children))
    return None


ALGORITHMS = {"DFS بالنسخ": dfs_copy, "Backtracking": backtracking, "Backtracking+MRV": backtracking_mrv}


def solve(domains, algorithm, limit=10):
    """تشغيل خوارزمية مع قياس الزمن والذاكرة وعدد الحالات."""
    order = sorted(domains, key=lambda s: len(domains[s]))  # الأكثر تقييداً أولاً
    stats = {"states": 0, "dead_ends": 0}
    schedule = None
    tracemalloc.start()
    begin = time.perf_counter()
    try:
        schedule = ALGORITHMS[algorithm](domains, order, begin + limit, stats)
        stats["result"] = "حل" if schedule is not None else "مستحيل"
    except Timeout:
        stats["result"] = "انتهت المهلة"
    stats["ms"] = (time.perf_counter() - begin) * 1000
    stats["kb"] = tracemalloc.get_traced_memory()[1] / 1024
    tracemalloc.stop()
    return schedule, stats

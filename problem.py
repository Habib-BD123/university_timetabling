"""نمذجة المسألة: قراءة البيانات، بناء الجلسات، القيود الصلبة، وتدقيق الجدول."""
from dataclasses import dataclass
from itertools import combinations

DAYS = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس"]


@dataclass(frozen=True)
class Session:
    name: str       # اسم المقرر ونوع الجلسة
    batch: str      # الدفعة، مثل 4-AI
    teacher: str
    hours: int      # 2 أو 3 ساعات متواصلة
    place: str      # "amphitheaters" أو "labs"
    groups: tuple   # فئات الطلاب الحاضرة


def parse_hours(text):
    """ "8:30-11:30, 13:30-16:30" تصبح {8, 9, 10, 13, 14, 15}: كل رقم يمثل ساعة تبدأ عند :30 """
    slots = set()
    for part in text.split(","):
        (start, m1), (end, m2) = (t.strip().split(":") for t in part.split("-"))
        if m1 != "30" or m2 != "30" or not 8 <= int(start) < int(end) <= 17:
            raise ValueError(f"وقت غير صالح: {text}")
        slots.update(range(int(start), int(end)))
    return slots


def parse_table(table):
    return {name: {DAYS.index(d): parse_hours(t) for d, t in week.items()}
            for name, week in table.items()}


def load_case(data, case):
    """تجهيز حالة اختبار: تصفية المقررات، تطبيق التعديلات، ثم توليد الجلسات."""
    change = case.get("change", {})   # أوقات جديدة لبعض المدرسين أو القاعات

    def resources(kind):
        keep = case.get(kind, data[kind])
        return parse_table({n: change.get(n, data[kind][n]) for n in keep})

    rooms = {"amphitheaters": resources("amphitheaters"), "labs": resources("labs")}
    teachers = parse_table({**data["teachers"], **{n: w for n, w in change.items() if n in data["teachers"]}})

    courses = [c for c in data["courses"]
               if c["year"] in case.get("years", [4, 5]) and c["spec"] in case.get("specs", ["AI", "SE", "NET"])]

    groups = {}  # عدد الفئات في كل دفعة
    for c in courses:
        if c["lecture"] not in (2, 3) or c["lab"] not in (2, 3) or c["sections"] < 1:
            raise ValueError(f"بيانات خاطئة في المقرر {c['name']}")
        for t in [c["doctor"], *c["engineers"]]:
            if t not in teachers:
                raise ValueError(f"مدرس غير معرف: {t}")
        batch = f"{c['year']}-{c['spec']}"
        groups[batch] = max(groups.get(batch, 0), c["sections"])

    sessions = []
    for c in courses:
        batch = f"{c['year']}-{c['spec']}"
        everyone = tuple(range(1, groups[batch] + 1))  # النظري يحجز كل الفئات
        sessions.append(Session(f"{c['name']} (نظري)", batch, c["doctor"], c["lecture"], "amphitheaters", everyone))
        for i in range(1, c["sections"] + 1):
            engineer = c["engineers"][(i - 1) % len(c["engineers"])]
            sessions.append(Session(f"{c['name']} (عملي - فئة {i})", batch, engineer, c["lab"], "labs", (i,)))
    return sessions, rooms, teachers


def build_domains(sessions, rooms, teachers):
    """
    لكل جلسة: كل (يوم، ساعة بدء، قاعة) تحقق القيود الثابتة 4 و5 و6.
    مع كل خيار مجموعة keys هي ما سيتم حجزه، وبها تُفحص القيود 1 و2 و3 دفعة واحدة.
    """
    domains = {}
    for s in sessions:
        domains[s] = []
        for day in range(len(DAYS)):
            for start in range(8, 18 - s.hours):
                need = set(range(start, start + s.hours))
                if not need <= teachers[s.teacher].get(day, set()):      # قيد 5
                    continue
                for room, free in rooms[s.place].items():                # قيد 4
                    if need <= free.get(day, set()):                     # قيد 6
                        used = [room, s.teacher] + [f"{s.batch}/{g}" for g in s.groups]
                        keys = frozenset((x, day, h) for x in used for h in need)
                        domains[s].append((day, start, room, keys))
    return domains


def verify(schedule, sessions, rooms, teachers):
    """تدقيق مستقل عن خوارزمية البحث: يعيد قائمة المخالفات (فارغة = الجدول صحيح)."""
    errors = [f"غير مجدولة: {s.name}" for s in sessions if s not in schedule]
    for s, (day, start, room) in schedule.items():
        need = set(range(start, start + s.hours))
        if room not in rooms[s.place]:
            errors.append(f"قيد 4: {s.name}")
        elif not need <= rooms[s.place][room].get(day, set()):
            errors.append(f"قيد 6: {s.name}")
        if not need <= teachers[s.teacher].get(day, set()):
            errors.append(f"قيد 5: {s.name}")
    for (a, (d1, t1, r1)), (b, (d2, t2, r2)) in combinations(schedule.items(), 2):
        if d1 == d2 and t1 < t2 + b.hours and t2 < t1 + a.hours:  # تداخل زمني
            if a.batch == b.batch and set(a.groups) & set(b.groups):
                errors.append(f"قيد 1: {a.name} / {b.name}")
            if a.teacher == b.teacher:
                errors.append(f"قيد 2: {a.name} / {b.name}")
            if r1 == r2:
                errors.append(f"قيد 3: {a.name} / {b.name}")
    return errors

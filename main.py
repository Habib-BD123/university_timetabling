"""تشغيل حالات الاختبار، طباعة مقارنة الأداء، وتصدير الجداول إلى HTML."""
import json
from pathlib import Path

from problem import DAYS, build_domains, load_case, verify
from solver import ALGORITHMS, solve

STYLE = """body{font-family:Tahoma;margin:24px} table{border-collapse:collapse;width:100%}
th,td{border:1px solid #ccc;padding:6px 10px;text-align:right} th{background:#eef}"""

ALGO_LABELS = {"DFS بالنسخ": "DFS-Copy", "Backtracking": "Backtracking", "Backtracking+MRV": "BT+MRV"}
RESULT_LABELS = {"حل": "Solved", "مستحيل": "Impossible", "انتهت المهلة": "Timeout"}


def export_html(schedule, title, path):
    """جدول لكل دفعة، مرتب حسب اليوم ثم الساعة."""
    html = f"<html dir='rtl'><meta charset='utf-8'><style>{STYLE}</style><h1>{title}</h1>"
    for batch in sorted({s.batch for s in schedule}):
        html += f"<h2>الدفعة {batch}</h2><table><tr>"
        html += "".join(f"<th>{h}</th>" for h in ["اليوم", "الوقت", "المقرر", "المدرس", "المكان"]) + "</tr>"
        rows = [(slot, s) for s, slot in schedule.items() if s.batch == batch]
        for (day, start, room), s in sorted(rows, key=lambda r: r[0]):
            cells = [DAYS[day], f"{start}:30 - {start + s.hours}:30", s.name, s.teacher, room]
            html += "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
        html += "</table>"
    path.write_text(html, encoding="utf-8")


def main():
    here = Path(__file__).parent
    data = json.loads((here / "data.json").read_text(encoding="utf-8"))
    out = here / "outputs"
    out.mkdir(exist_ok=True)

    print(f"{'Case':<6}{'Sessions':<10}{'Algorithm':<16}{'Time(ms)':>10}{'Memory(KB)':>12}{'States':>8}{'DeadEnds':>10}  Result")
    for number, case in enumerate(data["cases"], 1):
        sessions, rooms, teachers = load_case(data, case)
        domains = build_domains(sessions, rooms, teachers)
        best = None
        for algorithm in ALGORITHMS:
            schedule, st = solve(domains, algorithm)
            if schedule is not None:
                errors = verify(schedule, sessions, rooms, teachers)
                assert not errors, errors[:3]
                best = schedule
            print(f"{number:<6}{len(sessions):<10}{ALGO_LABELS[algorithm]:<16}{st['ms']:>10.1f}{st['kb']:>12.1f}"
                  f"{st['states']:>8}{st['dead_ends']:>10}  {RESULT_LABELS[st['result']]}")
        if best is not None:
            export_html(best, case["title"], out / f"case{number}.html")
    print("\nالجداول في المجلد outputs (افتحها بالمتصفح)")


if __name__ == "__main__":
    main()

"""
visualizer.py — المهندس الخامس
عرض الجدول الناتج بشكل منظم في الطرفية (حسب الدفعة/الاختصاص أو حسب المدرس)،
وتصديره كصفحة HTML احترافية (RTL)، بالإضافة إلى عرض جدول تحليل ومقارنة الأداء.
"""

from __future__ import annotations
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

from models import (
    Assignment,
    DAYS,
    SessionType,
    Specialization,
    TimetableProblem,
    format_time_range,
)
from search_algorithms import SearchResult


def print_schedule_by_batch(
    problem: TimetableProblem,
    assignments: Dict[str, Assignment],
    filter_year: int | None = None,
    filter_spec: Specialization | None = None,
) -> None:
    """عرض الجدول الأسبوعي منظماً حسب السنة والاختصاص ومرتباً زمنياً."""
    grouped: Dict[Tuple[int, Specialization], List[Tuple[int, int, str, Assignment]]] = defaultdict(list)

    for sid, asgn in assignments.items():
        session = problem.sessions[sid]
        if filter_year is not None and session.year != filter_year:
            continue
        if filter_spec is not None and session.specialization != filter_spec:
            continue
        grouped[(session.year, session.specialization)].append(
            (asgn.day, asgn.start_slot, sid, asgn)
        )

    for (year, spec), items in sorted(grouped.items(), key=lambda x: (x[0][0], x[0][1].name)):
        items.sort(key=lambda x: (x[0], x[1], x[2]))
        print("\n" + "=" * 95)
        print(f"  جدول الدوام الأسبوعي | السنة {year} — اختصاص: {spec.value}")
        print("=" * 95)
        header = f"{'اليوم':<10} | {'الوقت':<15} | {'المقرر والنوع':<34} | {'الكادر التدريسي':<14} | {'المكان'}"
        print(header)
        print("-" * 95)
        for day, start_slot, sid, asgn in items:
            s = problem.sessions[sid]
            inst = problem.instructors[s.instructor_id].name
            room = problem.rooms[asgn.room_id].name
            time_str = format_time_range(start_slot, s.duration)
            print(
                f"{DAYS[day]:<10} | {time_str:<15} | {s.display_label():<34} | {inst:<14} | {room}"
            )


def print_benchmark_summary(
    results: List[Tuple[SearchResult, bool]]
) -> None:
    """طباعة جدول مقارنة الأداء (الزمن، الذاكرة، الحالات المولدة، التراجعات، وحالة التدقيق)."""
    print("\n" + "=" * 122)
    print("  تقرير تحليل ومقارنة أداء خوارزميات البحث عبر حالات الاختبار المتدرجة")
    print("=" * 122)
    print(
        f"{'حالة الاختبار':<36} | {'الخوارزمية':<25} | {'النتيجة':<10} | "
        f"{'الزمن (ms)':>10} | {'الذاكرة (KB)':>12} | {'حالات مولدة':>11} | {'تراجعات':>8}"
    )
    print("-" * 122)
    for res, audit_ok in results:
        if res.timed_out:
            status = "انتهت المهلة"
        elif res.solved:
            status = "صالح ✓" if audit_ok else "خطأ تدقيق!"
        else:
            status = "مستحيل ✓"
        print(
            f"{res.problem_name:<36} | {res.algorithm_name:<25} | {status:<10} | "
            f"{res.execution_time_ms:>10.2f} | {res.peak_memory_kb:>12.2f} | "
            f"{res.states_generated:>11d} | {res.backtracks:>8d}"
        )
    print("=" * 122)


def export_schedule_to_html(
    problem: TimetableProblem,
    assignments: Dict[str, Assignment],
    filepath: str | Path,
) -> None:
    """تصدير الجدول الكامل إلى ملف HTML أنيق ومنسق من اليمين إلى اليسار للعرض والمناقشة."""
    grouped: Dict[Tuple[int, Specialization], List[Tuple[int, int, str, Assignment]]] = defaultdict(list)
    for sid, asgn in assignments.items():
        s = problem.sessions[sid]
        grouped[(s.year, s.specialization)].append((asgn.day, asgn.start_slot, sid, asgn))

    sections_html: List[str] = []
    for (year, spec), items in sorted(grouped.items(), key=lambda x: (x[0][0], x[0][1].name)):
        items.sort(key=lambda x: (x[0], x[1], x[2]))
        rows = []
        for day, start_slot, sid, asgn in items:
            s = problem.sessions[sid]
            inst = problem.instructors[s.instructor_id].name
            room = problem.rooms[asgn.room_id].name
            badge_cls = "lec" if s.session_type == SessionType.LECTURE else "prac"
            rows.append(
                f"<tr>"
                f"<td><strong>{DAYS[day]}</strong></td>"
                f"<td>{format_time_range(start_slot, s.duration)}</td>"
                f"<td><span class='badge {badge_cls}'>{s.display_label()}</span></td>"
                f"<td>{inst}</td>"
                f"<td>{room}</td>"
                f"</tr>"
            )
        sections_html.append(
            f"<section>"
            f"<h2>السنة {year} — {spec.value} ({len(items)} جلسة)</h2>"
            f"<table><thead><tr><th>اليوم</th><th>الوقت</th><th>المقرر والنوع</th>"
            f"<th>الكادر التدريسي</th><th>القاعة / المخبر</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></section>"
        )

    html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<title>{problem.name} — جدول الدوام الجامعي</title>
<style>
  body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background: #f4f6f9; color: #1f2937; margin: 24px; }}
  h1 {{ text-align: center; color: #0f172a; margin-bottom: 6px; }}
  p.sub {{ text-align: center; color: #475569; margin-bottom: 28px; }}
  section {{ background: #fff; border-radius: 10px; padding: 18px; margin-bottom: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }}
  h2 {{ color: #1e40af; border-right: 4px solid #2563eb; padding-right: 10px; margin-top: 0; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 9px 12px; text-align: right; }}
  th {{ background: #f1f5f9; color: #334155; }}
  .badge {{ padding: 3px 8px; border-radius: 6px; font-weight: 600; display: inline-block; }}
  .lec {{ background: #dbeafe; color: #1d4ed8; }}
  .prac {{ background: #dcfce7; color: #15803d; }}
</style>
</head>
<body>
  <h1>جامعة دمشق — كلية الهندسة المعلوماتية</h1>
  <p class="sub">{problem.name} | إجمالي الجلسات المجدولة: {len(assignments)} جلسة (محقق لجميع القيود الصلبة)</p>
  {''.join(sections_html)}
</body>
</html>"""

    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    Path(filepath).write_text(html, encoding="utf-8")
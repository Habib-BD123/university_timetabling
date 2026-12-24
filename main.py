"""
main.py — نقطة التشغيل والتكامل بين وحدات المهندسين الخمسة
"""

from pathlib import Path
from typing import List, Tuple

from constraints import audit_schedule
from search_algorithms import BacktrackingDFSSolver, SearchResult, StandardDFSSolver
from test_cases import (
    get_graduated_test_cases,
    load_problem_from_json,
    save_problem_to_json,
)
from visualizer import (
    export_schedule_to_html,
    print_benchmark_summary,
    print_schedule_by_batch,
)


def main() -> None:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    test_cases = get_graduated_test_cases()

    # 1. التحقق من آلية إدخال البيانات عبر JSON (تصدير الحالة الكاملة ثم إعادة تحميلها)
    json_path = output_dir / "full_problem_y4_y5.json"
    save_problem_to_json(test_cases[2], json_path)
    reloaded_full_case = load_problem_from_json(json_path)
    assert len(reloaded_full_case.sessions) == len(test_cases[2].sessions)
    print(f"[✓] تم حفظ وإعادة تحميل معطيات المسألة الكاملة بنجاح عبر: {json_path}")

    # 2. تهيئة الخوارزميات للمقارنة
    solvers = [
        StandardDFSSolver(timeout_sec=5.0),
        BacktrackingDFSSolver(use_mrv=False, timeout_sec=10.0),
        BacktrackingDFSSolver(use_mrv=True, timeout_sec=10.0),
    ]

    benchmark_rows: List[Tuple[SearchResult, bool]] = []
    full_solution_assignments = None

    # 3. تشغيل الخوارزميات على جميع حالات الاختبار المتدرجة الخمس
    for case in test_cases:
        for solver in solvers:
            result = solver.solve(case)
            audit_ok = True
            if result.solved and result.assignments is not None:
                audit_ok, errors = audit_schedule(case, result.assignments)
                if not audit_ok:
                    print(f"[!] خطأ تدقيق في {case.name}: {errors[:3]}")
                # حفظ حل الحالة الكاملة (السنتين 4 و 5) لعرضه وتصديره
                if case.name.startswith("3.") and "MRV" in result.algorithm_name:
                    full_solution_assignments = result.assignments
            benchmark_rows.append((result, audit_ok))

    # 4. عرض جدول المقارنة والتحليل للأداء
    print_benchmark_summary(benchmark_rows)

    # 5. عرض الجدول الكامل الناتج للسنتين الرابعة والخامسة وتصديره كملف HTML
    if full_solution_assignments is not None:
        html_path = output_dir / "timetable_y4_y5.html"
        export_schedule_to_html(test_cases[2], full_solution_assignments, html_path)
        print(f"\n[✓] تم تصدير الجدول البصري الكامل إلى: {html_path}")
        print_schedule_by_batch(test_cases[2], full_solution_assignments)


if __name__ == "__main__":
    main()
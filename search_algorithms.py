"""
search_algorithms.py — المهندس الثالث
تنفيذ خوارزميات البحث:
  1. StandardDFSSolver: بحث بالعمق تقليدي بمكدس صريح ونسخ للحالات (للمقارنة التحليلية).
  2. BacktrackingDFSSolver: بحث بالعمق مع التراجع في المكان (DFS with Backtracking)
     مع دعم استراتيجية MRV لاكتشاف التضارب مبكراً وتسريع الحل.
"""

from __future__ import annotations
from dataclasses import dataclass
import time
import tracemalloc
from typing import Dict, List, Optional

from constraints import ConstraintEngine
from models import Assignment, ScheduleState, TimetableProblem


@dataclass
class SearchResult:
    problem_name: str
    algorithm_name: str
    solved: bool
    assignments: Optional[Dict[str, Assignment]]
    states_generated: int
    nodes_expanded: int
    backtracks: int
    execution_time_ms: float
    peak_memory_kb: float
    timed_out: bool = False
    note: str = ""


class StandardDFSSolver:
    """
    بحث بالعمق أولاً (DFS) تقليدي يستخدم مكدساً صريحاً (Explicit Stack)
    وينسخ كائن ScheduleState عند توليد كل حالة ابنة.
    يُستخدم للمقارنة وإثبات تفوق DFS with Backtracking في الذاكرة والأداء.
    """

    def __init__(self, timeout_sec: float = 8.0) -> None:
        self.timeout_sec = timeout_sec

    def solve(self, problem: TimetableProblem) -> SearchResult:
        tracemalloc.start()
        start_time = time.perf_counter()

        engine = ConstraintEngine(problem)
        # ترتيب الجلسات تصاعدياً حسب حجم المجال الساكن لتسريع عادل
        ordered_sids: List[str] = sorted(
            problem.sessions.keys(),
            key=lambda sid: len(engine.static_domains[sid]),
        )

        # فحص مبدئي: هل يوجد جلسة مجالها الساكن فارغ؟
        for sid in ordered_sids:
            if not engine.static_domains[sid]:
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                return SearchResult(
                    problem_name=problem.name,
                    algorithm_name="DFS (نسخ الحالات)",
                    solved=False,
                    assignments=None,
                    states_generated=1,
                    nodes_expanded=0,
                    backtracks=0,
                    execution_time_ms=(time.perf_counter() - start_time) * 1000,
                    peak_memory_kb=peak / 1024,
                    note=f"المجال الساكن فارغ للجلسة {sid}",
                )

        initial_state = ScheduleState(ordered_sids)
        # المكدس يحتوي على: (الحالة المنسوخة، فهرس الجلسة التالية للجدولة)
        stack: List[tuple[ScheduleState, int]] = [(initial_state, 0)]

        states_generated = 1
        nodes_expanded = 0
        backtracks = 0
        timed_out = False
        solution: Optional[Dict[str, Assignment]] = None

        while stack:
            if (time.perf_counter() - start_time) > self.timeout_sec:
                timed_out = True
                break

            current_state, depth = stack.pop()
            nodes_expanded += 1

            if current_state.is_complete():
                solution = current_state.assignments
                break

            sid = ordered_sids[depth]
            session = problem.sessions[sid]
            children_pushed = 0

            # توليد جميع الحالات الأبناء الصالحة ودفعها إلى المكدس (مع نسخ الحالة)
            valid_assignments = list(engine.iter_valid_assignments(current_state, sid))
            for asgn in reversed(valid_assignments):
                child_state = current_state.clone()
                child_state.assign(session, asgn)
                stack.append((child_state, depth + 1))
                states_generated += 1
                children_pushed += 1

            if children_pushed == 0:
                backtracks += 1

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        return SearchResult(
            problem_name=problem.name,
            algorithm_name="DFS (نسخ الحالات)",
            solved=(solution is not None),
            assignments=solution,
            states_generated=states_generated,
            nodes_expanded=nodes_expanded,
            backtracks=backtracks,
            execution_time_ms=elapsed_ms,
            peak_memory_kb=peak / 1024,
            timed_out=timed_out,
            note="تجاوز المهلة الزمنية" if timed_out else ("تم إيجاد حل" if solution else "لا يوجد حل صالح"),
        )


class BacktrackingDFSSolver:
    """
    بحث بالعمق مع التراجع في المكان (DFS with Backtracking):
    يحتفظ بنسخة وحيدة فقط من ScheduleState في الذاكرة، يضيف التعيين ثم يتراجع عنه
    بزمن O(duration) دون أي نسخ للحالات ودون الحاجة لمجموعة visited.
    يدعم اختيار المتغير الأكثر تقييداً (MRV) كخيار افتراضي.
    """

    def __init__(self, use_mrv: bool = True, timeout_sec: float = 15.0) -> None:
        self.use_mrv = use_mrv
        self.timeout_sec = timeout_sec

    def solve(self, problem: TimetableProblem) -> SearchResult:
        tracemalloc.start()
        start_time = time.perf_counter()

        engine = ConstraintEngine(problem)
        all_sids = list(problem.sessions.keys())
        state = ScheduleState(all_sids)

        # ترتيب مبدئي للحالة الثابتة (عند تعطيل MRV)
        static_order = sorted(all_sids, key=lambda s: len(engine.static_domains[s]))

        states_generated = 1
        nodes_expanded = 0
        backtracks = 0
        timed_out = False

        algo_label = "DFS + Backtracking (MRV)" if self.use_mrv else "DFS + Backtracking (عادي)"

        def select_next_session(depth: int) -> Optional[str]:
            """اختيار الجلسة التالية: إما بالترتيب الثابت أو بأقل عدد خيارات صالحة (MRV)."""
            if not self.use_mrv:
                return static_order[depth]

            best_sid: Optional[str] = None
            min_options = float("inf")
            for sid in state.unscheduled_ids:
                options_count = engine.count_valid_assignments(state, sid)
                if options_count == 0:
                    # فحص أمامي فوري (Forward Check): فرع مسدود، تراجع فوراً
                    return None
                if options_count < min_options:
                    min_options = options_count
                    best_sid = sid
                    if min_options == 1:
                        break
            return best_sid

        def backtrack(depth: int) -> bool:
            nonlocal states_generated, nodes_expanded, backtracks, timed_out

            if (time.perf_counter() - start_time) > self.timeout_sec:
                timed_out = True
                return False

            nodes_expanded += 1
            if state.is_complete():
                return True

            sid = select_next_session(depth)
            if sid is None:
                backtracks += 1
                return False

            session = problem.sessions[sid]
            found_valid_branch = False

            for assignment in engine.iter_valid_assignments(state, sid):
                found_valid_branch = True
                # التقدم في المكان (In-Place Forward Step)
                state.assign(session, assignment)
                states_generated += 1

                if backtrack(depth + 1):
                    return True

                # التراجع في المكان (In-Place Undo / Backtrack)
                state.unassign(session)
                if timed_out:
                    return False

            if not found_valid_branch or True:
                backtracks += 1
            return False

        # فحص مبدئي للمجالات الفارغة
        empty_sids = [sid for sid in all_sids if not engine.static_domains[sid]]
        if empty_sids:
            solved = False
            note = f"المجال الساكن فارغ للجلسة {empty_sids[0]}"
        else:
            solved = backtrack(0)
            note = "تجاوز المهلة الزمنية" if timed_out else ("تم إيجاد حل" if solved else "لا يوجد حل صالح (قيود متعارضة)")

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        return SearchResult(
            problem_name=problem.name,
            algorithm_name=algo_label,
            solved=solved,
            assignments=state.assignments.copy() if solved else None,
            states_generated=states_generated,
            nodes_expanded=nodes_expanded,
            backtracks=backtracks,
            execution_time_ms=elapsed_ms,
            peak_memory_kb=peak / 1024,
            timed_out=timed_out,
            note=note,
        )
"""
constraints.py — المهندس الثاني
محرك التحقق من القيود الصلبة الستة وتوليد الانتقالات الصالحة،
بالإضافة إلى مدقق مستقل (Independent Auditor) للتحقق من صحة أي جدول مكتمل.
"""

from __future__ import annotations
from typing import Dict, Iterator, List, Set, Tuple

from models import (
    Assignment,
    DAYS,
    SLOTS_PER_DAY,
    ScheduleState,
    Session,
    SessionType,
    TimetableProblem,
    format_time_range,
)


class ConstraintEngine:
    """
    يدير التحقق من القيود الصلبة:
      - القيود الساكنة (4، 5، 6): تُصفّى مرة واحدة مسبقاً في static_domains لكل جلسة.
      - القيود الديناميكية (1، 2، 3): تُفحص لحظياً أثناء البحث بزمن O(duration).
    """

    def __init__(self, problem: TimetableProblem) -> None:
        self.problem = problem
        self.static_domains: Dict[str, List[Tuple[int, int, str]]] = {}
        self._precompute_static_domains()

    def _precompute_static_domains(self) -> None:
        """حساب كافة الثلاثيات (يوم، فترة بدء، قاعة) التي تحقق القيود 4 و 5 و 6 لكل جلسة."""
        for sid, session in self.problem.sessions.items():
            instructor = self.problem.instructors[session.instructor_id]
            valid_options: List[Tuple[int, int, str]] = []

            # قيد 4: تصفية القاعات المطابقة لطبيعة الجلسة (مدرج للنظري، مخبر للعملي)
            matching_rooms = [
                room
                for room in self.problem.rooms.values()
                if room.room_type == session.required_room_type
            ]

            for day in range(len(DAYS)):
                for start_slot in range(SLOTS_PER_DAY - session.duration + 1):
                    # قيد 5: التوفر الإلزامي للدكتور أو المهندس
                    if not instructor.is_available(day, start_slot, session.duration):
                        continue
                    for room in matching_rooms:
                        # قيد 6: توفر المدرج أو المخبر (غير مشغول لسنوات أخرى)
                        if room.is_available(day, start_slot, session.duration):
                            valid_options.append((day, start_slot, room.id))

            self.static_domains[sid] = valid_options

    def check_dynamic_constraints(
        self,
        state: ScheduleState,
        session: Session,
        day: int,
        start_slot: int,
        room_id: str,
    ) -> bool:
        """التحقق من القيود الديناميكية (1، 2، 3) مقابل الجلسات المجدولة حالياً في الحالة."""
        batch = session.batch_id
        for offset in range(session.duration):
            slot = start_slot + offset

            # قيد 3: عدم استخدام المدرج أو المخبر لأكثر من جلسة في الوقت نفسه
            if (room_id, day, slot) in state.room_busy:
                return False

            # قيد 2: عدم تعارض زمني للدكتور أو المهندس نفسه
            if (session.instructor_id, day, slot) in state.instructor_busy:
                return False

            # قيد 1: عدم تعارض زمني للطلاب أنفسهم
            if session.session_type == SessionType.LECTURE:
                # يمنع تزامن محاضرتين نظريتين للدفعة، أو محاضرة نظرية مع أي جلسة عملية للدفعة
                if (batch, day, slot) in state.batch_lecture_busy:
                    return False
                if state.batch_practical_count.get((batch, day, slot), 0) > 0:
                    return False
            else:
                # يمنع تزامن جلسة عملية مع محاضرة نظرية للدفعة، أو جلستين عمليتين للفئة نفسها
                # (ويسمح بتزامن جلستين عمليتين لفئتين مختلفتين)
                if (batch, day, slot) in state.batch_lecture_busy:
                    return False
                assert session.section_id is not None
                if (batch, session.section_id, day, slot) in state.section_busy:
                    return False

        return True

    def is_valid_transition(
        self,
        state: ScheduleState,
        session: Session,
        day: int,
        start_slot: int,
        room_id: str,
    ) -> bool:
        """فحص شامل للقيود الستة كلها (مفيد للاستخدام المباشر ولاحقاً في UCS)."""
        room = self.problem.rooms[room_id]
        instructor = self.problem.instructors[session.instructor_id]

        if room.room_type != session.required_room_type:
            return False
        if not instructor.is_available(day, start_slot, session.duration):
            return False
        if not room.is_available(day, start_slot, session.duration):
            return False
        return self.check_dynamic_constraints(state, session, day, start_slot, room_id)

    def iter_valid_assignments(
        self, state: ScheduleState, session_id: str
    ) -> Iterator[Assignment]:
        """توليد الانتقالات الصالحة لجلسة معينة بشكل كسول (Lazy Generator) لتوفير الذاكرة."""
        session = self.problem.sessions[session_id]
        for day, start_slot, room_id in self.static_domains[session_id]:
            if self.check_dynamic_constraints(state, session, day, start_slot, room_id):
                yield Assignment(
                    session_id=session_id,
                    day=day,
                    start_slot=start_slot,
                    room_id=room_id,
                )

    def count_valid_assignments(self, state: ScheduleState, session_id: str) -> int:
        """حساب عدد التعيينات الصالحة المتاحة حالياً لجلسة ما (يُستخدم في اختيار MRV)."""
        session = self.problem.sessions[session_id]
        count = 0
        for day, start_slot, room_id in self.static_domains[session_id]:
            if self.check_dynamic_constraints(state, session, day, start_slot, room_id):
                count += 1
        return count


def audit_schedule(
    problem: TimetableProblem, assignments: Dict[str, Assignment]
) -> Tuple[bool, List[str]]:
    """
    مدقق مستقل تماماً عن هياكل البحث: يتحقق من الصفر أن الجدول مكتمل
    ويحقق جميع القيود الصلبة الستة دون أي مخالفة.
    """
    errors: List[str] = []

    # 0. التحقق من اكتمال جدولة جميع الجلسات
    missing = set(problem.sessions.keys()) - set(assignments.keys())
    if missing:
        errors.append(f"جلسات غير مجدولة ({len(missing)}): {sorted(missing)[:5]}")

    room_slots: Dict[Tuple[str, int, int], str] = {}
    inst_slots: Dict[Tuple[str, int, int], str] = {}
    batch_lec_slots: Dict[Tuple[Tuple[int, str], int, int], str] = {}
    batch_prac_slots: Dict[Tuple[Tuple[int, str], int, int], Set[str]] = {}
    sec_slots: Dict[Tuple[Tuple[int, str], int, int, int], str] = {}

    for sid, asgn in assignments.items():
        if sid not in problem.sessions:
            errors.append(f"جلسة غير معروفة في التعيين: {sid}")
            continue
        session = problem.sessions[sid]
        room = problem.rooms[asgn.room_id]
        inst = problem.instructors[session.instructor_id]

        # قيد 4: نوع القاعة
        if room.room_type != session.required_room_type:
            errors.append(
                f"[قيد 4] الجلسة {sid} ({session.session_type.value}) وُضعت في {room.name} ({room.room_type.value})"
            )

        # قيد 5: توفر المدرس الإلزامي
        if not inst.is_available(asgn.day, asgn.start_slot, session.duration):
            errors.append(
                f"[قيد 5] المدرّس {inst.name} غير متاح للجلسة {sid} يوم {DAYS[asgn.day]} "
                f"({format_time_range(asgn.start_slot, session.duration)})"
            )

        # قيد 6: توفر القاعة
        if not room.is_available(asgn.day, asgn.start_slot, session.duration):
            errors.append(
                f"[قيد 6] القاعة {room.name} غير متاحة للجلسة {sid} يوم {DAYS[asgn.day]} "
                f"({format_time_range(asgn.start_slot, session.duration)})"
            )

        batch = session.batch_id
        for offset in range(session.duration):
            slot = asgn.start_slot + offset

            # قيد 3: تعارض القاعة
            rkey = (asgn.room_id, asgn.day, slot)
            if rkey in room_slots:
                errors.append(
                    f"[قيد 3] تعارض في القاعة {room.name} بين {room_slots[rkey]} و {sid}"
                )
            room_slots[rkey] = sid

            # قيد 2: تعارض المدرس
            ikey = (session.instructor_id, asgn.day, slot)
            if ikey in inst_slots:
                errors.append(
                    f"[قيد 2] تعارض للمدرّس {inst.name} بين {inst_slots[ikey]} و {sid}"
                )
            inst_slots[ikey] = sid

            # قيد 1: تعارض الطلاب
            bkey = (batch, asgn.day, slot)
            if session.session_type == SessionType.LECTURE:
                if bkey in batch_lec_slots:
                    errors.append(
                        f"[قيد 1] تزامن محاضرتين نظريتين للدفعة {batch}: {batch_lec_slots[bkey]} و {sid}"
                    )
                if bkey in batch_prac_slots:
                    errors.append(
                        f"[قيد 1] تزامن نظري {sid} مع عملي {batch_prac_slots[bkey]} للدفعة {batch}"
                    )
                batch_lec_slots[bkey] = sid
            else:
                if bkey in batch_lec_slots:
                    errors.append(
                        f"[قيد 1] تزامن عملي {sid} مع نظري {batch_lec_slots[bkey]} للدفعة {batch}"
                    )
                batch_prac_slots.setdefault(bkey, set()).add(sid)
                assert session.section_id is not None
                skey = (batch, session.section_id, asgn.day, slot)
                if skey in sec_slots:
                    errors.append(
                        f"[قيد 1] تعارض عملي للفئة {session.section_id} في الدفعة {batch}: {sec_slots[skey]} و {sid}"
                    )
                sec_slots[skey] = sid

    return (len(errors) == 0), errors
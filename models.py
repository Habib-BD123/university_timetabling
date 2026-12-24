"""
models.py — المهندس الأول
نمذجة كيانات مسألة الجدولة الجامعية وتمثيل الحالة (ScheduleState)
مع تتبع الإشغال بزمن O(1) ودعم التوسع للقيود المرنة (القسم الثاني - UCS).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

# الثوابت الزمنية وفق توصيف كلية الهندسة المعلوماتية - جامعة دمشق
DAYS: List[str] = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس"]
SLOTS_PER_DAY: int = 9  # من 8:30 صباحاً حتى 17:30 مساءً (9 فترات × ساعة واحدة)


def format_time_range(start_slot: int, duration: int) -> str:
    """تحويل مؤشر الفترة الزمنية والمدة إلى نص مقروء (مثال: 08:30 - 10:30)."""
    start_hour = 8 + start_slot
    end_hour = 8 + start_slot + duration
    return f"{start_hour:02d}:30 - {end_hour:02d}:30"


def hours_to_slots(start_hour: int, end_hour: int) -> Set[int]:
    """
    تحويل مجال ساعات (بدءاً من :30) إلى مجموعة فهارس فترات.
    مثال: hours_to_slots(8, 12) تعني من 8:30 حتى 12:30 -> {0, 1, 2, 3}.
    """
    start_idx = start_hour - 8
    end_idx = end_hour - 8
    if not (0 <= start_idx < end_idx <= SLOTS_PER_DAY):
        raise ValueError(f"مجال ساعات غير صالح: {start_hour}:30 - {end_hour}:30")
    return set(range(start_idx, end_idx))


class Specialization(Enum):
    AI = "الذكاء الصنعي"
    SE = "هندسة البرمجيات"
    NET = "هندسة الشبكات"


class SessionType(Enum):
    LECTURE = "نظري"
    PRACTICAL = "عملي"


class RoomType(Enum):
    AMPHITHEATER = "مدرج"
    LAB = "مخبر"


@dataclass
class Room:
    id: str
    name: str
    room_type: RoomType
    # القاموس: رقم اليوم (0..4) -> مجموعة الفترات المتاحة (0..8)
    availability: Dict[int, Set[int]]

    def is_available(self, day: int, start_slot: int, duration: int) -> bool:
        if start_slot < 0 or start_slot + duration > SLOTS_PER_DAY:
            return False
        day_slots = self.availability.get(day)
        if not day_slots:
            return False
        return all((start_slot + offset) in day_slots for offset in range(duration))


@dataclass
class Instructor:
    id: str
    name: str
    role: str  # "دكتور" أو "مهندس"
    # أوقات التواجد الإلزامية (قيد صلب - رقم 5)
    availability: Dict[int, Set[int]]
    # تفضيلات مرنة (غير ملزمة في القسم الأول، مجهزة للاستخدام في القسم الثاني UCS)
    soft_preferences: Dict[str, Any] = field(default_factory=dict)

    def is_available(self, day: int, start_slot: int, duration: int) -> bool:
        if start_slot < 0 or start_slot + duration > SLOTS_PER_DAY:
            return False
        day_slots = self.availability.get(day)
        if not day_slots:
            return False
        return all((start_slot + offset) in day_slots for offset in range(duration))


@dataclass
class Course:
    id: str
    name: str
    year: int  # 4 أو 5
    specialization: Specialization
    lecture_duration: int  # 2 أو 3 ساعات متواصلة
    practical_duration: int  # 2 أو 3 ساعات متواصلة
    num_practical_sections: int  # عدد الفئات العملية للمقرر
    lecturer_id: str  # معرف الدكتور لمحاضرة النظري
    lab_instructor_ids: List[str]  # قائمة معرفات المهندسين للفئات العملية


@dataclass(frozen=True)
class Session:
    """الوحدة الذرية القابلة للجدولة (محاضرة نظرية للدفعة أو جلسة عملية لفئة محددة)."""
    id: str
    course_id: str
    course_name: str
    year: int
    specialization: Specialization
    session_type: SessionType
    section_id: Optional[int]  # None للنظري، ورقم الفئة (1, 2, ...) للعملي
    duration: int
    instructor_id: str

    @property
    def batch_id(self) -> Tuple[int, str]:
        """معرف الدفعة: (السنة الدراسية، الاختصاص)."""
        return (self.year, self.specialization.name)

    @property
    def required_room_type(self) -> RoomType:
        return (
            RoomType.AMPHITHEATER
            if self.session_type == SessionType.LECTURE
            else RoomType.LAB
        )

    def display_label(self) -> str:
        if self.session_type == SessionType.LECTURE:
            return f"{self.course_name} (نظري)"
        return f"{self.course_name} (عملي - فئة {self.section_id})"


@dataclass(frozen=True)
class Assignment:
    """تعيين جلسة واحدة في يوم وفترة بدء وقاعة محددة."""
    session_id: str
    day: int
    start_slot: int
    room_id: str


@dataclass
class TimetableProblem:
    """الحاوية الكاملة لمعطيات مسألة الجدولة وقيودها."""
    name: str
    description: str
    rooms: Dict[str, Room]
    instructors: Dict[str, Instructor]
    courses: List[Course]
    sessions: Dict[str, Session] = field(init=False)

    def __post_init__(self) -> None:
        self.sessions = {}
        for course in self.courses:
            # 1. توليد المحاضرة النظرية الأسبوعية الواحدة للدفعة كاملة
            lec_id = f"{course.id}_LEC"
            self.sessions[lec_id] = Session(
                id=lec_id,
                course_id=course.id,
                course_name=course.name,
                year=course.year,
                specialization=course.specialization,
                session_type=SessionType.LECTURE,
                section_id=None,
                duration=course.lecture_duration,
                instructor_id=course.lecturer_id,
            )
            # 2. توليد الجلسات العملية الأسبوعية لكل فئة على حدة
            for sec_num in range(1, course.num_practical_sections + 1):
                eng_id = course.lab_instructor_ids[
                    (sec_num - 1) % len(course.lab_instructor_ids)
                ]
                prac_id = f"{course.id}_P{sec_num}"
                self.sessions[prac_id] = Session(
                    id=prac_id,
                    course_id=course.id,
                    course_name=course.name,
                    year=course.year,
                    specialization=course.specialization,
                    session_type=SessionType.PRACTICAL,
                    section_id=sec_num,
                    duration=course.practical_duration,
                    instructor_id=eng_id,
                )


class ScheduleState:
    """
    تمثيل حالة البحث في فضاء الحالات:
    - assignments: الجلسات التي تمت جدولتها.
    - unscheduled_ids: الجلسات المتبقية.
    - جداول إشغال (Occupancy Tables) للتحقق من القيود الديناميكية بزمن O(1).
    """

    def __init__(self, session_ids: List[str]) -> None:
        self.assignments: Dict[str, Assignment] = {}
        self.unscheduled_ids: Set[str] = set(session_ids)
        # جداول الإشغال للتحقق السريع
        self.room_busy: Dict[Tuple[str, int, int], str] = {}
        self.instructor_busy: Dict[Tuple[str, int, int], str] = {}
        self.batch_lecture_busy: Dict[Tuple[Tuple[int, str], int, int], str] = {}
        self.batch_practical_count: Dict[Tuple[Tuple[int, str], int, int], int] = {}
        self.section_busy: Dict[Tuple[Tuple[int, str], int, int, int], str] = {}

    def is_complete(self) -> bool:
        """اختبار الهدف: جميع الجلسات مجدولة."""
        return len(self.unscheduled_ids) == 0

    def assign(self, session: Session, assignment: Assignment) -> None:
        """إضافة جلسة إلى الحالة في المكان (In-Place) بزمن O(duration)."""
        self.assignments[session.id] = assignment
        self.unscheduled_ids.remove(session.id)

        day = assignment.day
        batch = session.batch_id
        for offset in range(session.duration):
            slot = assignment.start_slot + offset
            self.room_busy[(assignment.room_id, day, slot)] = session.id
            self.instructor_busy[(session.instructor_id, day, slot)] = session.id

            if session.session_type == SessionType.LECTURE:
                self.batch_lecture_busy[(batch, day, slot)] = session.id
            else:
                key_batch = (batch, day, slot)
                self.batch_practical_count[key_batch] = (
                    self.batch_practical_count.get(key_batch, 0) + 1
                )
                assert session.section_id is not None
                self.section_busy[(batch, session.section_id, day, slot)] = session.id

    def unassign(self, session: Session) -> None:
        """التراجع عن جدولة جلسة في المكان (Undo / Backtrack) بزمن O(duration)."""
        assignment = self.assignments.pop(session.id)
        self.unscheduled_ids.add(session.id)

        day = assignment.day
        batch = session.batch_id
        for offset in range(session.duration):
            slot = assignment.start_slot + offset
            del self.room_busy[(assignment.room_id, day, slot)]
            del self.instructor_busy[(session.instructor_id, day, slot)]

            if session.session_type == SessionType.LECTURE:
                del self.batch_lecture_busy[(batch, day, slot)]
            else:
                key_batch = (batch, day, slot)
                new_count = self.batch_practical_count[key_batch] - 1
                if new_count == 0:
                    del self.batch_practical_count[key_batch]
                else:
                    self.batch_practical_count[key_batch] = new_count
                assert session.section_id is not None
                del self.section_busy[(batch, session.section_id, day, slot)]

    def clone(self) -> ScheduleState:
        """نسخ كامل للحالة (يُستخدم في DFS التقليدي ومستقبلاً في UCS)."""
        new_state = ScheduleState([])
        new_state.assignments = self.assignments.copy()
        new_state.unscheduled_ids = self.unscheduled_ids.copy()
        new_state.room_busy = self.room_busy.copy()
        new_state.instructor_busy = self.instructor_busy.copy()
        new_state.batch_lecture_busy = self.batch_lecture_busy.copy()
        new_state.batch_practical_count = self.batch_practical_count.copy()
        new_state.section_busy = self.section_busy.copy()
        return new_state
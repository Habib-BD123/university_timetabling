"""
test_cases.py — المهندس الرابع
1. آلية إدخال وتصدير معطيات المسألة وقيودها عبر صيغة JSON.
2. خمس حالات اختبار متدرجة في الصعوبة:
   - الحالة 1 (سهلة): اختصاص واحد (السنة الرابعة - الذكاء الصنعي).
   - الحالة 2 (متوسطة): السنة الرابعة بجميع اختصاصاتها (AI, SE, NET).
   - الحالة 3 (كاملة): السنتان الرابعة والخامسة بجميع الاختصاصات الثلاثة (72 جلسة).
   - الحالة 4 (مشددة القيود): السنتان الرابعة والخامسة مع تضييق توفر القاعات والمدرسين.
   - الحالة 5 (مستحيلة / متعارضة): تعارض قيود صلبة لاختبار كشف الاستحالة.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, List, Set

from models import (
    Course,
    Instructor,
    Room,
    RoomType,
    Specialization,
    TimetableProblem,
    hours_to_slots,
)


# =====================================================================
# آلية التحميل والتصدير إلى JSON (لإدخال القيود آلياً دون تعديل الكود)
# =====================================================================

def save_problem_to_json(problem: TimetableProblem, filepath: str | Path) -> None:
    """تصدير كامل بيانات المسألة وقيودها (الصلبة والمرنة) إلى ملف JSON."""
    data = {
        "name": problem.name,
        "description": problem.description,
        "rooms": [
            {
                "id": r.id,
                "name": r.name,
                "room_type": r.room_type.name,
                "availability": {str(d): sorted(list(slots)) for d, slots in r.availability.items()},
            }
            for r in problem.rooms.values()
        ],
        "instructors": [
            {
                "id": inst.id,
                "name": inst.name,
                "role": inst.role,
                "availability": {str(d): sorted(list(slots)) for d, slots in inst.availability.items()},
                "soft_preferences": inst.soft_preferences,
            }
            for inst in problem.instructors.values()
        ],
        "courses": [
            {
                "id": c.id,
                "name": c.name,
                "year": c.year,
                "specialization": c.specialization.name,
                "lecture_duration": c.lecture_duration,
                "practical_duration": c.practical_duration,
                "num_practical_sections": c.num_practical_sections,
                "lecturer_id": c.lecturer_id,
                "lab_instructor_ids": c.lab_instructor_ids,
            }
            for c in problem.courses
        ],
    }
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_problem_from_json(filepath: str | Path) -> TimetableProblem:
    """قراءة بيانات المسألة وقيودها من ملف JSON وبناء كائن TimetableProblem."""
    with open(filepath, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    rooms: Dict[str, Room] = {}
    for r in data["rooms"]:
        avail = {int(d): set(slots) for d, slots in r["availability"].items()}
        rooms[r["id"]] = Room(
            id=r["id"],
            name=r["name"],
            room_type=RoomType[r["room_type"]],
            availability=avail,
        )

    instructors: Dict[str, Instructor] = {}
    for inst in data["instructors"]:
        avail = {int(d): set(slots) for d, slots in inst["availability"].items()}
        instructors[inst["id"]] = Instructor(
            id=inst["id"],
            name=inst["name"],
            role=inst["role"],
            availability=avail,
            soft_preferences=inst.get("soft_preferences", {}),
        )

    courses: List[Course] = [
        Course(
            id=c["id"],
            name=c["name"],
            year=c["year"],
            specialization=Specialization[c["specialization"]],
            lecture_duration=c["lecture_duration"],
            practical_duration=c["practical_duration"],
            num_practical_sections=c["num_practical_sections"],
            lecturer_id=c["lecturer_id"],
            lab_instructor_ids=c["lab_instructor_ids"],
        )
        for c in data["courses"]
    ]

    return TimetableProblem(
        name=data["name"],
        description=data["description"],
        rooms=rooms,
        instructors=instructors,
        courses=courses,
    )


# =====================================================================
# دوال مساعدة لبناء مجموعات البيانات المتدرجة
# =====================================================================

def _full_week(start_h: int = 8, end_h: int = 17) -> Dict[int, Set[int]]:
    return {d: hours_to_slots(start_h, end_h) for d in range(5)}


def _build_full_rooms(tight: bool = False) -> Dict[str, Room]:
    """
    بناء المدرجات والمخابر مع محاكاة إشغال جزئي لطلاب السنوات 1 و 2 و 3.
    عند tight=True يتم تقليص عدد القاعات وأوقات توفرها لرفع صعوبة البحث.
    """
    if not tight:
        rooms_list = [
            # المدرجات (5 مدرجات، بعضها مشغول بفترات للسنوات 1-3)
            Room("AMP1", "المدرج الأول", RoomType.AMPHITHEATER, {
                0: hours_to_slots(8, 16), 1: hours_to_slots(8, 15),
                2: hours_to_slots(9, 17), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 14),
            }),
            Room("AMP2", "المدرج الثاني", RoomType.AMPHITHEATER, {
                0: hours_to_slots(9, 17), 1: hours_to_slots(8, 16),
                2: hours_to_slots(8, 15), 3: hours_to_slots(10, 17), 4: hours_to_slots(8, 16),
            }),
            Room("AMP3", "المدرج الثالث", RoomType.AMPHITHEATER, {
                0: hours_to_slots(8, 15), 1: hours_to_slots(10, 17),
                2: hours_to_slots(8, 16), 3: hours_to_slots(8, 15), 4: hours_to_slots(9, 17),
            }),
            Room("AMP4", "المدرج الرابع", RoomType.AMPHITHEATER, {
                0: hours_to_slots(8, 14), 1: hours_to_slots(8, 17),
                2: hours_to_slots(10, 17), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 15),
            }),
            Room("AMP5", "المدرج الخامس", RoomType.AMPHITHEATER, {
                0: hours_to_slots(10, 17), 1: hours_to_slots(8, 14),
                2: hours_to_slots(8, 17), 3: hours_to_slots(9, 16), 4: hours_to_slots(8, 15),
            }),
            # المخابر (7 مخابر مع حجز جزئي للسنوات الأولى)
            Room("LAB1", "المخبر 1 (ذكاء)", RoomType.LAB, {
                0: hours_to_slots(8, 17), 1: hours_to_slots(9, 17),
                2: hours_to_slots(8, 16), 3: hours_to_slots(8, 17), 4: hours_to_slots(8, 15),
            }),
            Room("LAB2", "المخبر 2 (ذكاء)", RoomType.LAB, {
                0: hours_to_slots(9, 17), 1: hours_to_slots(8, 16),
                2: hours_to_slots(8, 17), 3: hours_to_slots(10, 17), 4: hours_to_slots(8, 16),
            }),
            Room("LAB3", "المخبر 3 (برمجيات)", RoomType.LAB, {
                0: hours_to_slots(8, 16), 1: hours_to_slots(8, 17),
                2: hours_to_slots(9, 17), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 17),
            }),
            Room("LAB4", "المخبر 4 (برمجيات)", RoomType.LAB, {
                0: hours_to_slots(10, 17), 1: hours_to_slots(8, 15),
                2: hours_to_slots(8, 17), 3: hours_to_slots(8, 17), 4: hours_to_slots(9, 16),
            }),
            Room("LAB5", "المخبر 5 (شبكات)", RoomType.LAB, {
                0: hours_to_slots(8, 17), 1: hours_to_slots(10, 17),
                2: hours_to_slots(8, 16), 3: hours_to_slots(8, 15), 4: hours_to_slots(8, 17),
            }),
            Room("LAB6", "المخبر 6 (شبكات)", RoomType.LAB, {
                0: hours_to_slots(8, 15), 1: hours_to_slots(8, 17),
                2: hours_to_slots(10, 17), 3: hours_to_slots(8, 17), 4: hours_to_slots(8, 16),
            }),
            Room("LAB7", "المخبر 7 (عام)", RoomType.LAB, {
                0: hours_to_slots(8, 16), 1: hours_to_slots(8, 16),
                2: hours_to_slots(8, 16), 3: hours_to_slots(9, 17), 4: hours_to_slots(8, 15),
            }),
        ]
    else:
        # نسخة مشددة: 3 مدرجات و 5 مخابر فقط وبفترات متاحة أقل (تفرض تراجعاً أعمق)
        rooms_list = [
            Room("AMP1", "المدرج الأول", RoomType.AMPHITHEATER, {
                0: hours_to_slots(8, 15), 1: hours_to_slots(8, 15),
                2: hours_to_slots(10, 16), 3: hours_to_slots(8, 15), 4: hours_to_slots(8, 14),
            }),
            Room("AMP2", "المدرج الثاني", RoomType.AMPHITHEATER, {
                0: hours_to_slots(9, 16), 1: hours_to_slots(9, 16),
                2: hours_to_slots(8, 15), 3: hours_to_slots(9, 16), 4: hours_to_slots(8, 15),
            }),
            Room("AMP3", "المدرج الثالث", RoomType.AMPHITHEATER, {
                0: hours_to_slots(8, 14), 1: hours_to_slots(10, 17),
                2: hours_to_slots(8, 16), 3: hours_to_slots(8, 15), 4: hours_to_slots(9, 16),
            }),
            Room("LAB1", "المخبر 1", RoomType.LAB, {
                0: hours_to_slots(8, 16), 1: hours_to_slots(9, 16),
                2: hours_to_slots(8, 15), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 15),
            }),
            Room("LAB2", "المخبر 2", RoomType.LAB, {
                0: hours_to_slots(10, 17), 1: hours_to_slots(8, 15),
                2: hours_to_slots(8, 16), 3: hours_to_slots(9, 17), 4: hours_to_slots(8, 15),
            }),
            Room("LAB3", "المخبر 3", RoomType.LAB, {
                0: hours_to_slots(8, 15), 1: hours_to_slots(8, 16),
                2: hours_to_slots(9, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(9, 16),
            }),
            Room("LAB4", "المخبر 4", RoomType.LAB, {
                0: hours_to_slots(9, 16), 1: hours_to_slots(8, 16),
                2: hours_to_slots(8, 15), 3: hours_to_slots(10, 17), 4: hours_to_slots(8, 15),
            }),
            Room("LAB5", "المخبر 5", RoomType.LAB, {
                0: hours_to_slots(8, 16), 1: hours_to_slots(10, 17),
                2: hours_to_slots(8, 16), 3: hours_to_slots(8, 15), 4: hours_to_slots(8, 16),
            }),
        ]
    return {r.id: r for r in rooms_list}


def _build_full_instructors(tight: bool = False) -> Dict[str, Instructor]:
    """بناء الكادر التدريسي متضمناً الشخصيات المذكورة في نص الوظيفة مع تفضيلاتهم."""
    instructors_list = [
        # --- الدكاترة (12 دكتور) ---
        Instructor(
            "DR_BASSEL", "د. باسل", "دكتور",
            # مطابق تماماً لمثال الوظيفة: الأحد 8:30-12:30، الثلاثاء 10:30-14:30
            {0: hours_to_slots(8, 12), 2: hours_to_slots(10, 14)},
            {"prefer_morning": True, "note": "يفضل التدريس في الفترة الصباحية"},
        ),
        Instructor(
            "DR_KHALED", "د. خالد", "دكتور",
            # مطابق لمثال الوظيفة: متاح الأحد والاثنين صباحاً، وغير متاح الأربعاء
            {0: hours_to_slots(8, 13), 1: hours_to_slots(8, 13)},
            {"unavailable_days": [3], "prefer_morning": True},
        ),
        Instructor(
            "DR_SAMER", "د. سامر", "دكتور",
            {1: hours_to_slots(9, 15), 3: hours_to_slots(8, 14)} if tight
            else {1: hours_to_slots(8, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 13)},
            {"prefer_single_day": True},
        ),
        Instructor(
            "DR_RANA", "د. رنا", "دكتور",
            {0: hours_to_slots(10, 16), 2: hours_to_slots(8, 14)} if tight
            else {0: hours_to_slots(9, 17), 2: hours_to_slots(8, 15), 4: hours_to_slots(8, 14)},
            {"avoid_late_hours": True},
        ),
        Instructor(
            "DR_TARIQ", "د. طارق", "دكتور",
            {1: hours_to_slots(8, 14), 3: hours_to_slots(9, 15)} if tight
            else {1: hours_to_slots(8, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(9, 15)},
        ),
        Instructor(
            "DR_MAHA", "د. مها", "دكتور",
            {0: hours_to_slots(8, 14), 4: hours_to_slots(8, 14)} if tight
            else {0: hours_to_slots(8, 15), 2: hours_to_slots(9, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "DR_WAEL", "د. وائل", "دكتور",
            {2: hours_to_slots(8, 15), 3: hours_to_slots(8, 14)} if tight
            else {1: hours_to_slots(9, 16), 2: hours_to_slots(8, 16), 3: hours_to_slots(8, 15)},
        ),
        Instructor(
            "DR_HANI", "د. هاني", "دكتور",
            {0: hours_to_slots(9, 15), 3: hours_to_slots(10, 16)} if tight
            else {0: hours_to_slots(8, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 14)},
        ),
        Instructor(
            "DR_LINA", "د. لينا", "دكتور",
            {1: hours_to_slots(10, 16), 4: hours_to_slots(8, 14)} if tight
            else {1: hours_to_slots(8, 17), 2: hours_to_slots(9, 15), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "DR_OMAR_D", "د. عمار", "دكتور",
            {0: hours_to_slots(8, 14), 2: hours_to_slots(10, 16)} if tight
            else {0: hours_to_slots(8, 16), 2: hours_to_slots(8, 16), 3: hours_to_slots(8, 14)},
        ),
        Instructor(
            "DR_NABIL", "د. نبيل", "دكتور",
            {1: hours_to_slots(8, 14), 4: hours_to_slots(9, 15)} if tight
            else {1: hours_to_slots(8, 16), 3: hours_to_slots(9, 16), 4: hours_to_slots(8, 16)},
        ),
        Instructor(
            "DR_GHADA", "د. غادة", "دكتور",
            {2: hours_to_slots(9, 15), 3: hours_to_slots(8, 14)} if tight
            else {0: hours_to_slots(9, 16), 2: hours_to_slots(8, 16), 3: hours_to_slots(8, 16)},
        ),

        # --- المهندسون المشرفون على العملي (14 مهندساً) ---
        Instructor(
            "ENG_OMAR", "م. عمر", "مهندس",
            # مطابق لمثال الوظيفة: الاثنين 9:30-13:30، الأربعاء 11:30-16:30
            {1: hours_to_slots(9, 13), 3: hours_to_slots(11, 16)},
            {"preferred_days": [1], "note": "يفضل يوم الاثنين"},
        ),
        Instructor(
            "ENG_NOOR", "م. نور", "مهندس",
            # مطابق لمثال الوظيفة: الأحد (من 10:30) والثلاثاء
            {0: hours_to_slots(10, 17), 2: hours_to_slots(8, 17)},
            {"note": "لا تستطيع الحضور قبل 10:30 يوم الأحد"},
        ),
        Instructor(
            "ENG_ALI", "م. علي", "مهندس",
            {0: hours_to_slots(8, 15), 2: hours_to_slots(8, 15), 4: hours_to_slots(8, 14)},
        ),
        Instructor(
            "ENG_SARA", "م. سارة", "مهندس",
            {1: hours_to_slots(8, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_KAREEM", "م. كريم", "مهندس",
            {0: hours_to_slots(9, 16), 1: hours_to_slots(8, 15), 3: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_DANA", "م. دانا", "مهندس",
            {0: hours_to_slots(8, 16), 2: hours_to_slots(9, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_ZAIN", "م. زين", "مهندس",
            {1: hours_to_slots(8, 16), 2: hours_to_slots(8, 15), 3: hours_to_slots(9, 16)},
        ),
        Instructor(
            "ENG_MAYA", "م. مايا", "مهندس",
            {0: hours_to_slots(8, 15), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_YOUSSEF", "م. يوسف", "مهندس",
            {1: hours_to_slots(9, 16), 2: hours_to_slots(8, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_REEM", "م. ريم", "مهندس",
            {0: hours_to_slots(8, 16), 1: hours_to_slots(8, 15), 3: hours_to_slots(9, 16)},
        ),
        Instructor(
            "ENG_HASAN", "م. حسن", "مهندس",
            {0: hours_to_slots(9, 16), 2: hours_to_slots(8, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_HAYA", "م. هيا", "مهندس",
            {1: hours_to_slots(8, 16), 2: hours_to_slots(9, 16), 3: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_RAMI", "م. رامي", "مهندس",
            {0: hours_to_slots(8, 15), 1: hours_to_slots(9, 16), 4: hours_to_slots(8, 15)},
        ),
        Instructor(
            "ENG_JANA", "م. جنى", "مهندس",
            {2: hours_to_slots(8, 16), 3: hours_to_slots(8, 16), 4: hours_to_slots(8, 15)},
        ),
    ]
    return {inst.id: inst for inst in instructors_list}


def _build_all_courses() -> List[Course]:
    """24 مقرراً واقعياً للسنتين الرابعة والخامسة بجميع الاختصاصات (72 جلسة أسبوعية)."""
    return [
        # ===== السنة الرابعة — الذكاء الصنعي (AI) =====
        Course("Y4_AI_SEARCH", "خوارزميات البحث الذكية", 4, Specialization.AI, 2, 2, 2, "DR_BASSEL", ["ENG_OMAR", "ENG_NOOR"]),
        Course("Y4_AI_ML", "تعلم الآلة", 4, Specialization.AI, 2, 2, 2, "DR_KHALED", ["ENG_ALI"]),
        Course("Y4_AI_NLP", "معالجة اللغات الطبيعية", 4, Specialization.AI, 2, 2, 2, "DR_SAMER", ["ENG_NOOR", "ENG_SARA"]),
        Course("Y4_AI_CV", "الرؤية الحاسوبية", 4, Specialization.AI, 3, 2, 2, "DR_RANA", ["ENG_OMAR", "ENG_ALI"]),

        # ===== السنة الرابعة — هندسة البرمجيات (SE) =====
        Course("Y4_SE_REQ", "هندسة المتطلبات", 4, Specialization.SE, 2, 2, 2, "DR_TARIQ", ["ENG_KAREEM"]),
        Course("Y4_SE_ARCH", "معمارية البرمجيات", 4, Specialization.SE, 3, 2, 2, "DR_MAHA", ["ENG_DANA"]),
        Course("Y4_SE_TEST", "اختبار وضمان جودة البرمجيات", 4, Specialization.SE, 2, 2, 2, "DR_WAEL", ["ENG_ZAIN"]),
        Course("Y4_SE_WEB", "تطبيقات الويب المتقدمة", 4, Specialization.SE, 2, 2, 2, "DR_HANI", ["ENG_MAYA"]),

        # ===== السنة الرابعة — هندسة الشبكات (NET) =====
        Course("Y4_NET_SEC", "أمن الشبكات والمعلومات", 4, Specialization.NET, 2, 2, 2, "DR_LINA", ["ENG_YOUSSEF"]),
        Course("Y4_NET_ROUT", "التوجيه والتبديل المتقدم", 4, Specialization.NET, 3, 2, 2, "DR_OMAR_D", ["ENG_REEM"]),
        Course("Y4_NET_WIRE", "الشبكات اللاسلكية والنقالة", 4, Specialization.NET, 2, 2, 2, "DR_NABIL", ["ENG_HASAN"]),
        Course("Y4_NET_DIST", "النظم الموزعة", 4, Specialization.NET, 2, 2, 2, "DR_GHADA", ["ENG_HAYA"]),

        # ===== السنة الخامسة — الذكاء الصنعي (AI) =====
        Course("Y5_AI_DL", "التعلم العميق", 5, Specialization.AI, 2, 2, 2, "DR_BASSEL", ["ENG_RAMI"]),
        Course("Y5_AI_RL", "التعلم بالتعزيز", 5, Specialization.AI, 2, 2, 2, "DR_KHALED", ["ENG_JANA"]),
        Course("Y5_AI_ROB", "الروبوتية الذكية", 5, Specialization.AI, 2, 2, 2, "DR_SAMER", ["ENG_SARA"]),
        Course("Y5_AI_EXP", "النظم الخبيرة وهندسة المعرفة", 5, Specialization.AI, 2, 2, 2, "DR_RANA", ["ENG_KAREEM"]),

        # ===== السنة الخامسة — هندسة البرمجيات (SE) =====
        Course("Y5_SE_DEVOPS", "هندسة DevOps والحوسبة السحابية", 5, Specialization.SE, 2, 2, 2, "DR_TARIQ", ["ENG_DANA"]),
        Course("Y5_SE_PM", "إدارة المشاريع البرمجية", 5, Specialization.SE, 2, 2, 2, "DR_MAHA", ["ENG_ZAIN"]),
        Course("Y5_SE_UX", "هندسة واجهات المستخدم وتجربته", 5, Specialization.SE, 2, 2, 2, "DR_WAEL", ["ENG_MAYA"]),
        Course("Y5_SE_BIG", "هندسة البيانات الضخمة", 5, Specialization.SE, 3, 2, 2, "DR_HANI", ["ENG_RAMI"]),

        # ===== السنة الخامسة — هندسة الشبكات (NET) =====
        Course("Y5_NET_IOT", "إنترنت الأشياء والشبكات الحساسة", 5, Specialization.NET, 2, 2, 2, "DR_LINA", ["ENG_YOUSSEF"]),
        Course("Y5_NET_CLOUD", "شبكات الحوسبة السحابية و SDN", 5, Specialization.NET, 2, 2, 2, "DR_OMAR_D", ["ENG_REEM"]),
        Course("Y5_NET_FOREN", "التحقيق الجنائي الرقمي", 5, Specialization.NET, 2, 2, 2, "DR_NABIL", ["ENG_HASAN"]),
        Course("Y5_NET_PERF", "تحليل أداء الشبكات", 5, Specialization.NET, 2, 2, 2, "DR_GHADA", ["ENG_HAYA", "ENG_JANA"]),
    ]


# =====================================================================
# بناء حالات الاختبار الخمس المتدرجة
# =====================================================================

def get_graduated_test_cases() -> List[TimetableProblem]:
    """توليد 5 حالات اختبار متدرجة الصعوبة وفق متطلبات المرحلة الأولى."""
    all_rooms = _build_full_rooms(tight=False)
    all_instructors = _build_full_instructors(tight=False)
    all_courses = _build_all_courses()

    # الحالة 1 (سهلة): اختصاص واحد — السنة الرابعة ذكاء صنعي (12 جلسة)
    c1_courses = [c for c in all_courses if c.year == 4 and c.specialization == Specialization.AI]
    c1_rooms = {k: all_rooms[k] for k in ["AMP1", "AMP2", "LAB1", "LAB2", "LAB3"]}
    c1_inst_ids = {c.lecturer_id for c in c1_courses} | {e for c in c1_courses for e in c.lab_instructor_ids}
    case1 = TimetableProblem(
        name="1. سهل (سنة 4 - ذكاء صنعي فقط)",
        description="اختصاص واحد في السنة الرابعة (4 مقررات، 12 جلسة) بقيود مريحة.",
        rooms=c1_rooms,
        instructors={k: all_instructors[k] for k in c1_inst_ids},
        courses=c1_courses,
    )

    # الحالة 2 (متوسطة): السنة الرابعة كاملة بجميع اختصاصاتها (36 جلسة)
    c2_courses = [c for c in all_courses if c.year == 4]
    c2_rooms = {k: all_rooms[k] for k in ["AMP1", "AMP2", "AMP3", "LAB1", "LAB2", "LAB3", "LAB4", "LAB5"]}
    c2_inst_ids = {c.lecturer_id for c in c2_courses} | {e for c in c2_courses for e in c.lab_instructor_ids}
    case2 = TimetableProblem(
        name="2. متوسط (سنة 4 - كل الاختصاصات)",
        description="السنة الرابعة بجميع اختصاصاتها الثلاثة (12 مقرراً، 36 جلسة).",
        rooms=c2_rooms,
        instructors={k: all_instructors[k] for k in c2_inst_ids},
        courses=c2_courses,
    )

    # الحالة 3 (كاملة): السنتان الرابعة والخامسة لجميع الاختصاصات (72 جلسة)
    case3 = TimetableProblem(
        name="3. كامل (سنة 4 و 5 - كل الاختصاصات)",
        description="الجدول الكامل المطلوب للسنتين الرابعة والخامسة (24 مقرراً، 72 جلسة).",
        rooms=all_rooms,
        instructors=all_instructors,
        courses=all_courses,
    )

    # الحالة 4 (صعبة / مشددة القيود): السنتان الرابعة والخامسة مع تضييق القاعات والتوفر
    case4 = TimetableProblem(
        name="4. صعب ومشدد (سنة 4 و 5 - موارد ضيقة)",
        description="المسألة الكاملة (72 جلسة) مع تقليص المدرجات والمخابر وتضييق توافر الدكاترة.",
        rooms=_build_full_rooms(tight=True),
        instructors=_build_full_instructors(tight=True),
        courses=all_courses,
    )

    # الحالة 5 (مستحيلة / قيود متعارضة): تعارض إلزامي بين محاضرتين لنفس الدفعة
    conflict_instructors = {k: all_instructors[k] for k in c1_inst_ids}
    # إجبار د. باسل و د. خالد (يدرسان لنفس الدفعة 4-AI) على التوفر في نافذة واحدة متطابقة (الأحد 8:30-10:30)
    conflict_instructors["DR_BASSEL"] = Instructor(
        "DR_BASSEL", "د. باسل", "دكتور", {0: hours_to_slots(8, 10)}
    )
    conflict_instructors["DR_KHALED"] = Instructor(
        "DR_KHALED", "د. خالد", "دكتور", {0: hours_to_slots(8, 10)}
    )
    case5 = TimetableProblem(
        name="5. مستحيل (قيود صلبة متعارضة)",
        description="تعارض متعمد: د. باسل و د. خالد يدرسان لدفعة AI-4 ومتاحان فقط الأحد 8:30-10:30.",
        rooms=c1_rooms,
        instructors=conflict_instructors,
        courses=c1_courses,
    )

    return [case1, case2, case3, case4, case5]
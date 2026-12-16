import re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
FILES = {"Class A": BASE_DIR / "class_a.csv", "Class B": BASE_DIR / "class_b.csv"}
REQUIRED_COLUMNS = ("Roll No", "Name", "Marks", "Place", "Phone")


def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def similarity(left, right):
    left = normalize(left)
    right = normalize(right)
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def load_students():
    students = []
    for class_name, file_path in FILES.items():
        frame = pd.read_csv(file_path)
        missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
        if missing:
            raise ValueError(f"{file_path.name} is missing columns: {', '.join(missing)}")

        for _, row in frame.iterrows():
            student = {
                "Class": class_name,
                "Roll No": str(int(float(row["Roll No"]))),
                "Name": str(row["Name"]).strip(),
                "Marks": str(int(float(row["Marks"]))),
                "Place": str(row["Place"]).strip(),
                "Phone": str(row["Phone"]).strip(),
            }
            students.append(student)
    return students


STUDENTS = load_students()


KEYWORDS = (
    "above", "address", "all", "average", "below", "best", "both", "bottom",
    "class", "count", "detail", "each", "from", "greater", "highest",
    "individually", "list", "location", "lowest", "mark", "marks", "maximum",
    "mean", "minimum", "mobile", "number", "percentage", "percent", "phone",
    "place", "roll", "score", "separate", "separately", "student", "students",
    "sum", "together", "total", "top", "topper", "under", "where",
)


def canonicalize_question(question):
    aliases = {
        "ech": "each",
        "clss": "class",
        "cls": "class",
        "clas": "class",
        "seperatly": "separately",
        "seperately": "separately",
        "tatal": "total",
        "totl": "total",
        "mrks": "marks",
        "avrage": "average",
        "higest": "highest",
        "highst": "highest",
        "lowest": "lowest",
        "studnts": "students",
    }
    words = []
    for word in normalize(question).split():
        if word in aliases:
            words.append(aliases[word])
            continue
        matches = (
            (SequenceMatcher(None, word, keyword).ratio(), keyword)
            for keyword in KEYWORDS
        )
        ratio, keyword = max(matches)
        words.append(keyword if len(word) >= 3 and ratio >= 0.82 else word)
    return " ".join(words)


def get_scope(question):
    normalized = canonicalize_question(question)
    if "class a" in normalized or "classa" in normalized:
        return [student for student in STUDENTS if student["Class"] == "Class A"], "Class A"
    if "class b" in normalized or "classb" in normalized:
        return [student for student in STUDENTS if student["Class"] == "Class B"], "Class B"
    return STUDENTS, "Both classes"


def find_students(question):
    normalized = canonicalize_question(question)
    matches = []

    for student in STUDENTS:
        name = normalize(student["Name"])
        if name and name in normalized:
            matches.append(student)
            continue

        best_name_ratio = max(
            similarity(word, student["Name"])
            for word in normalized.split()
        )
        if best_name_ratio >= 0.82:
            matches.append(student)

    if matches:
        return matches

    roll_match = re.search(
        r"\broll(?:\s*(?:no|number))?\s*(?:is|=|:)?\s*(\d+)\b",
        normalized,
    )
    if roll_match:
        roll = str(int(roll_match.group(1)))
        return [student for student in STUDENTS if student["Roll No"] == roll]

    return []


def field_alias(question):
    normalized = canonicalize_question(question)
    if "roll" in normalized:
        return "Roll No"
    if any(word in normalized.split() for word in ("phone", "mobile")):
        return "Phone"
    if re.search(r"\b(?:number|no)\b", normalized):
        return "Phone"
    if any(word in normalized.split() for word in ("mark", "marks", "score", "scored")):
        return "Marks"
    if any(word in normalized.split() for word in ("place", "location", "where", "from", "live", "address")):
        return "Place"
    if any(word in normalized.split() for word in ("detail", "details", "about")):
        return "All"
    return "Name"


def format_student(student, field=None):
    if field and field != "All":
        return f"{student['Name']} ({student['Class']}): {field} = {student[field]}"

    details = ", ".join(
        f"{column}: {student[column]}"
        for column in REQUIRED_COLUMNS
    )
    return f"{student['Class']} - {details}"


def average(group):
    return sum(int(student["Marks"]) for student in group) / len(group)


def answer_question(question):
    normalized = canonicalize_question(question)
    candidates, scope_name = get_scope(question)
    if not candidates:
        return "I don't know based on the available student data."

    if normalized in ("exit", "quit", "bye"):
        return None

    compare_classes = (
        "average" in normalized
        and (
            "compare" in normalized
            or "which class" in normalized
            or "between classes" in normalized
        )
    )
    if compare_classes:
        class_a = [student for student in STUDENTS if student["Class"] == "Class A"]
        class_b = [student for student in STUDENTS if student["Class"] == "Class B"]
        average_a = average(class_a)
        average_b = average(class_b)
        higher = "Class A" if average_a >= average_b else "Class B"
        return (
            f"{higher} has the higher average: "
            f"Class A = {average_a:.2f}, Class B = {average_b:.2f}."
        )

    if "average" in normalized or "mean" in normalized.split():
        requests_each = (
            "class" in normalized
            and any(word in normalized.split() for word in ("each", "separate", "separately", "individually"))
        )
        requests_both = "class" in normalized and "and" in normalized
        if requests_each or requests_both:
            results = []
            for class_name in ("Class A", "Class B"):
                group = [student for student in STUDENTS if student["Class"] == class_name]
                results.append(f"{class_name}: {average(group):.2f}")
            return "Average marks - " + "; ".join(results)

        return f"Average marks for {scope_name}: {average(candidates):.2f}"

    if "total" in normalized or "sum" in normalized:
        requests_each = (
            "class" in normalized
            and any(word in normalized.split() for word in ("each", "separate", "separately", "individually"))
        )
        requests_both = "class" in normalized and "and" in normalized
        if requests_each or requests_both:
            results = []
            for class_name in ("Class A", "Class B"):
                group = [student for student in STUDENTS if student["Class"] == class_name]
                total = sum(int(student["Marks"]) for student in group)
                results.append(f"{class_name}: {total}")
            return "Total marks - " + "; ".join(results)

        total = sum(int(student["Marks"]) for student in candidates)
        return f"Total marks for {scope_name}: {total}"

    above_match = re.search(
        r"(?:above|over|greater than|more than|at least)\s*(\d+)",
        normalized,
    )
    below_match = re.search(
        r"(?:below|under|less than|at most)\s*(\d+)",
        normalized,
    )

    if "percentage" in normalized or "percent" in normalized:
        if above_match:
            threshold = int(above_match.group(1))
            matches = [student for student in candidates if int(student["Marks"]) > threshold]
            percentage = len(matches) * 100 / len(candidates)
            return (
                f"{percentage:.2f}% of {scope_name} ({len(matches)} of {len(candidates)}) "
                f"scored above {threshold}."
            )
        if below_match:
            threshold = int(below_match.group(1))
            matches = [student for student in candidates if int(student["Marks"]) < threshold]
            percentage = len(matches) * 100 / len(candidates)
            return (
                f"{percentage:.2f}% of {scope_name} ({len(matches)} of {len(candidates)}) "
                f"scored below {threshold}."
            )

    if ("how many" in normalized or "count" in normalized) and above_match:
        threshold = int(above_match.group(1))
        count = sum(int(student["Marks"]) > threshold for student in candidates)
        return f"{count} students in {scope_name} scored above {threshold}."

    if ("how many" in normalized or "count" in normalized) and below_match:
        threshold = int(below_match.group(1))
        count = sum(int(student["Marks"]) < threshold for student in candidates)
        return f"{count} students in {scope_name} scored below {threshold}."

    if above_match:
        threshold = int(above_match.group(1))
        matches = [student for student in candidates if int(student["Marks"]) > threshold]
        if matches:
            return "\n".join(format_student(student, "Marks") for student in matches)
        return f"No students in {scope_name} scored above {threshold}."

    if below_match:
        threshold = int(below_match.group(1))
        matches = [student for student in candidates if int(student["Marks"]) < threshold]
        if matches:
            return "\n".join(format_student(student, "Marks") for student in matches)
        return f"No students in {scope_name} scored below {threshold}."

    top_match = re.search(r"(?:top|best)\s*(\d+)", normalized)
    if top_match:
        count = int(top_match.group(1))
        ranked = sorted(candidates, key=lambda student: int(student["Marks"]), reverse=True)[:count]
        return "\n".join(format_student(student, "Marks") for student in ranked)

    if "highest" in normalized or "topper" in normalized or "maximum" in normalized:
        highest = max(int(student["Marks"]) for student in candidates)
        toppers = [student for student in candidates if int(student["Marks"]) == highest]
        return "\n".join(format_student(student, "Marks") for student in toppers)

    if "lowest" in normalized or "bottom" in normalized or "minimum" in normalized:
        lowest = min(int(student["Marks"]) for student in candidates)
        bottom = [student for student in candidates if int(student["Marks"]) == lowest]
        return "\n".join(format_student(student, "Marks") for student in bottom)

    if "how many" in normalized or "count" in normalized:
        if "student" in normalized:
            return f"{scope_name} has {len(candidates)} students."

    if "list" in normalized and "student" in normalized:
        lines = [format_student(student) for student in candidates]
        return "\n".join(lines)

    if ("list" in normalized and "name" in normalized) or (
        "name" in normalized and "all" in normalized
    ):
        names = [student["Name"] for student in candidates]
        return ", ".join(names)

    place_match = re.search(r"(?:from|in|at)\s+([a-z]+(?:\s+[a-z]+)*)", normalized)
    if place_match:
        place = place_match.group(1).strip()
        matches = []
        for student in candidates:
            normalized_place = normalize(student["Place"])
            if normalized_place == place or place in normalized_place or similarity(place, normalized_place) >= 0.82:
                matches.append(student)
        if matches:
            return "\n".join(format_student(student) for student in matches)

    matches = find_students(question)
    if matches:
        matches = [student for student in matches if student in candidates]
        if matches:
            field = field_alias(question)
            return "\n".join(format_student(student, field) for student in matches)

    if "roll" in normalized:
        roll_numbers = re.findall(r"\b\d+\b", normalized)
        if roll_numbers:
            roll = str(int(roll_numbers[-1]))
            matches = [student for student in candidates if student["Roll No"] == roll]
            if matches:
                return "\n".join(format_student(student) for student in matches)

    if "student data" in normalized or "all details" in normalized:
        return "\n".join(format_student(student) for student in candidates)

    return "I don't know based on the available student data."


def main():
    print("Total students loaded:", len(STUDENTS))
    print("\nStudent Bot - type 'exit' to stop")
    while True:
        question = input("\nYou: ").strip()
        if not question:
            continue
        answer = answer_question(question)
        if answer is None:
            break
        print("Bot:", answer)


if __name__ == "__main__":
    main()

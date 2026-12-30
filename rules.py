"""Answer common questions with scoped policy text, never a personal ruling."""
import re

from knowledge import KB

ENTRIES = {s.id: s for s in KB.verified}
QUESTIONS = {s.question.casefold().rstrip("?!."): s for s in KB.verified}


CLARIFICATIONS = {
    "fees": "Which programme and year are you asking about? Do you need the amount, deadline or late fee?",
    "timings": "Which timings do you need — classes, the library, the canteen or office phone hours?",
    "faculty": "Which faculty directory would you like to see — B.Tech CSE, Electronics or another department?",
    "eligibility": "Which programme are you applying for?",
    "placements": "Which programme or school do you want placement information for?",
}

SHORTCUTS = {
    "btech branches": 16, "b tech branches": 16, "b.tech branches": 16,
    "btech courses": 16, "btech details": 16, "engineering branches": 16,
    "bca eligibility": 18, "bba eligibility": 19, "admission notices": 21,
    "scholarships": 25, "college address": 29, "vips address": 29,
    "contact details": 30, "office phone hours": 30,
}


def local_answer(question: str) -> str | None:
    return local_result(question)[0]


def local_result(question: str) -> tuple[str | None, list[int]]:
    text = " ".join(question.casefold().replace("’", "'").split()).rstrip("?!.")
    if entry := QUESTIONS.get(text):
        return entry.text, [entry.id]

    if number := SHORTCUTS.get(text):
        return ENTRIES[number].text, [number]

    # Avoid answering just one part of a mixed request.
    # Supporting context about a certificate is part of the attendance question.
    request = re.sub(r"\band i have a medical certificate\b", "", text)
    if re.search(r"\b(?:and|also|plus|aur)\b|[?;]|\s[&+]\s", request):
        return None, []
    if re.fullmatch(
        r"(?:(?:what(?: is|'s) (?:the )?)?(?:last date to pay|deadline for|due date for)|"
        r"when (?:are|is|do i pay|should i pay)) (?:my |the )?"
        r"(?:b\.?tech|bca|bba|mca) (?:semester )?fees?(?: due)?", text
    ):
        return ("Check the latest fee notice for your programme, year and batch. "
                "The reviewed notice does not specify a current deadline for your batch. "
                "See the VIPS fee structure page."), [10]
    # Route to the published rule rather than interpreting a student's percentages.
    if re.search(r"\b(att[ae]nd[ae]nce|attndance|condonation)\b", text):
        if re.search(r"placement|athlete|scholarship|fees?|where|submit|signs|when are|library|canteen|hostel", text):
            return None, []
        return f"{ENTRIES[1].text} {ENTRIES[2].text}", [1, 2]
    if re.search(r"\b(re-?checking|re-?valuation|reval)\b", text):
        if not re.search(r"cost|fee|marks appear|when are|and how", text):
            return ENTRIES[4].text, [4]
    if re.search(r"\b(late|lait|penalty|fine)\b", text) and "fee" in text:
        if not re.search(r"library|hostel|online|upi|cap|deadline|when must", text):
            return ENTRIES[11].text, [11]
    if text in {"what are the college timings", "class timings", "when do classes start"}:
        return ENTRIES[5].text, [5]
    if (re.search(r"\b(holiday|holidays|teaching day|class on|classes on)\b", text)
            and not re.search(r"library|canteen|exam|principal|announce|timings|hours", text)):
        return ("Check your batch timetable for teaching days and weekly holidays. "
                "The 2026–27 calendar lists five teaching days per week but does not specify "
                "a fixed day off for all batches. Saturday classes may address admission delays."), [5, 6]
    if text in {"when are the midsem exams",
                "when are the mid-semester exams held", "when are the exams"}:
        return ENTRIES[3].text, [3]
    if text in {"is there a hostel facility", "what is the hostel fee", "hostle hai kya"}:
        return ENTRIES[7].text, [7]
    if text in {"what are the canteen timings", "how do i pay at the canteen",
                "can i pay at the canteen with cash", "is the canteen open on sunday"}:
        return ENTRIES[8].text, [8]
    if text in {"what are the library hours", "is the library open on sunday",
                "is the library open on saturdays", "lib timings pls"}:
        return ENTRIES[9].text, [9]
    if text in {"by when do i have to pay the semester fees", "fees kab tak bharni hai"}:
        return ENTRIES[10].text, [10]
    return None, []

# VIPS FAQ knowledge base

Edit [knowledge_base.json](knowledge_base.json) to update campus facts. Restart the app after editing.

To read the text supplied to Gemini, run `python -c "from knowledge import KB; print(KB.render())"` in the project environment.

## Review of original entries 1–11 · 30 December 2026

**The original entries are unsuitable as universal student guidance.** This review documents published evidence. The running bot uses the revised guidance in the JSON file. The original claims below are retained for comparison. Missing public evidence does not prove a facility or local rule does not exist.

The [revised GGSIPU Ordinance 11, effective from 2023–24](https://ipu.ac.in/Pubinfo2024/ntchord11150124.pdf) covers semester-based degrees and diplomas except where a separate ordinance applies. Check the student's programme, cohort, applicable regulatory requirements and current notices before making eligibility decisions.

### Attendance and examinations

| ID | Original claim | Finding and guidance |
|---|---|---|
| 1 | Every subject needs 75% attendance for midsems. | **Scope mismatch.** Clause 9.1 uses 75% across the semester's courses in aggregate. It addresses term-end eligibility and permits additional programme requirements. The [VIPS economics school](https://www.vips.edu/vse/rules_and_regulations) lists 75% but does not establish a per-subject midsem cutoff. Ask for the programme's internal-exam notice. |
| 2 | Above 65% and below 75% qualifies for a medical condonation request. | **Conflicts with the general rule.** Under clause 9.1, an affiliated institute's principal or director may excuse a shortage of up to five percentage points for recorded reasons. Below 70% aggregate, the general rule bars term-end participation. At 70% to below 75%, approval remains discretionary. The clause does not specify a universal medical-certificate procedure. |
| 3 | Midsems in week 8 and finals in the last two weeks. | **Partly supported.** The [2026–27 calendar](https://www.ipu.ac.in/Pubinfo2026/nt010620261113.pdf), page 3, note d, reserves week 8 for centralized undergraduate minor exams. A second minor, if needed, is scheduled by the dean. The published windows including preparatory leave are 7 Dec 2026–3 Jan 2027 and 24 May–20 Jun 2027. Use the relevant programme date sheet for actual exams. A universal final fortnight is unsupported. |
| 4 | Revaluation within seven days. | **Procedure mismatch.** Clause 11.2 and the [5 February 2024 examination notice](https://ipu.ac.in/Pubinfo2024/nt050224500%20%283%29.pdf) allow two weeks from the declaration date printed on the result PDF for paid **rechecking** of relevant term-end scripts. This checks marking completeness and totals. It does not establish a full reassessment deadline. Confirm the specific procedure before advising a student. |

### Classes and facilities

| ID | Original claim | Finding and guidance |
|---|---|---|
| 5 | Two fixed batch schedules, 9 AM–5 PM. | **Unverified.** The [university calendar](https://www.ipu.ac.in/acadcalendar.php) specifies five teaching days but gives no VIPS section times. The [VIPS contact page](https://www.vips.edu/contact-us) lists phone hours. Check the current batch timetable for classes. |
| 6 | Saturday–Sunday or Sunday–Monday always off. | **Unverified.** The 2026–27 calendar, page 3, note c, permits Saturday teaching arrangements if admissions are delayed. It does not assign weekly holidays to VIPS batches. Check the applicable timetable and exceptions. |
| 7 | VIPS has no hostel. | **Unconfirmed campus-wide.** [VSET's accommodation guidance](https://learn.engineering.vips.edu/answers/learn-hostel-and-accommodation-delhi-after-12th-in-delhi) describes external arrangements and directs students to verify availability with VIPS. A missing listing does not establish a campus-wide prohibition. |
| 8 | Canteen open Monday–Saturday, 9 AM–5 PM, prepaid. | **Unverified.** No official operating schedule or payment policy was located in the reviewed [campus information](https://www.vips.edu/site-map). Obtain a dated canteen notice before asserting opening status or payment options. |
| 9 | Library open Monday–Saturday, 9 AM–5 PM. | **Partly supported.** The [VSIT library page](https://www.vips.edu/vsit/infrastructure/library) confirms the facility. It does not establish these hours. Obtain the relevant library's current schedule. |

### Fees

The [VIPS fee structure page](https://www.vips.edu/admissions/fee_structure) linked this [3 August 2026 fee notice](https://firebasestorage.googleapis.com/v0/b/vips-website-88a23.appspot.com/o/VIPS%2Fadmission%2F3I5vvOQBdadvjP3FKoVg.pdf?alt=media&token=4a8d15ad-d846-4a48-abe5-de2cff9a2936) when reviewed. It concerns students in years 2–5 with outstanding 2026–27 fees. The dates below are historical.

| ID | Original claim | Finding and guidance |
|---|---|---|
| 10 | Fees due on the first of every semester's first month. | **Not universal.** The notice set 18 August 2026 as the payment deadline for the specified students. Ask for admission year, programme and the applicable notice. |
| 11 | ₹100 per day after the deadline. | **Conflicting example.** The notice specified ₹50 per **working day** through 15 September 2026. It did not establish a rate beyond that date. Do not extrapolate either rate or calculate a fine from calendar days alone. |

### Implementation impact

The app now preserves IDs 1–11 as reviewed answers. It explains the general eligibility rule without making individual decisions, distinguishes rechecking from revaluation and limits dated examples to their stated periods. Class and facility hours remain unconfirmed. Automatic fee calculations have been removed.

For missing notices, the [VIPS contact office](https://www.vips.edu/contact-us) publishes vipsedu@vips.edu and +91 11 27341019.

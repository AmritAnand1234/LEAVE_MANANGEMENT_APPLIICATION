from pptx import Presentation
from pptx.util import Inches, Pt


SLIDES = [
    ("Leave Manager", "Employee Leave Management System\nPython Flask + SQLite3"),
    ("Problem Statement", "Organizations need a controlled, transparent process for applying for and approving employee leave."),
    ("Proposed Solution", "A role-based web system where employees apply for leave and managers approve or reject requests with balance validation."),
    ("Technology and Architecture", "Flask • Flask-WTF • Werkzeug\nSQLite3 • Jinja2 • Bootstrap • JavaScript\nRoute, database, utility, and template separation"),
    ("Key Features and Working", "Secure login • Account lockout • Leave history • Sunday exclusion • Overlap checks • Manager approvals • Automatic balance deduction"),
    ("Database and Leave Logic", "users: accounts and balances\nleave_requests: applications and review status\nInclusive date count excluding Sundays\nApprove in one SQLite transaction"),
    ("Conclusion and Future Scope", "A complete, responsive and working leave management solution.\nFuture: email notifications, leave types, reporting and department workflows."),
]


def build_presentation():
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)

    for title, body in SLIDES:
        slide = presentation.slides.add_slide(presentation.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
        for paragraph in slide.placeholders[1].text_frame.paragraphs:
            paragraph.font.size = Pt(22)

    presentation.save("Leave_Manager_Presentation.pptx")


if __name__ == "__main__":
    build_presentation()

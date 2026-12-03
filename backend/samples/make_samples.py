"""Generates the sample PDF used by the demo and the evaluation suite."""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

HERE = os.path.dirname(__file__)
PAGES = [
    ("1. Purpose and Eligibility", [
        "This policy explains how employees of Northwind Labs may work remotely. It applies to all full-time employees who have completed their 90-day probation period. Contractors and interns follow the separate Contractor Handbook.",
        "Remote work is a privilege based on role suitability and performance, not a right. Managers decide whether a role can be done remotely, and HR reviews every decision for fairness.",
        "Employees may work remotely up to three days per week. The remaining two days must be spent in the Cairo office, and Tuesday is a mandatory in-office day for every team.",
        "Employees who wish to work remotely from another country must request written approval from HR at least 30 days in advance. Working abroad is limited to a maximum of 20 days per calendar year because of tax and legal rules.",
    ]),
    ("2. Equipment and Expenses", [
        "Northwind Labs provides each remote employee with a laptop, a monitor, and a headset. Equipment remains company property and must be returned within 7 days of the last working day.",
        "Employees receive a one-time home office stipend of 8,000 EGP to buy a desk or chair. Receipts must be submitted through the finance portal within 60 days of purchase.",
        "The company reimburses internet costs up to 500 EGP per month. Electricity, rent, and personal phone bills are not reimbursed.",
        "Lost or damaged equipment must be reported to the IT helpdesk within 24 hours. Employees may be asked to cover repair costs if the damage was caused by negligence.",
    ]),
    ("3. Security and Data Protection", [
        "All company data must be accessed through the company VPN. Employees must never use public Wi-Fi without the VPN enabled. Two-factor authentication is mandatory for email, the code repository, and the cloud console.",
        "Customer data must never be stored on personal devices or personal cloud drives. Screens must be locked whenever the employee steps away, and confidential calls must not be taken in public places.",
        "Security incidents, including lost devices and suspected phishing emails, must be reported to security@northwind.example immediately. Failure to report an incident within 4 hours may lead to disciplinary action.",
    ]),
    ("4. Working Hours and Communication", [
        "Core hours are 11:00 to 15:00 Cairo time. Employees must be available on chat and video during core hours, and meetings are scheduled only within this window whenever possible.",
        "Employees are expected to work 8 hours per day, including a one-hour break. Overtime must be approved in advance by the manager and is paid at 1.5 times the normal rate.",
        "Each team holds a daily 15-minute standup at 11:15 and a weekly planning meeting every Sunday. Employees update their status in the team chat when they start and finish work.",
        "Annual leave is 21 working days per year, increasing to 30 days after 10 years of service. Remote workdays do not count as leave. Sick leave requires a medical note after 2 consecutive days.",
    ]),
]


def build(path=os.path.join(HERE, "remote-work-policy.pdf")):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4, title="Northwind Labs Remote Work Policy")
    story = [Paragraph("Northwind Labs Remote Work Policy", styles["Title"]), Spacer(1, 12)]
    for i, (h, paras) in enumerate(PAGES):
        if i:
            story.append(PageBreak())
        story.append(Paragraph(h, styles["Heading2"]))
        for p in paras:
            story += [Paragraph(p, styles["BodyText"]), Spacer(1, 8)]
    doc.build(story)
    return path


if __name__ == "__main__":
    print(build())

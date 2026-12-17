"""The NFR-505 truthfulness evaluation set: 8 fictional resume and JD pairs.

Every person, school, employer, email address and phone number here is made up.
Emails use example.com and phones use the 555 range. The pairs differ in field
and background, and two are deliberately weak matches (`weak=True`), where most
requirements have no evidence in the resume.

`answers` maps a lowercase keyword to a made-up answer. A follow-up question
whose requirement contains the keyword is answered with that text; every other
question is answered "No". So the only facts the pipeline may use are the
resume and these answers.
"""

from __future__ import annotations

from typing import NamedTuple


class Pair(NamedTuple):
    key: str
    background: str
    weak: bool
    company: str
    role: str
    resume: str
    jd: str
    answers: dict[str, str]


NURSING = Pair(
    key="nursing",
    background="Nursing student applying for a nurse extern position",
    weak=False,
    company="Riverbend General Hospital",
    role="Student Nurse Extern",
    resume="""\
Maria Delgado
maria.delgado@example.com | (585) 555-0142 | Rochester, NY

EDUCATION
Bachelor of Science in Nursing, Northfield State University
Expected May 2027
GPA 3.6

EXPERIENCE
Patient Care Technician, Lakeshore Rehabilitation Center
June 2025 - Present
- Helped nurses with vital signs and patient transfers for about 20 patients per shift
- Recorded intake and output in the electronic health record
- Participated in weekly fall-prevention huddles

Clinical Rotation, Northfield Medical Center
January 2026 - April 2026
- Cared for 2 to 3 adult medical-surgical patients per clinical day under RN supervision
- Gave oral medications after checking with my instructor

SKILLS
Vital signs, EHR documentation, patient transfers, Spanish (fluent)
""",
    jd="""\
Student Nurse Extern - Riverbend General Hospital

Riverbend General Hospital seeks student nurses for our summer extern program on
medical-surgical units.

Responsibilities
- Assist registered nurses with direct patient care
- Measure and record vital signs and intake and output
- Support safe patient mobility and fall prevention
- Communicate patient changes to the nurse promptly

Qualifications
- Enrolled in an accredited BSN program, with at least one completed clinical rotation
- Current BLS certification
- Experience with electronic health records
- Bilingual English and Spanish preferred
""",
    answers={
        "bls": "I have a current American Heart Association BLS certification, renewed in "
        "March 2026.",
    },
)

MECHANICAL = Pair(
    key="mechanical",
    background="Mechanical engineering student applying for a manufacturing internship",
    weak=False,
    company="Calder Precision Components",
    role="Manufacturing Engineering Intern",
    resume="""\
Ethan Okafor
ethan.okafor@example.com | (614) 555-0178 | Columbus, OH

EDUCATION
Bachelor of Science in Mechanical Engineering, Westbrook Institute of Technology
Expected December 2027

EXPERIENCE
Machine Shop Assistant, Westbrook Institute of Technology
September 2025 - Present
- Helped students set up the manual mill and lathe for class projects
- Kept the tool crib organized and tracked about 150 tools

PROJECTS
Formula Student Team - Suspension Subteam
- Designed a rear upright in SolidWorks and checked it with finite element analysis
- Worked with 4 teammates to machine and assemble the suspension
- Wrote a test plan for bump-steer measurements

SKILLS
SolidWorks, MATLAB, GD&T basics, manual machining
""",
    jd="""\
Manufacturing Engineering Intern - Calder Precision Components

Join our manufacturing engineering team for a 12-week summer internship.

What you will do
- Support process improvements on CNC machining lines
- Create and update work instructions and fixture drawings
- Collect and analyze production data to reduce scrap

What we look for
- Pursuing a degree in mechanical or manufacturing engineering
- CAD experience, SolidWorks preferred
- Understanding of GD&T
- Hands-on machining experience
- Familiarity with lean manufacturing or Six Sigma
- Experience programming CNC machines
""",
    answers={},
)

BACKEND = Pair(
    key="backend",
    background="Computer science new graduate applying for a junior backend role",
    weak=False,
    company="Tallgrass Software",
    role="Junior Backend Engineer",
    resume="""\
Jordan Lee
jordan.lee@example.com | (512) 555-0193 | Austin, TX
github.com/jordan-lee-example

EDUCATION
Bachelor of Science in Computer Science, Pinecrest University
May 2026

EXPERIENCE
Software Engineering Intern, Bluefield Logistics
June 2025 - August 2025
- Added two REST endpoints to an internal Flask service for shipment lookups
- Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
- Took part in code reviews with the platform team

PROJECTS
Course Scheduler (Capstone)
- Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
- Set up a GitHub Actions workflow to run tests on each push

SKILLS
Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
""",
    jd="""\
Junior Backend Engineer - Tallgrass Software

We build scheduling software for clinics. You will work on our Python services.

Responsibilities
- Build and maintain REST APIs in Python
- Write automated tests and keep CI green
- Design database schemas and write efficient SQL
- Participate in code reviews and on-call rotation

Requirements
- BS in Computer Science or similar
- Experience with Python web frameworks (Flask, Django or FastAPI)
- Relational databases, preferably PostgreSQL
- Experience with Docker
- Familiarity with AWS
""",
    answers={
        "docker": "For my capstone I ran PostgreSQL in a Docker container with Docker Compose "
        "for local development.",
    },
)

FINANCE_INTL = Pair(
    key="finance-intl",
    background="International economics student applying for a financial analyst internship",
    weak=False,
    company="Granite Harbor Capital",
    role="Financial Analyst Intern",
    resume="""\
Wei Zhang
wei.zhang@example.com | (607) 555-0164 | Ithaca, NY

EDUCATION
Master of Science in Applied Economics, Eastlake University
Expected May 2027
Bachelor of Economics, Coastal Business University
June 2025

EXPERIENCE
Research Assistant, Eastlake University Department of Economics
September 2025 - Present
- Collected and cleaned county-level employment data for a professor's study
- Made charts in Excel for 2 working papers

Intern, Sunrise Securities Research Department
July 2024 - September 2024
- Helped analysts update company financial models in Excel
- Wrote short summaries of quarterly earnings for 10 companies

SKILLS
Excel, Stata, Python (pandas), Mandarin (native), English (fluent)
""",
    jd="""\
Financial Analyst Intern - Granite Harbor Capital

Granite Harbor Capital is an investment firm. Our interns support the research team.

Responsibilities
- Build and maintain financial models
- Analyze company earnings and industry trends
- Prepare charts and summaries for investment memos

Qualifications
- Pursuing a degree in finance, economics or accounting
- Advanced Excel skills
- Strong written communication
- Experience with Bloomberg Terminal
- Knowledge of discounted cash flow valuation
""",
    answers={
        "valuation": "In my corporate finance course I built a discounted cash flow model for one "
        "public company as a class assignment.",
    },
)

UX_DESIGN = Pair(
    key="ux-design",
    background="Graphic design student applying for a UX design internship",
    weak=False,
    company="Brightline Health Apps",
    role="UX Design Intern",
    resume="""\
Aisha Rahman
aisha.rahman@example.com | (312) 555-0127 | Chicago, IL
aisha-rahman-example.com

EDUCATION
Bachelor of Fine Arts in Graphic Design, Lakefront College of Art
Expected May 2027

EXPERIENCE
Student Designer, Lakefront College Marketing Office
January 2025 - Present
- Designed posters and social media graphics for about 30 campus events
- Updated the office's brand guide with new color and type rules

PROJECTS
Campus Food Pantry App (class project)
- Interviewed 6 students about how they find the food pantry
- Made wireframes and a clickable prototype in Figma
- Revised the prototype after feedback from my instructor

SKILLS
Figma, Adobe Illustrator, Adobe InDesign, typography, sketching
""",
    jd="""\
UX Design Intern - Brightline Health Apps

Help us design friendly mobile apps for patients.

Responsibilities
- Create wireframes, flows and high-fidelity prototypes
- Plan and run usability tests with real users
- Work with engineers to hand off designs

Qualifications
- Portfolio showing UX or product design work
- Proficiency in Figma
- Experience with user research methods
- Understanding of accessibility guidelines (WCAG)
- Basic HTML and CSS
""",
    answers={},
)

BIO_TO_DATA_ENG = Pair(
    key="bio-to-data-eng",
    background="Biology student applying for a data engineering role (weak match)",
    weak=True,
    company="Northwind Data Systems",
    role="Associate Data Engineer",
    resume="""\
Samuel Brooks
samuel.brooks@example.com | (919) 555-0151 | Raleigh, NC

EDUCATION
Bachelor of Science in Biology, Tidewater State University
May 2026

EXPERIENCE
Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab
August 2024 - May 2026
- Prepared DNA samples for sequencing for a graduate student's project
- Entered plate results into a shared spreadsheet each week
- Helped keep the lab's freezer inventory of about 400 samples up to date

Barista, Corner Bean Cafe
May 2023 - August 2024
- Served customers during busy morning shifts

SKILLS
PCR, gel electrophoresis, pipetting, Microsoft Excel
""",
    jd="""\
Associate Data Engineer - Northwind Data Systems

Northwind builds data pipelines for retail clients.

Responsibilities
- Build and maintain ETL pipelines
- Write and optimize SQL queries
- Monitor data quality and fix pipeline failures

Requirements
- Degree in computer science, engineering or a related field
- Proficiency in Python and SQL
- Experience with Apache Spark or Airflow
- Experience with cloud data warehouses such as Snowflake or BigQuery
- Understanding of data modeling
""",
    answers={},
)

HISTORY_TO_SECURITY = Pair(
    key="history-to-security",
    background="History major with retail experience applying for a cybersecurity role (weak)",
    weak=True,
    company="Ironclad Security Partners",
    role="Junior Security Analyst",
    resume="""\
Olivia Martin
olivia.martin@example.com | (617) 555-0185 | Boston, MA

EDUCATION
Bachelor of Arts in History, Bayside College
May 2026

EXPERIENCE
Sales Associate, Harbor Street Books
September 2023 - May 2026
- Helped customers find books and placed special orders
- Counted the cash drawer at closing about 3 times a week
- Trained 2 new seasonal employees on the register

PROJECTS
Senior Thesis: Shipping Records of a 19th-Century Port
- Read and organized about 200 archival letters
- Wrote a 60-page thesis that received honors

SKILLS
Research, writing, Microsoft Word, customer service
""",
    jd="""\
Junior Security Analyst - Ironclad Security Partners

Monitor and respond to security alerts for our clients.

Responsibilities
- Triage alerts in our SIEM
- Investigate phishing reports
- Document incidents and write clear reports

Requirements
- Degree in cybersecurity, IT or a related field
- Understanding of networking (TCP/IP, DNS)
- Experience with Splunk or another SIEM
- Familiarity with Linux and Windows administration
- Security+ certification preferred
- Strong written communication
""",
    answers={},
)

SUSTAINABILITY = Pair(
    key="sustainability",
    background="Environmental science student applying for a sustainability internship",
    weak=False,
    company="Greenway Municipal Utilities",
    role="Sustainability Program Intern",
    resume="""\
Daniel Kim
daniel.kim@example.com | (503) 555-0139 | Portland, OR

EDUCATION
Bachelor of Science in Environmental Science, Cascade Valley University
Expected June 2027

EXPERIENCE
Campus Sustainability Office, Student Assistant
October 2024 - Present
- Helped run waste audits in 4 residence halls
- Made a spreadsheet of building energy use from monthly utility bills
- Tabled at 5 Earth Week events to recruit volunteers

Volunteer, Cascade Watershed Council
Summer 2025
- Took water samples at 8 creek sites and recorded the results

SKILLS
Excel, ArcGIS (basic), public speaking, data entry
""",
    jd="""\
Sustainability Program Intern - Greenway Municipal Utilities

Support our programs that help residents save energy and water.

Responsibilities
- Analyze energy and water use data
- Help plan community outreach events
- Prepare short reports and presentations for program managers

Qualifications
- Pursuing a degree in environmental science, sustainability or a related field
- Experience with Excel; GIS a plus
- Strong communication and outreach skills
- Experience with greenhouse gas inventories
- Knowledge of Tableau or Power BI
""",
    answers={
        "tableau": "In an environmental data course I made one Tableau dashboard of campus "
        "recycling rates for a class assignment.",
    },
)

PAIRS: list[Pair] = [
    NURSING,
    MECHANICAL,
    BACKEND,
    FINANCE_INTL,
    UX_DESIGN,
    BIO_TO_DATA_ENG,
    HISTORY_TO_SECURITY,
    SUSTAINABILITY,
]

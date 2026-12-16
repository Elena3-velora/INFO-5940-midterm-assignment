"""A made-up job description for the opt-in smoke check (Unit 2 Step 17).

Entirely fictional, like `sample_resume.py`: the company, the team and the
posting do not exist. No real posting text appears here, and none ever should --
this file is committed, and NFR-101 keeps real JD text out of the repository as
firmly as it keeps it off disk at runtime.

The JD is written to exercise all three match statuses against
`SAMPLE_RESUME`, whose SKILLS line is exactly
*Python, SQL, R, Tableau, pandas, scikit-learn, Git* and nothing else:

* `found`              -- Python, SQL, and building dashboards, all of which the
                          resume evidences in the Finger Lakes bullets and the
                          Transit Delay Tracker project.
* `needs_confirmation` -- presenting to senior stakeholders. The resume says
                          "a committee of 9 staff", which is presenting to *a*
                          group but says nothing about seniority, so the
                          evidence is real but partial.
* `not_found`          -- **AWS** and **Docker**. Neither word appears anywhere
                          in the resume, which is what the team asked for: at
                          least one skill the resume does not show. These are
                          the clean gaps the follow-up questions must find.

The whole point of asking for a skill the resume does not show is that a gap
with no question is a visible failure of MI-10. If the JD only listed things the
resume evidences, the questions flow would correctly do nothing, and a run that
does nothing cannot tell us whether it works.
"""

SAMPLE_JD = """\
Data Analyst, Reporting and Insights
Lakeside Mutual Insurance - Rochester, NY (hybrid)

About the role
Our Reporting and Insights team turns claims and policy data into the numbers
the business actually plans against. You will own a handful of recurring
reports end to end and help us move them off spreadsheets.

What you will do
- Write and tune SQL against our claims warehouse
- Build and maintain Python data pipelines that run on a schedule
- Build dashboards that non-technical managers can read without training
- Present monthly findings to senior stakeholders, including directors
- Help migrate our reporting jobs to AWS
- Package analysis environments with Docker so results reproduce

What we are looking for
- Comfort with SQL and Python for data work
- Experience building dashboards for a non-technical audience
- Confidence presenting results to senior stakeholders
- Exposure to AWS, particularly S3 and Redshift
- Familiarity with Docker
- A degree in a quantitative or information field, or equivalent experience
"""

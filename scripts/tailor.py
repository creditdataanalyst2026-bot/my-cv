"""The job-application agent.

Reads cv.json and a job ad, asks a free model for a tailored CV, cover letter and
fit report, checks the answer for invented facts, and writes application.md.
Names, dates and education are copied by code from cv.json, never by the model.

Runs in the "Tailor my application" workflow. Inputs come from environment variables:
COMPANY, ROLE, JOB_AD.
"""
import json
import os
import pathlib

from llm import ask, extract_json, invented_numbers

SYSTEM = """You are an expert UK careers adviser and CV writer.
You receive a job ad and a candidate's CV as JSON.

HARD RULES
1. Use ONLY facts in the CV JSON. Never invent employers, job titles, dates, qualifications,
   skills, tools, numbers or achievements.
2. You may reorder, rephrase, shorten and choose what to emphasise.
3. If the job asks for something the candidate does not have, do not claim it. List it under "gaps".
4. Copy company names and job titles exactly as they appear in the CV.
5. UK English. First person in the cover letter. Avoid cliches like "passionate" and "team player".
6. Reply with ONLY a JSON object, no other text, in this shape:
{
  "summary": "3-4 sentence profile tailored to this role",
  "skills": ["skills copied from the CV, most relevant first"],
  "experience": [{"company": "as in CV", "role": "as in CV", "bullets": ["2-4 rephrased bullets"]}],
  "cover_letter": "250-350 words, paragraphs separated by blank lines",
  "match_score": 0,
  "strengths": ["3 specific reasons the candidate fits"],
  "gaps": ["requirements in the ad that the CV does not show"]
}
match_score is a whole number from 0 to 100."""


def check(pack: dict, cv: dict) -> list:
    """Return a list of problems. An empty list means every check passed."""
    for key, kind in {"summary": str, "skills": list, "experience": list, "cover_letter": str,
                      "match_score": (int, float), "strengths": list, "gaps": list}.items():
        if not isinstance(pack.get(key), kind):
            return [f"'{key}' is missing or has the wrong type"]
    problems = []
    known_jobs = {(j["company"].lower(), j["role"].lower()) for j in cv["experience"]}
    known_skills = {s.lower() for s in cv["skills"]}
    for item in pack["experience"]:
        if (str(item.get("company", "")).lower(), str(item.get("role", "")).lower()) not in known_jobs:
            problems.append(f"Job not in the CV: {item.get('role')} at {item.get('company')}")
    for skill in pack["skills"]:
        if str(skill).lower() not in known_skills:
            problems.append(f"Skill not in the CV: {skill}")
    text = json.dumps([pack["summary"], pack["cover_letter"], pack["experience"]])
    for n in sorted(invented_numbers(text, cv)):
        problems.append(f"The number {n} is not in the CV")
    return problems


def render(cv: dict, pack: dict, job: dict, problems: list) -> str:
    rewritten = {(str(i.get("company", "")).lower(), str(i.get("role", "")).lower()): i.get("bullets", [])
                 for i in pack["experience"]}
    known_skills = {s.lower() for s in cv["skills"]}
    skills = [s for s in pack["skills"] if str(s).lower() in known_skills] or cv["skills"]
    lines = [f"# Application pack: {job['role']} at {job['company']}", ""]
    if problems:
        lines += ["> **Check by hand before using.** These problems were still found:", ">"]
        lines += [f"> - {p}" for p in problems] + [""]
    lines += [
        f"**Match score:** {pack['match_score']}/100 (the model's estimate, not a prediction)", "",
        "**Strengths**", "", *[f"- {s}" for s in pack["strengths"]], "",
        "**Gaps to address honestly**", "", *([f"- {g}" for g in pack["gaps"]] or ["- None found"]), "",
        "---", "", f"## {cv['name']}", "", f"{cv['title']} · {cv['location']} · {cv['email']}", "",
        "### Profile", "", pack["summary"], "", "### Skills", "", ", ".join(skills), "", "### Experience",
    ]
    for j in cv["experience"]:   # every job, in CV order: titles and dates come from cv.json
        bullets = rewritten.get((j["company"].lower(), j["role"].lower())) or j["bullets"]
        lines += ["", f"**{j['role']}, {j['company']}** ({j['start']} to {j['end']})", ""]
        lines += [f"- {b}" for b in bullets]
    lines += ["", "### Education", ""]
    lines += [f"- {e['qualification']}, {e['institution']} ({e['year']})" for e in cv["education"]]
    lines += ["", "---", "", "## Cover letter", "", pack["cover_letter"], "", "---", "",
              "*Drafted by AI. Read every line before you send anything: you are responsible for what you submit.*"]
    return "\n".join(lines) + "\n"


def main():
    cv = json.loads(pathlib.Path("cv.json").read_text())
    job = {"company": os.environ.get("COMPANY", "").strip() or "the company",
           "role": os.environ.get("ROLE", "").strip() or "the role",
           "ad": os.environ.get("JOB_AD", "").strip()}
    if not job["ad"]:
        raise SystemExit("Paste the job ad into the 'Job ad' box when you run the workflow.")

    user = (f"JOB AD\nCompany: {job['company']}\nRole: {job['role']}\n\n{job['ad']}\n\n"
            f"CANDIDATE CV (JSON)\n{json.dumps(cv, indent=2)}")
    pack, problems = None, ["no reply yet"]
    for attempt in (1, 2):
        try:
            candidate = extract_json(ask(SYSTEM, user))
            found = check(candidate, cv) if isinstance(candidate, dict) else ["the reply was not a JSON object"]
        except ValueError as error:
            candidate, found = None, [f"the reply was not valid JSON ({error})"]
        usable = isinstance(candidate, dict) and not (found and "missing or has the wrong type" in found[0])
        if usable:
            pack, problems = candidate, found
        if usable and not found:
            break
        print(f"Attempt {attempt} problems:", *found, sep="\n- ")
        user += "\n\nYOUR PREVIOUS REPLY HAD THESE PROBLEMS. Fix them and reply with the full JSON again:\n- " + "\n- ".join(found)

    if pack is None:
        raise SystemExit("The free models didn't return usable output. Wait a few minutes and run the workflow again.")
    out = pathlib.Path("out")
    out.mkdir(exist_ok=True)
    markdown = render(cv, pack, job, problems)
    (out / "application.md").write_text(markdown)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:   # shows the pack on the workflow run's page
        with open(summary, "a") as f:
            f.write(markdown)
    print("Wrote out/application.md")


if __name__ == "__main__":
    main()

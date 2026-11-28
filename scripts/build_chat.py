"""Build chat.json: the answers the CV chatbot gives.

Runs inside the deploy workflow on every push. Core answers are written by code
straight from cv.json, so the chatbot always works. If OPENROUTER_API_KEY is set,
a free model adds extra answers, and every one is checked before it is used.
This script never fails the deploy: if the AI step goes wrong, the core answers ship.

Usage: python scripts/build_chat.py cv.json _site/chat.json
"""
import json
import pathlib
import sys

from llm import ask, extract_json, invented_numbers


def core_answers(cv: dict) -> list:
    """Answers built by code from cv.json, so they can never contain invented facts."""
    latest = cv["experience"][0]
    jobs = "; ".join(f"{j['role']} at {j['company']} ({j['start']} to {j['end']})" for j in cv["experience"])
    edu = "; ".join(f"{e['qualification']}, {e['institution']} ({e['year']})" for e in cv["education"])
    qa = [
        {"question": "Tell me about yourself", "keywords": ["about", "summary", "background", "who"],
         "answer": cv["summary"]},
        {"question": "What are your main skills?", "keywords": ["skills", "tools", "technologies", "good"],
         "answer": "My main skills are " + ", ".join(cv["skills"]) + "."},
        {"question": "What is your work experience?", "keywords": ["experience", "jobs", "work", "worked", "roles", "career"],
         "answer": f"I'm currently {latest['role']} at {latest['company']}. My roles so far: {jobs}."},
        {"question": "What qualifications do you have?", "keywords": ["education", "degree", "qualifications", "university", "study"],
         "answer": f"My education: {edu}."},
        {"question": "How can I contact you?", "keywords": ["contact", "email", "reach", "hire", "interview"],
         "answer": f"Please email me at {cv['email']}. I'm based in {cv['location']}."},
    ]
    if cv.get("projects"):
        qa.append({"question": "What projects have you built?", "keywords": ["projects", "built", "portfolio"],
                   "answer": " ".join(f"{p['name']}: {p['description']}" for p in cv["projects"])})
    return qa


SYSTEM = """You write the answers for a chatbot on a job seeker's CV website.
Recruiters will ask it questions. Using ONLY facts in the CV JSON, write 8 likely recruiter
questions with answers, in the first person, as the candidate.

RULES
- Never invent employers, dates, skills, tools, numbers or achievements.
- If the CV doesn't support an answer, don't include that question.
- Each answer is 2-4 sentences and under 90 words. UK English.
- Skip questions about basic skills, experience list, education or contact details (these exist already).
- Good topics: strongest achievement, biggest impact with numbers from the CV, working with
  stakeholders, what kind of role they want next, what they learned in a specific job.

Reply with ONLY a JSON list, no other text:
[{"question": "...", "keywords": ["3-6 lowercase words a recruiter might type"], "answer": "..."}]"""


def ai_answers(cv: dict) -> list:
    reply = ask(SYSTEM, "CV JSON:\n" + json.dumps(cv, indent=2))
    items = extract_json(reply)
    good = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        question, answer = str(item.get("question", "")).strip(), str(item.get("answer", "")).strip()
        keywords = [str(k).lower() for k in item.get("keywords", []) if isinstance(k, str)]
        if not question or not answer or len(answer.split()) > 120:
            print("Rejected (empty or too long):", question)
            continue
        made_up = invented_numbers(answer, cv)
        if made_up:
            print(f"Rejected (numbers not in the CV: {sorted(made_up)}):", question)
            continue
        good.append({"question": question, "keywords": keywords, "answer": answer})
    return good


def main(cv_path: str, out_path: str):
    cv = json.loads(pathlib.Path(cv_path).read_text())
    qa = core_answers(cv)
    try:
        extra = ai_answers(cv)
        print(f"Added {len(extra)} AI answers that passed the checks.")
        # Show two AI answers first so they appear as suggested questions
        qa = extra[:2] + qa + extra[2:]
    except Exception as error:   # the site must still deploy if the AI step fails
        print("::warning::AI answers skipped:", error)
    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"name": cv["name"], "email": cv["email"], "qa": qa}, indent=2))
    print(f"Wrote {len(qa)} answers to {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

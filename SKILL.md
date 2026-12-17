---
name: job-contacts
description: Find the hiring manager, recruiters and team for a specific job at a company, so the user can connect on LinkedIn before or after applying. Use when the user gives a job description link (or a job title plus company) and asks for best contacts, who to reach out to, the hiring manager, recruiters, or connection notes.
---

# Job contacts (beta)

Given a job title and a company, return the people worth contacting, each marked **Confirmed** or **Unclear**, with an optional LinkedIn connection note. It has been tried on only a handful of jobs, so treat every result as a lead to check.

## Inputs
A link to the job description from the company's careers page or a job board, not LinkedIn. Read the job title and company name from that page. If the link is from LinkedIn, ask for the company's own posting instead. If the page cannot be read, ask the user to paste the job text. If the company name is common, also get the company website to pick the right one.

## Rules
- The key comes from the `SERPER_API_KEY` environment variable or a `.env` file in this skill's folder. Never ask for it in chat or print it.
- LinkedIn's terms restrict scraping. This skill only reads Google search results (through Serper). Never automate the user's LinkedIn account or send anything for them.
- Never state someone still works there. Always say "check the profile first".

## Steps
1. Read the job (title, team or product keywords, location) from the page at that link.
2. Run the script from this skill's folder:
   ```bash
   python3 scripts/find_contacts.py --company "Company" --title "Job title" \
     --team "team or product keywords" --out result.json
   ```
   Add `--domain company.com` for email pattern guesses. If the key is missing, tell the user to set it and stop.
3. Review the JSON. A post is **Confirmed** only if it names the company and every distinctive word of the job title. Posts matching fewer words are **Related**. People are always **Unclear**.
4. Spot check the top post and top two people (author, date, current employer, team). If you cannot open them, say they are unchecked.
5. Recruiters: the script returns search links, not names. Name a recruiter only when a result clearly shows a recruiting title at the company.
6. Report the hiring manager, up to 3 team members and the recruiter links, each with status, URL and why. If nobody plausible leads the function, say "manager unclear". State how many searches were used.
7. Connection note, only if asked: at most 200 characters, one specific reason, with `[one line about you]` left for the user. Never send it.

## Email guesses
`--domain` adds pattern guesses labelled "Guess (unverified)". They are not verified. Use LinkedIn first.

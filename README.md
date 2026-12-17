# Job contacts (beta)

A free skill for [Claude Code](https://claude.com/claude-code). Give it a link to a job description (not from LinkedIn) and it looks for hiring posts and for people worth contacting.

## Set it up (no coding needed)

Open Claude Code and paste this:

```text
Set up the job contacts skill from https://github.com/arushkukreja/job-contacts-skill. Follow the instructions in its README.
```

Then paste a job description link from the company's careers page or a job board (not LinkedIn) and run the skill:

```text
Run the job contacts skill on this job: <link>
```

You need a free key from [serper.dev](https://serper.dev) for the searches. Claude will show you where to put it.

## Instructions for Claude

Follow these with the user, explaining each step in plain language. Ask before installing anything.

1. Check that `git` and Python 3 work (`git --version`, `python3 --version`). If either is missing, help the user install it.
2. If `~/.claude/skills/job-contacts` already exists, ask before changing it. Otherwise run:
   ```bash
   git clone https://github.com/arushkukreja/job-contacts-skill ~/.claude/skills/job-contacts
   ```
3. Check the script: `python3 ~/.claude/skills/job-contacts/scripts/find_contacts.py --selftest` should print `selftest ok`.
4. Ask the user to create a free account at https://serper.dev and copy their API key.
5. Create `~/.claude/skills/job-contacts/.env` containing `SERPER_API_KEY=` with nothing after it, unless the file exists. Open it in a text editor so the user can paste the key and save. **Never ask for the key in chat, and never print it.**
6. Tell the user to start a new Claude Code session, then paste a job link as shown above.

## Please know

- Results are leads, not facts. Check each profile before reaching out.
- Email addresses are unverified guesses.
- LinkedIn restricts automated collection of its data. Use this for your own job search and keep outreach polite.
- Each search uses your Serper credits.

More free practice: [Learn AI and Automation](https://learn-ai-and-automation.vercel.app)

# CV with a chatbot

A CV website with a chatbot, plus an AI agent that tailors your CV and drafts a cover letter for any job ad.
It runs free on GitHub Pages, GitHub Actions and free AI models on OpenRouter.

## Set up (about 15 minutes)

1. Click **Use this template → Create a new repository**. Name it `my-cv` and make it **Public**.
2. Edit `cv.json` with your own details. Keep the structure; check it at https://jsonlint.com.
3. Go to **Settings → Pages** and set **Source** to **GitHub Actions**.
4. Go to **Settings → Secrets and variables → Actions → New repository secret**.
   Name: `OPENROUTER_API_KEY`. Value: your OpenRouter key.
5. Go to **Actions → Deploy CV site and chatbot → Run workflow**.
6. After about a minute, your site is live at `https://<your-username>.github.io/my-cv/`.

## Tailor an application

**Actions → Tailor my application → Run workflow**, fill in the company, job title and job ad, then click **Run workflow**.
When it finishes, open the run: the application pack is shown on the page and can be downloaded under **Artifacts**.

## Good to know

- This repo is public. Don't put your phone number or home address in `cv.json`.
- Anyone can see your workflow runs, including which jobs you tailored for.
- The AI drafts; you decide. Read every line before you send anything.
- Free models allow about 50 requests a day per OpenRouter account. Each deploy uses 1, and each application uses 1–2.

## Files

| File | What it does |
| --- | --- |
| `cv.json` | Your CV data. Edit this one. |
| `index.html`, `style.css` | The website and the chatbot |
| `scripts/build_chat.py` | Prepares the chatbot's answers on every deploy |
| `scripts/tailor.py` | The job-application agent |
| `scripts/llm.py` | Calls the free AI models and checks for invented facts |
| `.github/workflows/deploy.yml` | Builds and publishes the site on every push |
| `.github/workflows/tailor.yml` | Runs the agent when you click Run workflow |

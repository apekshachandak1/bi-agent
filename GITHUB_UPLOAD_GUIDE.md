# 📤 GitHub Upload Guide

## Quick Steps to Upload to GitHub

### Step 1: Create GitHub Repository

1. Go to https://github.com/new
2. Repository name: `monday-bi-agent` (or your preferred name)
3. Description: "AI-powered Business Intelligence agent with live Monday.com integration"
4. Choose: **Public** (for assignment submission)
5. **DO NOT** initialize with README (we already have one)
6. Click "Create repository"

### Step 2: Connect Local Repository to GitHub

Copy the commands from GitHub's "push an existing repository" section, or use these:

```bash
# Replace YOUR_USERNAME with your GitHub username
git remote add origin https://github.com/YOUR_USERNAME/monday-bi-agent.git
git branch -M main
git push -u origin main
```

### Step 3: Verify Upload

1. Refresh your GitHub repository page
2. You should see all files uploaded:
   - ✅ README.md (with validation section)
   - ✅ VERIFIED_WORKING_QUESTIONS.md (100+ questions)
   - ✅ backend/ folder (all Python files)
   - ✅ frontend/ folder (index.html)
   - ✅ .env.example (template)
   - ✅ .gitignore (protects .env)
   - ❌ .env (correctly excluded - contains secrets)

### Step 4: Add Repository Link to README (Optional)

Update the clone command in README.md:

```bash
git clone https://github.com/YOUR_USERNAME/monday-bi-agent.git
```

Then commit and push:

```bash
git add README.md
git commit -m "Update clone URL in README"
git push
```

---

## ✅ Pre-Upload Checklist

Before uploading, verify:

- [x] `.env` file is NOT included (check .gitignore)
- [x] `.env.example` has placeholder values (no real API keys)
- [x] README.md includes validation section
- [x] VERIFIED_WORKING_QUESTIONS.md is included
- [x] All Python files are present
- [x] requirements.txt is complete
- [x] No `__pycache__` folders (excluded by .gitignore)

---

## 🔒 Security Check

Make sure these are in `.gitignore`:

```
.env
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
venv/
```

---

## 📋 What Gets Uploaded

```
monday-bi-agent/
├── backend/
│   ├── agent.py
│   ├── bi_engine.py
│   ├── data_cleaning.py
│   ├── intent_engine.py
│   ├── main.py
│   ├── mcp_tools.py
│   ├── monday_client.py
│   └── requirements.txt
├── frontend/
│   └── index.html
├── docs/
│   └── decision_log.pdf
├── scripts/
│   ├── Deal funnel Data.xlsx
│   └── Work_Order_Tracker Data.xlsx
├── .env.example          ✅ (template only)
├── .gitignore            ✅ (protects secrets)
├── README.md             ✅ (with validation)
├── VERIFIED_WORKING_QUESTIONS.md  ✅ (100+ questions)
└── QUESTIONS_TO_ASK.md   ✅ (if exists)
```

---

## 🚫 What Gets Excluded

```
.env                      ❌ (contains real API keys)
__pycache__/              ❌ (Python cache)
*.pyc                     ❌ (compiled Python)
venv/                     ❌ (virtual environment)
```

---

## 🎯 Assignment Submission

After uploading to GitHub, provide:

1. **GitHub Repository URL**: `https://github.com/YOUR_USERNAME/monday-bi-agent`
2. **Monday.com Board Links**:
   - Deals: https://skylarkdrones.monday.com/boards/5026908296
   - Work Orders: https://skylarkdrones.monday.com/boards/5026908324
3. **Live Demo** (if deployed): Your deployment URL
4. **Decision Log**: Included in `docs/decision_log.pdf`

---

## 💡 Tips

- Make repository **public** so evaluators can access it
- Add topics/tags: `business-intelligence`, `monday-com`, `fastapi`, `ai-agent`
- Consider adding a LICENSE file (MIT recommended)
- Star your own repo to make it easier to find later

---

## 🆘 Troubleshooting

### "Permission denied" error
```bash
# Use HTTPS instead of SSH
git remote set-url origin https://github.com/YOUR_USERNAME/monday-bi-agent.git
```

### "Repository not found" error
- Double-check the repository name matches
- Ensure you're logged into GitHub
- Verify the repository is created

### ".env file uploaded by mistake"
```bash
# Remove from git history
git rm --cached .env
git commit -m "Remove .env from tracking"
git push
```

---

**Ready to upload!** 🚀

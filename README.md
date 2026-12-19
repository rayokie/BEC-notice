# College notices relay

Setup (once):
1. Upload everything in this folder to a new GitHub repo (branch `main`). Make sure the hidden `.github` folder goes up too.
2. Repo → Settings → Pages → Build and deployment → Source: **GitHub Actions**.
3. Repo → Actions → "Fetch notices and publish site" → Run workflow.
4. Open `https://<your-username>.github.io/<repo-name>/`.

Edit the college URL at the top of `scripts/fetch.py`.

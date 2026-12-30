# RupeeBloom · Financial Habit Builder & Wealth Growth Tracker

A Streamlit application with a React dashboard for manual INR transactions, financial habits, savings goals, asset and debt valuations, CSV reports, admin analytics and feedback. See [the product requirements](RupeeBloom-PRD.md). Use fictional data for evaluation.

## 1. Run on macOS in VS Code

Install Python 3.12, Git, VS Code and the VS Code Python extension. Extract the ZIP and open the folder containing streamlit_app.py. Open Terminal → New Terminal.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python setup_local.py
python -m streamlit run streamlit_app.py
```

Open http://localhost:8501. Use Ctrl+C to stop. For later sessions run the activation and Streamlit commands again. To use the VS Code debugger, select the .venv Python interpreter and choose Run RupeeBloom.

- Register with a name, email and password of at least 12 characters. Configure the two Brevo settings below first. Select **Send verification code**, enter the eight digits in the same tab, then select **Verify and create account** to sign in. Without email delivery, new registration stays disabled. Demo and existing accounts remain available. Edit opening cash under Account.
- For the owner account only, expand Administrator setup during registration and paste ADMIN_CODE from the private .streamlit/secrets.toml file. Leave it blank for ordinary accounts. A code grants admin status on registration only. Keep it private and use a fresh one for deployment.
- Explore demo uses isolated fictional data. Reloading ends the current session. Sign back in to retrieve saved records.
- The generated local database and secrets belong on your Mac. Back up the key securely. Losing or changing it makes saved profiles unreadable.

## 2. Publish the code privately on GitHub

In VS Code open Source Control, choose Initialize Repository and stage the files. Review the list before committing. Confirm that .venv, .streamlit/secrets.toml, rupeebloom.db and node_modules are absent. Confirm that frontend/build, requirements.txt and streamlit_app.py are included. Commit and select Publish Branch or Publish to GitHub. Choose a private repo called RupeeBloom. Use the actual branch name shown on GitHub for deployment.

Alternatively, create an empty private repository on GitHub and run these commands from the project folder. Replace YOUR_USERNAME and skip these commands if you already published using VS Code.

```bash
git init -b main
git add .
git status --short
git commit -m "Build RupeeBloom financial habit and wealth tracker"
git remote add origin https://github.com/YOUR_USERNAME/RupeeBloom.git
git push -u origin main
```

## 3. Prepare persistent cloud storage

Create a dedicated empty PostgreSQL database such as a Neon project. In the database dashboard choose Connect and copy the PostgreSQL connection string, including username, password and SSL settings. Use a database account that can create the four application tables. The app initializes rb_users, rb_feedback, rb_recovery and rb_signup on first database access. Registration and transactions in the cloud are separate from local records.

Generate independent cloud secrets locally in your activated virtual environment. Never paste the output into chat, source code, GitHub or a screenshot.

```bash
python cloud_keys.py
```

Keep the two private lines in a password manager. Do not regenerate them after deployment. Add a third line with the real PostgreSQL connection string as shown below. The following values are examples only.

```toml
VAULT_KEY = "generated encryption key"
ADMIN_CODE = "generated private administrator code"
DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require"
```

Do not use DATABASE_URL = "local" on Streamlit Cloud. Local SQLite is for development only. Without secrets the app intentionally offers a temporary demo only.

## 4. Deploy to Streamlit Community Cloud

1. Open https://share.streamlit.io and connect the GitHub account that owns the repo. Grant access to the private repository.
2. Choose Create app, select the GitHub deployment option and enter the repository, branch and main file streamlit_app.py at the repository root.
3. In Advanced settings choose Python 3.12 and paste the three private TOML lines and both email settings below into Secrets. Save and deploy. Keep the app private, then verify the sharing settings.
4. Register the cloud administrator using the cloud ADMIN_CODE. Register a separate ordinary test user with an empty admin field. Do not share an administrator login.
5. Record an expense, refresh and sign back in. Check that it persists, that the second account cannot see it, and that non-admin accounts cannot view live admin tools. Check CSV downloads and mobile layout.
6. When ready, explicitly grant the evaluator access, test the generated streamlit.app URL with a separate account and submit that URL. A private link alone is insufficient.

## Development notes

- streamlit_app.py handles forms, session state and communication with React. store.py handles SQL, validation, Argon2 passwords, encrypted financial profiles, revision checks and access control.
- The precompiled dashboard is in frontend/build. No Node installation is required to run or deploy. If you edit frontend/src, install Node 22 and run npm ci and npm run build inside frontend. Commit the updated build too. If editing the PRD, copy it into frontend/build as well.
- Run python -m unittest discover -s tests -v to run the offline repository tests. The Streamlit deployment needs an independent acceptance check with PostgreSQL.
- Authentication is for a private internship prototype. New signups require email verification. Existing accounts keep their original credentials. Members can create a backup code after signing in. Avoid real financial data. Before any public rollout add platform-wide abuse controls, backup and recovery, monitoring and an independent security review.
- [Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [Neon connections](https://neon.com/docs/connect/connect-from-any-app)

## Registration and email delivery

Use the same Brevo transactional sender for registration and password recovery. Configure both keys below in Streamlit Secrets and, for local signups, the ignored .streamlit/secrets.toml. Never commit real keys. Registration uses a separate code from password recovery.

1. Fill in the registration form. Stay in that tab while checking your inbox. On a phone, switch to your email app and return to the original browser tab.
2. Enter the newest eight-digit code within 10 minutes. Five wrong attempts invalidate it. Wait at least 60 seconds between sends, with a maximum of three requests per address per hour.
3. Only successful verification creates a user. Leaving or reloading the tab discards the pending form. Start again if needed. Administrators also need their private code on the first form.

## Forgot password

The app creates any missing tables automatically. Existing users, roles, balances and secrets are retained. Reopen the app and sign in after the release.

1. While signed in, expand **Account security · Create a backup code** above the dashboard. Confirm your current password, then save the generated code in a password manager. A new code replaces the previous one. Each code works once and expires after one year.
2. From **Sign in**, select **Forgot password?** Enter the account email, the saved code and the new password twice. Use 12–128 characters. Sign back in and create a fresh backup code. Old sessions are rejected on the next server interaction.
3. Email delivery uses the Brevo transactional API over HTTPS. Set up a verified sender and API key in Brevo. Append these two top-level settings in Streamlit Community Cloud app settings under Secrets. Keep the existing three settings unchanged. For local tests use the ignored .streamlit/secrets.toml file.

```toml
BREVO_API_KEY = "replace with your private key"
RESET_FROM_EMAIL = "replace with your verified sender address"
```

After saving, reopen **Forgot password?** and request an email code. Use the newest eight-digit code within ten minutes. Five incorrect guesses invalidate that email code. Requests are limited to one per minute and three per hour per account. The app gives the same acknowledgement for unknown email addresses. Sending a request does not change an account password. Successful recovery invalidates both kinds of codes. Neither ADMIN_CODE nor VAULT_KEY is a recovery code.

Use a test account and your own inbox to verify real delivery before relying on email recovery. Never put API keys in the repository. Without a saved backup code or configured email delivery, a forgotten password cannot be reset from the sign-in screen. Review broader abuse protections before a public rollout.

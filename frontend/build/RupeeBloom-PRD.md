# RupeeBloom
## Financial Habit Builder & Wealth Growth Tracker

**Product requirements document · Phase 1 · 30 December 2026**  
Unified Mentor · Full Stack Web Development  
Delivery target · Streamlit Community Cloud via GitHub

### 1. Problem and outcome

Students and early-career professionals can see expenses in a ledger yet struggle to make saving a routine. RupeeBloom puts the next habit check-in next to monthly cash flow, goal progress and wealth history. A user should be able to answer three questions in one visit. What did I spend? What action is due? How has my net worth changed?

The product relies on manual records. A check-in records behaviour and cannot prove that a real transfer occurred. The application provides descriptive insights only.

### 2. Users and entry points

- **Member.** A student or professional records rupee amounts, sets targets and maintains check-ins. Members register with a name, email and password. Opening cash can be set under Account. Reloading requires a new sign-in. New members must verify their email before account creation. Existing accounts retain their sign-in method.
- **Reviewer.** Choose Explore demo to open on Overview with realistic fictional Bengaluru expenses and a six-month chart. Demo changes stay in memory and disappear on reload. The simulated admin panel never controls live users.
- **Administrator.** A signed-in member who registered using the private server admin code receives access to user status, feedback and usage metrics. The admin report excludes financial records.
- **Release audience.** Reviewers can use the sample workspace when sharing settings allow access. Personal records require sign-in.

### 3. Functional scope and acceptance criteria

| Screen | Required behaviour | Acceptance check |
| --- | --- | --- |
| Account | Sign in, register a profile, update opening cash, explore the demo, send feedback and sign out | A new profile starts empty. Signing in again restores saved records. Demo records never merge into the profile. |
| Overview | Show current net worth, monthly income, expenses, net savings, recent activity, goals and due habits | Saving an expense updates the ledger, current cash and applicable month. The visibility switch masks summary values. |
| Transactions | Add, edit, delete, search and filter dated income, expenses and investment transfers. Summarise expense categories and export a selected month | A ₹125.50 food expense changes the monthly total by exactly 12,550 paise. CSV includes the entire month, even if the on-screen list is filtered. |
| Habits | Create daily, weekly or monthly routines, edit their names and reminders, check in, undo and delete | One completion per period. The bell lists outstanding enabled reminders. The current period stays open until its end. |
| Savings goals | Set name, target, due date and saved amount. Revise or remove a goal | ₹18,750 saved against ₹30,000 shows 62% using whole completed percentage points. Reaching the target shows 100%. |
| Wealth | Show cash, transfers at cost, other assets and debts. Record dated valuations and inspect 3, 6 or 12 months | A second valuation for the same item replaces the first from its effective date. Earlier months remain unchanged. |
| Admin | Review aggregate usage, export CSV, pause and restore users, resolve and reopen complaints | A paused user cannot read or write records. A regular member cannot request admin data. The admin cannot pause their own account. |

#### Email verification and account recovery

- Registration requests an eight-digit code through Brevo. Keep the original tab open. Only successful verification creates an account and signs the user in. This also applies to new administrators. A failed send, expired code or incorrect entry must never create a user.
- Codes expire in ten minutes, allow five guesses and are replaced on resend. Wait at least one minute between sends. Each flow allows three requests per address per hour. Signup and recovery codes serve separate purposes.
- Forgot password accepts a recovery email code or a saved single-use backup code. Changing the password invalidates old sessions on their next server request. It preserves finances and permissions.

### 4. Data model and calculations

Streamlit hosts the React dashboard as a custom component. Python processes its events. PostgreSQL in the cloud or SQLite locally stores one versioned profile per site user plus feedback records. The server validates typed fields and rejects stale revisions so a second tab cannot silently overwrite changes.

| Entity | Fields and constraints |
| --- | --- |
| Account | Site-scoped ID, display name, last active date, lock status, revision, aggregate statistics, encrypted financial profile |
| Pending registration | Server session holds validated details and password hash. The database keeps a keyed email identifier, challenge ID, code proof and rate counters. |
| Ledger row | ID, description, category, type, date, positive integer paise |
| Habit | ID, name, start date, frequency, reminder setting and check-in dates |
| Goal | ID, name, positive target, nonnegative saved amount and due date |
| Valuation | ID, asset or debt, item name, date and nonnegative amount. One per item and date. Use zero to close a balance. |
| Feedback | ID, author ID, date, message up to 600 characters and resolution flag |

**Accounting rules**

- Cash = opening balance + income − expenses − investment transfers through the selected date.
- Monthly net savings = income − expenses. Investment transfers move cash into holdings at cost and leave net worth unchanged.
- Net worth = cash + cumulative transfers at cost + latest separate asset valuations − latest debt balances. Avoid entering a transferred investment again as a separate asset. Additional holdings outside these transfers can be valued manually.
- Opening cash is treated as the baseline before the displayed history. Monthly points use the last day of each month, through today for the current month.
- Goals are allocations. They never create cash. Show a warning when total allocations exceed tracked cash.
- India time determines days. Weeks begin Monday. A missed closed period breaks the streak. In-app reminders appear while a member uses the site.

### 5. Success measurement

| Indicator | Definition |
| --- | --- |
| Active users | Unpaused profiles seen within the last 30 calendar days |
| Engagement | Active profiles divided by registered profiles |
| Monthly activity | Ledger entries in the current calendar month |
| Habit completion | Total completed periods divided by eligible periods, including the current period, at last save |
| Goal progress | Mean saved-to-target ratio across goals, capped at 100% per goal, at last save |

Zero denominators display zero. Metrics omit demo activity. The admin CSV summarises adoption without disclosing transaction descriptions or balances.

### 6. Quality and safeguards

- Use Argon2 password hashing, server-side role and ownership checks, hosted HTTPS and server-side Fernet encryption of financial profiles. Managed secrets remain outside source. Email identifiers, names, usage counters, activity dates, lock state and support messages are visible operational fields. Do not send sensitive information in feedback.
- Reject invalid amounts, future financial entries, missing names and duplicate period check-ins. Store money in integer paise. Failed writes should preserve prior state and expose a recovery message.
- Provide mobile navigation, keyboard-operable forms, labelled controls and a responsive chart. Target a usable dashboard within three seconds on a typical broadband connection. Benchmark cold and warm loads before general release.
- Phase 1 limits per profile include 3,000 ledger rows, 500 valuations, 100 goals, 40 habits and a 650,000-character JSON size check. For larger datasets, split records by entity, paginate historical data and compute monthly aggregates server-side. Plan key backup and recovery before accepting real financial records.

### 7. Release checks

1. Run the automated suite in the source package. It covers registration, password checks, input validation, saved records, conflicts, feedback and permissions using temporary SQLite databases.
2. In the demo add a meal, change the month, export a CSV, mark a habit complete, revise a goal and record an asset. Refresh to reset.
3. With the owner account create a profile using fictional values. Refresh, sign in again, confirm persistence, edit the profile and verify the live admin screen.
4. Before evaluation grant access deliberately, then test a separate member account and confirm it cannot access owner data or live admin actions.
5. Check mobile widths, keyboard navigation, CSV contents and sign-out. Verify that the evaluator can open the deployed URL independently.

### 8. Boundaries and future work

Phase 1 excludes bank connections, automated imports, trading, market-price feeds, AI advice and native mobile software. Priorities for a later phase include recurring reports, opt-in external reminders, portfolio performance, automated imports and optional mobile clients. Each requires separate privacy and acceptance review.


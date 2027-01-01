<h1 align="center">Whitehats Verify Bot</h1>

<p align="center">
  A Discord bot that checks who someone is before letting them into a server.<br>
  Built for <a href="https://whitehats.scis.smu.edu.sg/">SMU Whitehats</a> and its hackathon, Whitehacks 2026, where 200+ members and participants verified through it.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/discord.py-2.x-5865f2" alt="discord.py 2.x">
  <img src="https://img.shields.io/badge/MongoDB-Atlas-47a248" alt="MongoDB Atlas">
</p>

<p align="center">
  <img src="docs/verification-email.png" width="560" alt="The verification email, with a six-character code, shown with sample data">
</p>

## The problem

A hackathon Discord server gets hundreds of joins in a few days. Organisers need to know that each account belongs to a registered participant, and checking by hand does not scale. This bot does the check itself and hands the edge cases to a support ticket.

## How verification works

```mermaid
sequenceDiagram
    actor P as Participant
    participant B as Bot
    participant D as MongoDB
    participant E as Email (SMTP)

    P->>B: Clicks Verify, enters name and email
    B->>D: Look up registration
    Note over B,D: Name, email and Discord username<br/>must all match the same registration
    B->>E: Send a 6-character code
    E-->>P: Code arrives by email
    P->>B: Enters the code
    B->>D: Check code and 10 minute expiry
    B->>P: Grants the participant role,<br/>shows team and school
```

Registrations are collected in a Google Sheet. A local script cleans the export and loads it into MongoDB, and that is what the bot checks against.

- **Three-way match.** The name, the email and the Discord username all have to match one registration, so knowing someone's email is not enough to take their place.
- **Short-lived codes.** Codes are generated with Python's `secrets` module, expire after 10 minutes, and can only be requested once a minute.
- **Teammates stay private.** After verifying, a participant sees their team roster with names partly redacted.
- **A way out.** If the match fails, the participant can open a support ticket from the same panel.

## What else it does

| Area | What it covers |
|---|---|
| Support tickets | A private channel per ticket, visible only to the participant and organisers, with close, archive, escalate and delete actions |
| Organiser tools | Look up a participant or a whole team, fill in missing details, verify or remove someone by hand |
| Data in and out | Load registrations from JSON with validation, and export them back in the same format |
| Two servers | One bot serves both the hackathon server and the club server, each with its own flow |

## Commands

The default prefix is `.` and can be changed per server.

| Command | Who can use it | What it does |
|---|---|---|
| `.panel` | Admins | Posts the Whitehacks verification panel |
| `.support` | Admins | Posts the general support panel |
| `.verify <email>` | Exco, Directors | Verifies a participant by hand |
| `.remove <email> [discord_username]` | Admins | Removes a registration |
| `.info` | Exco, Directors, Admins | Searches participants and teams, with paged lists |
| `.inject` | Admins | Loads registrations from pasted JSON or a `.json` attachment |
| `.export` | Exco, Directors | Sends matching registrations back as a `.json` file |
| `.unverifyall` | Owner | Removes the participant role from everyone, after a confirmation step |
| `.vt` | Admins | Posts the club verification button |
| `.ping` `.uptime` `.prefix` `.clear` | Varies | Housekeeping |

## How it is put together

```
main.py                 Starts the client and loads every command and event it finds
config.py               Server IDs and the sender address, read from the environment
commands/
    util/               Housekeeping commands
    whitehacks/         Organiser commands for the hackathon
events/
    on_interaction.py   Buttons and forms: verification and support tickets
    on_member_join.py   Welcome messages
    on_message.py       Command routing
database/               A small helper over MongoDB that reads and writes by dotted path
email_templates/        The HTML emails
data_conversion/        Turns the Google Sheet export of registrations into JSON for .inject
```

- **Commands and events load themselves.** `main.py` scans the folders at startup, so adding a command means adding one file with a `cmd_name` and an `execute` function.
- **One line per read or write.** The database helper lets the rest of the code say `db.get("Whitehacks2026.participants")` without writing MongoDB queries each time.
- **The converter cleans as it goes.** It flags missing or malformed emails, catches spreadsheet formulas that leaked into cells, and reports what needs fixing before anything reaches the bot.

## Run it

```bash
git clone https://github.com/jinggyuann/whitehats-verify-bot.git
cd whitehats-verify-bot
pip install -r requirements.txt
cp .env.example .env        # then fill in the values
python main.py
```

You need a Discord bot token with the Message Content and Server Members intents, a MongoDB connection string, and SMTP credentials. `settings.json` switches between the `main` and `test` databases.

To try the converter with the sample data:

```bash
cd data_conversion
python convert.py
```

## About this copy

This is a public copy of the bot that ran in production. Registration data is not included, and every server-specific ID is read from the environment. The CSV in `data_conversion/` is made-up sample data.

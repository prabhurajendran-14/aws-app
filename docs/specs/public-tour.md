# The tour without an access code

Status: Approved
Approved by and date: the owner, 29 December 2026

## The problem

Everybody needs the access code, also to look at the guided tour. The tour only shows a made-up document, so it can be open to everyone, if nothing else becomes open with it.

## What it must do

- **Take the guided tour** works without the code. The page says: "Uses a fictional document. No access code needed."
- The server gives the visitor a **tour pass**: a signed cookie for that one sample, valid for 2 hours, `HttpOnly`, `Secure` online and `SameSite=Strict`. It can never be used as the access cookie, or the other way round.
- A pass opens a fixed list of addresses, for its own run only. The server also looks whether the run is a sample. Everything else stays closed, and so does a new address.
- After the tour is closed, the visitor can go on with the sample until the pass ends.
- When a pass is no longer valid, after 2 hours or because of a release, the page says so in plain words, and offers a new tour or the access code. It never shows an empty page or waits without an end.
- People with the access code get no pass and have no tour limits. A visitor who enters the code during a tour can go on with that tour.
- It never calls the AI.

| Limit for visitors without the code | Number |
|---|---|
| Tours in an hour, for one visitor address | 10 |
| Tours in a day (UTC), for everyone | 200 |
| Decisions in one tour. Applying many fixes at once is one | 200 |
| Characters in typed wording | 500 |
| Requests in a minute, for one tour | 120 |

At each limit the page says what happened, and what was decided stays saved.

The server decides all of this. Hiding a button is not protection.

Also: on a phone, the top of the tour's card with its close button stays in view when a question is opened in step 4.

## What it won't do

- Open uploads, Check again, `/docs` or any other document to a visitor
- Accounts, or a list of visitors

## How we will know it works

- Tests ask every address of the app with no pass, a right one, the pass of another tour, a changed one, an expired one, and the pass sent as the access cookie. A test fails when a new address is added without a choice.
- Tests reach each limit.
- The whole tour in Chrome without the code, at 1440 x 900 and 390 x 844.

## Cost and security

- No new AWS resource and no AI request. A tour is one short check, one small file and a few small records, at most 200 a day.
- The key of the pass is random and made when the app starts. A key made from the access code would give every visitor something to test guesses of the code against.

## Questions

None. The owner answered them before the approval.

# 0010: The access code is checked once, then a signed cookie

Status: Accepted
Date: 2026-12-27

> **Note of 28 December 2026:** `/help` is on the short list too since the redesign. It says what the app checks, and nothing about any document. The text below is as it was decided.
>
> **Note of 29 December 2026:** the guided tour needs no code any more. `POST /sample` is open, and gives a pass for one sample document: [decision 0013](0013-tour-without-the-code.md).

## Why this came up

One shared access code lets visitors in. The approved architecture says that every request checks it. But the corrected file is downloaded with a plain link, and a link cannot send a code. And a shared code can be guessed, so wrong tries need a limit.

## What we chose

- **The page sends the code once**, to `POST /access`, and gets a cookie. The browser sends the cookie with every request, also for a download.
- **The cookie holds the time it ends**, 12 hours later, and a signature of that time. The key for the signature is worked out from the access code. So a restart does not ask again, nothing has to be stored, and a new code signs everyone out.
- **Scripts cannot read the cookie** (`HttpOnly`), and other websites cannot make the browser send it (`SameSite=Strict`). Online it is sent only over HTTPS (`Secure`).
- **Everything is closed unless it is on a short list:** `/health`, `/access` and the files of the page. A new address is closed by itself.
- **Ten wrong tries in 10 minutes stop a visitor**, also with the right code, or guessing could go on. A cookie that this server has already accepted keeps working, so one person cannot throw out colleagues who share an address.
- **A cookie with a wrong signature is a wrong try**, because it could be a guess of the code. The same one counts once in 10 minutes, since a browser sends it again and again. An expired cookie with a right signature never counts.
- **Online the visitor is the address in `CloudFront-Viewer-Address`.** If it is missing or not clear, the app refuses the request and does not fall back to another address. It never reads `X-Forwarded-For`, because a visitor can write anything into it.
- **Online the app does not start** without a code of at least 16 characters.

## Other options

- **Send the code with every request.** Then the page would have to keep the code, and the download link would not work.
- **Keep a list of sessions in the table.** One visitor could then be signed out alone, but every request would read the table.
- **A separate signing key.** One more secret to keep, and a new code would not sign anyone out.
- **Accounts with Cognito.** Better for real users, and noticeably more work.

## What it costs us

- **One cookie cannot be cancelled.** Whoever has it stays in for up to 12 hours, unless the code is changed for everyone.
- **Each container counts wrong tries for itself** and forgets them when it stops. One runs at a time, so a release gives a guesser ten more tries. With 16 random characters that does not matter. A code made of ordinary words would be weaker.
- **People who share an address share the limit.** A new visitor behind the same office address may have to wait 10 minutes.
- **The page loses what was not saved** when the 12 hours end while it is open. It asks for the code and opens again at the same address. Saved decisions are safe.
- **The rule for the address was tested without AWS.** That CloudFront replaces a false header must be tried before anyone gets the address.

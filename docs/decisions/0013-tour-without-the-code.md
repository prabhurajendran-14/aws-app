# 0013: A tour pass opens one sample document without the access code

Status: Accepted
Date: 2026-12-29

## Why this came up

Everybody needed the access code, also to look at the guided tour. The tour only shows a made-up document and never calls the AI, so it can be open to everyone. But it uses the same addresses as real documents, and those must stay closed. This adds to [decision 0010](0010-access-code-and-cookie.md), which still holds for everything else.

## What we chose

- **`POST /sample` is open.** Without the access code it also sets a second cookie, the tour pass. It holds the ID of the new run, the time it ends (2 hours later) and a signature of both.
- **A pass opens ten addresses, for its own run only:** status, report, review, preview of typed text, decisions, history, result, original, corrected copy and delete. They are a list in `api_access.py`. A new address is closed, and a test fails until somebody has chosen who may use it.
- **The server also looks whether the run is a sample.** So even a pass with a right signature for another document would open nothing.
- **The key of the signature is random and made when the app starts.** A key made from the access code would give every visitor something to test guesses of the code against, on their own computer and without a limit on tries.
- **The access code comes first.** Whoever has it gets no pass and has no limits of the tour. Entering it during a tour opens the same document, so the tour goes on.
- **The browser keeps the cookie for a day,** longer than the pass is valid. So the server can still say "This tour has ended", in place of only asking for the code.
- **Limits, only without the code:** 10 tours an hour for one visitor address, 200 a day for everyone, and in one tour 200 decisions, 500 characters of typed wording and 120 requests a minute. What a visitor sends may have at most 20,000 bytes.
- **The tours of the day are counted in the table,** like the checks of the day. The tours of an hour and the requests of a minute are counted in memory, like wrong codes.

## Other options

- **A page with a recorded tour.** Then the buttons could not really work, which is the point of the tour.
- **The access code in the link of the tour.** Then everyone would have the code.
- **A separate signing key in Parameter Store.** A tour would then survive a release. One more secret to keep, for a tour of three minutes.
- **Keep the visitor's runs in the table.** Every request would read one more record, and the signature already says which run it is.

## What it costs us

- **A release or a restart ends the tours that are open.** The page says so and offers a new one. What was decided is then only open to somebody with the access code.
- **A second tour takes the place of the first,** also in another tab, because a browser has one pass.
- **People who share an address share the 10 tours an hour.** A group can use the access code.
- **One visitor with several addresses can use up the 200 tours of a day.** Then the tour needs the code until midnight UTC. Documents and checks are not touched by it.
- **During a release two containers run for a short time.** A pass from one does not open anything at the other, so a tour that starts then can end at once.

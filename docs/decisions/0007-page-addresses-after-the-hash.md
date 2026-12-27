# 0007: Page addresses come after the #

Status: Accepted
Date: 2026-12-27

## Why this came up

The React page and the API share one address. The API already uses `/runs/<id>/review`. The page needs addresses too, so that a refresh, a bookmark or a link to a colleague opens the same document. The two must not get in each other's way.

## What we chose

- **The page's addresses are `#/`, `#/review/<run id>` and `#/download/<run id>`.** The browser never sends the part after `#`, so FastAPI only has to serve one file, at `/`.
- **No router library.** One small file, `src/lib/address.ts`, reads and makes the addresses.
- **FastAPI serves the built page** (`api_frontend.py`), after all of its own routes. An address that belongs to the API always gets the API's answer.

## Other options

- **Ordinary addresses, such as `/review/<id>`.** They look nicer. FastAPI would then have to answer every unknown address with the page, and a mistyped API address would give a web page instead of an error.
- **Move the API under `/api`.** Clean, but it changes every address that exists today, for no gain to the user.

## What it costs us

- **Addresses look a little old-fashioned.**
- **The server's log does not show which page someone opened.** It does show the API calls that the page makes.
- **The run ID is in the address.** Until the access code exists, anyone who can reach the app and has the link can open the document.

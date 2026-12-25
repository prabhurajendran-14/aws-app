# 0002: The AWS version has its own repository

Status: Accepted
Date: 2026-12-25

## Why this came up

The original project is finished and already being shown to people. The AWS version needs a new front end, containers and infrastructure, and will be incomplete for a while.

## What we chose

Build the AWS version here and leave the original unchanged.

## Other options

- **A `develop` branch in the original repository.** Keeps all the history together, but puts unfinished work where people are looking.

## What it costs us

- The code exists twice. A fix to a check may need making in both places.
- The original commit history stays in the original repository.

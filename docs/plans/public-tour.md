# Plan: the tour without an access code

Spec: [public-tour.md](../specs/public-tour.md). Branch: `feature/public-tour`.

1. **The pass and its limits**, in `tours.py`: sign and read a pass, tours in an hour, requests in a minute. Both numbers are kept in memory.
2. **The door**, in `api_access.py`: the access code first, then `POST /sample`, then the list of what a pass opens. What a visitor sends is at most 20,000 bytes.
3. **Behind the door:** the tours of the day in the table, samples only, 200 decisions, 500 characters.
4. **The page:** the tour starts without the code. One page for a pass that has ended, with a new tour or the code. A message with **Try again** at the limit of requests.
5. **The card on a phone** stays below the top of the window.
6. **Documents:** decision 0013, README, Help and known limits.
7. **At the end:** all tests, and the whole tour in Chrome without the code.

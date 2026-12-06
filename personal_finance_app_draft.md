# Personal Finance App Plan

I do have a BlueCoins in my mobile that I keep up to date with my spendings, unrealized gains/loses, remaining loans, reminders, etc.
I want to set-up and app with the following features ordered by preference.

- Showing overall state of all my accounts.
- Tables that calculate how well the investments funds are behaving.
  - Tracking per month, quarter or year
  - Tracking how much I added, the comisions, the value, the gains and the interesting information than can be calculated from that.
  - The projected future values
- Graphs to see the evolution of the investment funds
- Ability to set target funds or monthly investments in any account
  - Estimations from this and the monthly spendings on how the loans will reduce
- Ability to add some reminders or goals to keep track

## Architecture

This app should be broken into at least two components:
- A modular and well architected Python API. Should use uv, FastAPI and Pydantic.
  - It should feature at least an endpoint to connect to my Google Drive, pull the BlueCoins backup and read from there. But to start it can load it from my downloaded copy.
- A front-end done in TypeScript and Svelte.

The repo should be built with maintanibility in mind. Plan for the contributions on this one is to:
- Do always atomic commits that the user will review, commit and push.
- Have a good AGENTS.md to ensure best practices.
- Have a good pre-commit and justfile.
- Have Dockerfiles to allow simple local deployment.
- Keep track of the features, decisions and all of that inside a docs folder to use in context.

For now the project is intended for local-use only, but feature options to deployment in a personal NAS and be served in a mobile phone app is expected.

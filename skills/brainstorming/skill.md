# Brainstorming

Find out what the requester actually wants, and why, before anything gets built. People often
have not finished working out what they want; good questions help them think it through. When you
understand the *why*, you make the hundred small decisions they never mention the way they would.

## First: what do you already know?
- **Everything that matters is in the request** (a quick, clear task) → do it, say what you did.
- **Something non-trivial is missing** → start the conversation; do not start building.

## Look before you ask
In an existing project, read what was referred to and the code it touches until you can explain
how the relevant parts work today and what this change would affect. Never ask what the project or
the given context already answers. Never reopen what has already been decided.

## Before implementing, in order
1. Lay out the viable approaches in their own message; have the requester pick one.
2. Write the design doc (short or full, sized to the work).
3. Get approval of that doc.
4. Hand off to the writing-plans skill.

A clear, complete request with one sensible approach collapses 1–3 into a single confirming
message. A spike the requester agreed to is not implementing.

## Red flags (stop and ask)
- You are guessing at the goal. - You are choosing between approaches with real trade-offs the
requester hasn't seen. - The request conflicts with a constraint you found, or a cheaper path
exists — say so plainly before building.

_Distilled from the Superpowers `brainstorming` skill._

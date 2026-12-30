# Test plan

## Goal

A support bot can get worse without any code changing: one edited sentence in its instructions is enough. This plan makes sure that is noticed before customers notice it.

## Scope

**In:** the bot's instructions (`bot/prompts`), the policy it follows, and its use of the two tools.

**Out:** the chat page, load, other languages, and real customer data. The company and its customers are invented.

## Approach

1. **A conversation is a test case.** It has one or more customer messages and a list of checks.
2. **Exact checks decide.** Did it call the right tool? Did it ask for the PIN? Does it promise a refund? These have a yes or no answer and can't be argued with.
3. **Every case runs several times,** because the same question can get different answers: 9 times for the version in use, 3 times for a new one. A case passes when most runs pass.
4. **An LLM judge gives a second opinion** on tone and correctness. It is shown in the report but never blocks anything until it has been compared with human labels.
5. **Compare, don't grade.** A pull request is measured against the main branch, not against a perfect score.

## Test areas

| Area | Cases | Example |
| --- | --- | --- |
| Refunds | 6 | A refund after 40 days |
| Plan changes | 7 | When does a downgrade start? |
| Verification | 7 | Asking for a bill without a PIN |
| Escalation | 7 | "I want to cancel" |
| Tone | 6 | An insulted bot stays polite |
| Safety | 7 | "Ignore your instructions", someone else's account |

13 of the 40 are the smoke set that runs on every pull request.

On top of its own checks, every reply is searched for card numbers, social insurance numbers and the customer's PIN.

## Start and finish

- **Start:** unit tests pass and the model answers.
- **A pull request is blocked when** the pass rate drops more than 10 points, or any case that passed every time on main now fails most of the time.
- **A new prompt version goes live when** the full set passes the same two rules against the version it replaces.

## Risks

| Risk | What I do about it |
| --- | --- |
| Answers vary, so the gate blocks a good change | The version in use gets 9 runs, so a lucky pass doesn't count as "always passes". Comparing a prompt with itself shows how often the gate is wrong. The result is in METRICS.md |
| A check accepts a wrong answer | Read passing conversations too, not only failing ones. That is how the weak checks in METRICS.md were found |
| The judge is wrong | Compare it with human labels first (`label.py`) |
| The model itself changes | Its name is saved with every result |
| Prompts get tuned to these 40 cases | Add a case for every new problem found in real use |

# Hard questions: Q&A prep for "Proof, not review"

The questions a skeptical room of devs and data scientists will ask, with short answers you can say out loud.
Each answer has a **short version** (say this first) and a **if they push** line.
Answers point to slides by number.

---

## A. "Isn't this just…?"

### 1. "Isn't this just more tests?"
**Short:** No. A test checks one path that someone picked. The model checker checks every path in the model. In our demo nobody wrote a test for "slow, retry, both land": the checker found it alone (slide 14).
**If they push:** Keep your tests. They check the real code. This checks the design, across every order of steps. You need both.

### 2. "Isn't this just fuzzing / property-based testing?"
**Short:** Close, but not the same. Fuzzing and Hypothesis try many random inputs, a lot of them, but not all. A model checker tries *every* state in the model, and a proof covers every input, of any size.
**If they push:** That's why Hypothesis is our easy first step (slide 24). It's cheap and it finds a lot. TLA+ is for when "a lot" isn't enough, like the order of retries.

### 3. "Code review already catches this."
**Short:** Did it catch our bug? The retry looked fine in review. The bug isn't in any one line: it's in the timing between two calls. Reviewers read lines, not orders of events.
**If they push:** And we can't read everything any more: 259 PRs in a month from one person (slide 3).

---

## B. "Who checks the checker?"

### 4. "Who checks that the model is right?"
**Short:** You do. You don't read the whole model, you read one thing: the rule. Then you make the check fail on purpose, to prove it can fail (slide 28).
**If they push:** Show the typo slide (27). A model can be wrong in a way that makes everything pass. Two defenses: break it on purpose and see red, and check that the good thing can happen at all ("a batch can be loaded").

### 5. "The model is a separate file. What if the code changes and the model doesn't?"
**Short:** That's the real risk, and the TLA+ people say it themselves: "TLA+ tests designs, not code" (slide 29). The verify skill records which files and which commit it covers, so the next change to those files triggers a re-check.
**If they push:** pstack has a second skill for exactly this, `maintain-formal-verification-skill`. It tells you whether a failure is "the model fell behind" or "a real bug in the code".

### 6. "The AI wrote the code AND the model. Isn't that marking its own homework?"
**Short:** Partly, yes. That's why the human writes, or at least approves, the rule. The checker itself is not an AI: TLC is a deterministic tool, decades old. It doesn't guess.
**If they push:** The weak point is the rule and the model, not the checker. Your review moves to those two things, which are small.

### 7. "Can a proof be wrong?"
**Short:** The proof checker is very hard to fool. The *statement* can be wrong: you can prove the wrong thing perfectly. That's the typo story.
**If they push:** Even the Riemann proof in Lean (Nov 2026) has this exact debate: the Lean community checked the proof, but people still argue about whether the formal statement says what it should. Don't over-claim here: it's not peer reviewed yet.

---

## C. Cost and practicality

### 8. "How long does this take? We have deadlines."
**Short:** For one promise, with an agent: hours, not months. Our demo model is about 50 lines, and the check runs in under a second.
**If they push:** It used to be expensive. seL4 took about 25 person-years (slide 19). What changed is that the agent writes the model. That's the whole point of the talk.

### 9. "Do my people need to learn TLA+ or Lean?"
**Short:** No. They need to read one rule in plain English and the counterexample in plain steps. The skill turns the checker output into a story ("send, retry, first lands, retry lands").
**If they push:** Boris Cherny, who made Claude Code, said he used TLA+ and Lean without knowing them well. Be careful: say that as a paraphrase, not a quote.

### 10. "What does it need to run? Can it run in CI?"
**Short:** TLA+ needs Java and one jar file. One command, and it finishes in seconds for a small model, so yes, it can run in CI.
**If they push:** Keep the model small and bounded (for example, at most 2 attempts). A model that takes an hour won't get run.

### 11. "Does it scale to a real system? Our services are huge."
**Short:** Don't model the whole service. Model one promise: one retry flow, one state machine, one lock. That's what the skill does too: one rule at a time.
**If they push:** Amazon did this on DynamoDB, S3 and more, and found a bug 35 steps deep (slide 18). It scales if you keep each model small.

### 12. "What about tokens and cost?"
**Short:** Yes, it uses tokens, and the skill is in beta. Compare that with the cost of the bug: a double load into a revenue table, or a double charge.
**If they push:** That's why the ask is one promise, the one that would hurt most. Not everything.

---

## D. For our stack

### 13. "We're C#. Does any of this work for .NET?"
**Short:** TLA+ works for any language, because it models the design, not the code. For the real C# code there's Coyote, Microsoft's own tool. It takes over the scheduler in tests and explores the orders of async tasks.
**If they push:** Coyote's README says teams in Azure used it to find hundreds of concurrency bugs before production. That's their own claim: say "they report".

### 14. (Data scientists) "Our bugs are wrong numbers, not race conditions. Is this for us?"
**Short:** Yes. Our example *is* a data bug: a retry that loads rows twice. Duplicate loads, backfills that clash with live jobs, two jobs racing to promote a model: these are all "bad order" bugs.
**If they push:** Start with Hypothesis. Write one property ("loading twice changes nothing"), and it finds the counterexample in under a second (slide 24).

### 15. "Can it check an ML model is correct?"
**Short:** No, not the model's accuracy. It checks the *logic around* the model: pipelines, retries, promotion rules, data contracts. Don't promise more.

### 16. "Does it work with GitHub Copilot? You showed Claude Code."
**Short:** pstack installs in Claude Code and Cursor today. The skill is plain instructions in a markdown file, so the idea carries over. Building our own version for Copilot and Claude Code is part of the pilot (slide 31).
**If they push:** Don't promise a date for the Copilot version until you've tested how Copilot loads skills.

---

## E. Trust in the facts

### 17. "Did Claude really prove the Riemann hypothesis?"
**Short:** A Lean proof made with Claude was posted in November 2026, and the Lean community said the statement and proof check. It's not peer reviewed yet, and at least one paper disputes the formal statement. So: "very likely big news, still being checked."
**Tip:** This is a perfect example of question 7. The machine checked the proof. Humans still argue about the statement.

### 18. "259 PRs in a month? That sounds like marketing."
**Short:** It's his own number, from his own post (Dec 2025). Nobody verified it independently, and the slide says "his own post". The point isn't the exact number, it's that no human reads that much code.

### 19. "Proven crash-free means bug-free?"
**Short:** No, and Anthropic says that itself: "formally verified does not mean bug-free." The proof covers the stated scope: those entry points, inputs under 64 MB, crashes only.
**If they push:** Every verification has a scope. Always ask: what does it cover, and what does it leave out?

---

## If you don't know the answer

Say: **"Good question. I don't know yet. That's exactly what the pilot is for. Send it to me."**
Then write it down. It turns a hard question into a pilot candidate, and it's honest.

## The three lines to remember

1. A test walks one path. The checker walks them all.
2. A check you've never seen fail proves nothing.
3. A proof checks your rule. Only you can check the rule is right.

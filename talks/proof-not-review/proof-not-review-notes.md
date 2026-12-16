# Proof, not review

## 1. Proof, not review

Welcome. Today is about one question: agents write more code than we can read, so how do we still trust what we ship? By the end you'll know what formal verification is, why it got cheap this year, and how to try it on one promise in your own service.

## 2. Hands up if you merged code this month that you didn't fully read.

Really ask for hands and wait. Most hands go up, including mine. That's not laziness: it's the new normal, and it's the problem this talk is about.

## 3. pull requests in 30 days, every line written by Claude

This is one engineer, in one month, and he says he didn't open an IDE at all. Nobody reads 259 PRs line by line. So review can't be our main safety net any more.

## 4. Tests check the paths someone thought of. Bugs live on the other paths.

We answer this with tests, and tests are good. But each test walks one path that a person, or an agent, picked. Let me show you a bug that lives on a path nobody picked.

## 5. Tests green, dashboard doubled

We asked the agent to add a retry for when the load times out. It did, the tests were green, we merged. Next morning the revenue dashboard shows double, because the first call was slow, not dead, and both calls landed.

## 6. One step already has six branches

Let's draw everything that can happen after one ordinary step. That's already six branches. And each one has its own next steps.

## 7. And every branch splits again

Take just the slow branch. The reply comes back, or our timer rings first and sends a retry. Now there are two calls out at the same time.

## 8. Our bug is one path in the tree

Here's our bug: one path, five steps deep. Nobody wrote a test for it, because nobody thought of it. And this is a tiny tree.

## 9. billion possible paths after 20 steps, with only 3 choices per step

If every step had only three possible next things, 10 steps is about 59,000 paths. 20 steps is about three and a half billion. And real systems have more than three choices per step.

## 10. quintillion orders 20 events can land in

And that's only which things happen. The same events in a different order is a different path. 10 events can land in about 3.6 million orders, 20 events in this many.

## 11. A test walks one path. Five tests walk five paths.

So that's the gap. Checking out, loading a batch, sending a notification: the logic is simple. The tree is what makes it hard. We want a check that covers the whole tree.

## 12. A check that covers the whole tree

This check exists, and it has a name: formal verification. You write one rule in plain words. The agent writes a small model of the steps. A tool called a model checker walks every branch, and it can, because many paths end in the same state and it checks each state once.

## 13. The rule is one line of the model

This is the actual model, in a language called TLA+. You don't need to read TLA+. The one line you need to read is the rule at the bottom, and it says exactly what we said in English.

## 14. The checker finds it in 5 steps

We run the checker, and in under a second it hands back the path: send, retry, first lands, retry lands. That's the same path as the red line in our tree. Nobody had to think of it.

## 15. The fix we already knew

The fix is old and boring: an idempotency key. Each load carries a batch_id, and the warehouse ignores a batch it already has. The agent adds it, and we run the checker again.

## 16. With the key, every path is safe

Green, and this green means something different from test green. It means every path in the model keeps the rule. [Here, play the recorded demo of the agent doing all of this.]

## 17. A proof doesn't walk the tree at all

A model checker walks a tree with limits, like at most 2 attempts. A proof goes further: it shows the rule holds at the start, and that each step keeps it true. That's how math proves things for every number: true for the first, and each one passes it to the next.

## 18. steps to a DynamoDB design bug Amazon found with TLA+

This isn't new. Amazon wrote about it in 2015: TLA+ found a DynamoDB bug whose shortest path was 35 steps. So why weren't we all doing this?

## 19. person-years to verify the seL4 kernel

Because it was really expensive. Proving the seL4 kernel, about 8,700 lines of C, took about 25 person-years for the whole project. Specialists only.

## 20. What changed: the agent writes the model and the proof now.

What changed is who writes these files. Boris Cherny says he used TLA+ and Lean without knowing either language well, because the model is good at both. That's what makes this practical for normal teams like ours.

## 21. entry points in 123 libraries proven never to crash

A sign of scale: Claude turned existing fuzz tests into specs and wrote proofs that these entry points never crash, for any input under 64 MB. Note the scope: entry points, with a size limit. The scope always matters, and we'll come back to that.

## 22. Let the question pick the tool.

Now a quick tour. You don't need to remember tool names. Remember the question you're asking, and the question picks the tool.

## 23. Four questions, four tools

TLA+ is the default for 'things happen in a bad order', in any language. Hypothesis runs inside pytest and throws generated inputs at real Python code. Coyote is Microsoft's tool that takes over the scheduler in .NET tests. Lean is for real proofs, the language the Riemann proof was written in.

## 24. For Python, try Hypothesis first

This is the easiest first step for the data scientists here. You state a property instead of an example, and Hypothesis searches for a counterexample. Without the batch key it finds batch equals [0] in under a second. With the key, it passes.

## 25. Next: languages where the rules live inside the code.

One look at the future. In Bend 2, by Victor Taelin, you write laws next to the code, and the compiler rejects any change that breaks one. So there's no separate model to fall behind. It's young, and its own README says to expect bugs, so it's not for production yet.

## 26. So is a green check enough?

This is the most common reply under every post about this, and it's a fair question. There are two doubts: is the rule right, and does the model still match the code.

## 27. A one-word typo, and it's all green

I put a typo in our model: attempts equals zero instead of greater than zero. Now nothing can ever load, so nothing loads twice, and the check passes even without the fix. The check proved something true about a broken model.

## 28. A check that you have never seen fail proves nothing.

The first answer is built into the skill: break the code on purpose and watch the check go red. Also check that the good thing can happen at all: our 'never loaded' check should fail, and with the typo it didn't. That's how you catch it.

## 29. A proof shows the code keeps your rule. Only you can say the rule is right.

The second answer is you. Your job moves from reading every line to reading the rule and the list of what it leaves out. And a model is a file next to the code, so the skill records which files and which commit it covers, and reruns when they change.

## 30. How a good verify skill works

This is what the pstack skill does, and what our own version will do. It picks the promise where a bug hurts most, proves the check can fail, reports findings instead of weakening the rule, and leaves one command the next agent runs on every change.

## 31. Send me your riskiest promise

Here's my ask. Don't verify everything: keep your tests. Pick one promise, the one where a bug cost you the most, write it as one sentence and send it to me. I'll pilot this with two or three teams, and what we learn becomes our own skill.

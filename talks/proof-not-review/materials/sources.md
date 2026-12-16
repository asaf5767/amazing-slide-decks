# Sources for the talk (checked 2026-12-16)

## Agents write more code than we can read
Boris Cherny (creator of Claude Code), post on X, 27 Dec 2025: in the last 30 days he landed 259 PRs, 497 commits, about 40k lines added, and every line was written by Claude Code.
Source: https://simonwillison.net/2025/Dec/27/boris-cherny/ (quotes his post). Self-reported, no independent check.

## Amazon and TLA+
Newcombe et al., "How Amazon Web Services Uses Formal Methods", Communications of the ACM, April 2015.
DynamoDB: the shortest error trace exhibiting the bug contained 35 high-level steps.
Source: https://lamport.azurewebsites.net/tla/amazon-excerpt.html and https://cacm.acm.org/magazines/2015/4/184701-how-amazon-web-services-uses-formal-methods/fulltext

## seL4
seL4 kernel: about 8,700 lines of C and 600 lines of assembler, proved correct in about 200,000 lines of Isabelle proof script.
Effort: about 25 person-years for the whole project, of which about 12 person-years for the kernel proof itself.
Source: Klein et al., "seL4: Formal Verification of an OS Kernel", CACM 2010; https://trustworthy.systems/projects/OLD/l4.verified/numbers

## Claude proves fuzz targets never crash
Anthropic research post, 22 Oct 2026: with Claude, 239 fuzz-test entry points across 123 open-source libraries (from OSS-Fuzz) were proven never to crash for any input under 64 MB.
Anthropic's own caveat: formally verified does not mean bug-free.
Source: https://www.anthropic.com/research/formal-verification (via secondary coverage; check before the talk).

## The Riemann hypothesis in Lean
20 Nov 2026: Levent Alpöge posted a Lean proof of the Riemann hypothesis, made with the help of Claude. On 21 Nov 2026 the Lean and Mathlib communities said the statement and proof check. Not peer reviewed yet, and at least one preprint disputes whether the formal statement says what it should.
Source: https://arxiv.org/pdf/2612.00887 and https://www.nacionale.com/en/articles/has-riemann-hypothesis-been-proved-levent-alpoge-claude-anthropic-claim-lean

## TLA+ checks designs
learntla.com FAQ: "TLA+ tests designs, not code."
Source: https://learntla.com/intro/faq.html

## The pstack verification skill
pstack, by Lauren Tan (poteto), Cursor. Skill: create-formal-verification-skill.
From the skill: "A check that you have never seen fail proves nothing."
From the skill: "Do not weaken the property or the model until it passes"
From the skill: "A pass covers the model or the bound, not the whole system."
Install in Claude Code: /plugin marketplace add cursor/plugins, then /plugin install pstack@cursor-plugins
Source: https://github.com/cursor/plugins/blob/main/pstack/skills/create-formal-verification-skill/SKILL.md

## Coyote (C#)
Microsoft Coyote takes control of the scheduler in .NET tests and explores the possible orders of async steps. Its README says teams in Azure used it to find hundreds of concurrency bugs before production.
Source: https://github.com/microsoft/coyote

## Bend 2
Victor Taelin announced Bend 2 on 17 Sep 2026: "a fast language that blocks AI mistakes via proof". Its README says: "BEND IS YOUNG. EXPECT BUGS AND REPORT THEM."
Source: https://github.com/bendlang/bend

## Our demo (run on 2026-12-16 with TLC and Hypothesis)
PipelineRetry.tla, no idempotency key: Invariant NeverLoadedTwice is violated, in 5 states. 7 distinct states found.
PipelineRetry.tla, with the batch_id key: No error has been found. 7 distinct states found.
PipelineRetry-typo.tla, a typo in Land: both checks pass, even the one that should fail. 3 distinct states found.
test_loader.py, no batch key: Hypothesis finds batch=[0] and the retry loads it twice. 1 failed in 0.62s

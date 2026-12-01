# Slide Studio v1 — from a material drop to a live talk

**Draft for approval · 2026-11-30**

Build a local studio for people who have material but may not have a story yet. It should turn that material into a live talk they would actually present: grounded claims, visuals the room can read, and motion that tells the audience where to look. The editable project and the thing you present are separate: edit in the studio, present the portable browser deck.

## The agreed workflow

1. **Drop materials.** Start from documents, spreadsheets, and images. A one-line audience and goal are optional. If the materials support two materially different talks, ask one focused question; otherwise, show the inferred purpose at the top of the board and let the presenter correct it.
2. **Find a story and its evidence.** The storyboard shows the proposed arc, each slide’s point and supporting visual, where the evidence came from, and unresolved gaps. Offer public research once per deck, off by default. When on, the studio can look up public benchmarks or assets without asking per search. Show what it added, cite it separately, and keep private upload details out of external queries. If evidence isn’t there, qualify the claim or leave it out; no invented stats or citations.
3. **Review the storyboard before the full build.** Let the user correct a beat and approve the board. Play one real evidence slide from the proposed deck, not a cover or generic style sample. It uses their materials when they support the point. Quiet and Stage should differ visibly on the same material; changing the dial does not alter facts, sources, or how much the audience must read.
4. **Build, review, and edit.** Show progress from things that actually happened: a file was read, evidence was linked, a slide rendered, or a check failed. Stage can spend extra time on **one or two custom visual moments**; the rest of the deck can stay quiet where appropriate. Edit copy and notes, swap an image, or reorder slides directly. Request an AI redesign of one slide, preview it, and keep the original until the revision is accepted. No full-deck rebuild for a local change.
5. **Present from a browser.** Fullscreen, click-to-reveal, forward and back, and a reduce-motion playback option independent of the creative dial. The portable presentation should play with the network disconnected and the studio server stopped. The studio itself uses a guided Claude Code setup like the video studio. A local UI and local project storage do **not** make AI generation offline.

## First proof: one data-backed live talk

Use a small, synthetic Hebrew-first fixture with mixed Hebrew/English labels and numbers: rough notes, a short prior deck or PDF, a table of adoption by month, and two product screenshots. Build a short talk around one claim: **adoption rose from 18% to 43% over the measured period**. That's 25 percentage points; the deck should not imply a release *caused* the increase just because it happened before it.

The evidence slide is the benchmark. In **Quiet**, the audience gets a clean trend and one click that highlights the comparison. In **Stage**, a click guides the audience from the full chart to the relevant dates and one annotated product screenshot. The still state tells the same story. A stronger Stage version helps the presenter make the point, rather than doing the same entrance animation louder.

| Build slice | Stop and check |
| --- | --- |
| **Prove the stage** | Hand-author the evidence slide and an adjacent slide from the fixture. Show Quiet and Stage, a legible Hebrew/English chart, a click reveal, and backwards navigation in a standalone browser file. If it doesn't look stage-ready, improve it before building the rest of the workflow. |
| **Connect the smallest full loop** | Drop the fixture → see a source-backed storyboard and real evidence preview → edit one beat → approve → build the short deck → make a focused edit → present the portable result offline. Use the same scene rendering for preview and playback. Stub the AI and research for the repeatable test; the preview uses actual source data. |
| **Finish the first release** | Verify a real Claude Code run and rehearsal via the guided setup. Add the supported first-release file types, per-deck public research with citations, resilient retries and review, and a static PDF for sharing. Keep presenter notes; only promise a separate offline presenter window if it actually works disconnected on the supported browser. |

## Proposed v1 boundaries

- **Inputs:** pasted notes/text, text-readable PDFs, prior PowerPoints as source material (not imported editable layouts), CSV and ordinary XLSX data tables, and PNG/JPEG photos and screenshots. Keep the original file and a source locator (page, slide, sheet/range, or image) when possible. Report unreadable files, tables or unsupported formats rather than silently dropping them. Long audio/video ingestion and blanket OCR of scanned archives are not in v1.
- **Visuals:** real screenshots and photos, readable charts with units and source values, timelines/diagrams when they explain something, and restrained iconography. Default to one takeaway and a visual that earns its space. Put explanation and caveats in notes if the audience doesn't have to read them on stage. Don't generate decorative images or ship a large template catalog to meet a slide quota.
- **Local project and rendering:** keep originals, the board, and the editable deck in one project. Use a fixed 16:9 browser stage with local fonts/assets. Let the app render validated slide content and a bounded set of motion cues; uploaded or fetched content is data, not a script or instructions for the runner. A custom visual may combine multiple cues without requiring an arbitrary-code editor. Check the existing stage/runtime patterns for reusable pieces, but don't depend on the old prototype working end to end.
- **Trust:** distinguish local file access, model-provider processing, and public web access in the UI. Scope the generation job to the selected project, don't give it raw browser account access or unrelated files, and verify those boundaries before accepting real uploads. A loopback server and CLI allowlists alone are not OS isolation. Research should be usable without being necessary: off, offline, or no useful results still yields a deck if the supplied sources suffice.
- **Deferred:** editable PowerPoint export, a freeform canvas, hosted accounts and collaboration, recording ingestion, and broad style/brand libraries. No prototype files need deleting or overwriting to start; no production/public data is required for the fixture.

## Release checks

- **Evidence:** spot-check the chart against the source cells, including units, timeframe, and the calculation. An intentional unsupported claim in the fixture gets flagged or removed. A repeatable test verifies research off stays off and research on uses only approved public scope and shows source URLs.
- **Approval and revision:** the full build doesn't start until the board is approved. A cancelled or failed job doesn't replace the last usable version. An accepted one-slide revision doesn't change other slides or their evidence links.
- **Stage:** open the rendered deck disconnected, without the studio server. Verify full screen, forward/back through reveals, stable end states, and no missing fonts or images. Reduced motion shows the same information. Check the worst Hebrew/English mix, chart labels, and dense slide at normal presentation size. Inspect the finished slides and key motion frames; a green layout check alone doesn't make a slide good.
- **Human proof:** rehearse the demo talk from the portable deck after making a small in-studio edit. The presenter can explain the comparison without narrating the interface and is willing to use the result without rebuilding it elsewhere.

[Reference review](../research/deck-studio-references.md) · No code or implementation stack approved by this draft.

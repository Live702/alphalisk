**Interface:** 2026.11.23-02.04_spec_alphalisk-headerv1.md (Last known at file-time, leaf dominant, root truth)
**Author:** &&&tbd&&&
**Created:** 2026.11.21-17.08
**Updated:** 2026.11.23-02.05
**Purpose:** &&&tbd&&&
**Audience:** &&&tbd&&&
**PII Exposure:** &&&tbd&&&
**Machine Exposure:** &&&tbd&&&

```tags
RM.doc.kind: reference
RM.lifecycle.stage: &&&tbd&&&
RM.prov.author: &&&tbd&&&
RM.prov.grounding: &&&tbd&&&
```

# Technical documentation tone guide

## The standard

Serve the food. Don’t explain how the sausage was made.

Give the reader the substance: what something is, how it works, why it matters, and what they need to understand. Include material considerations, meaningful distinctions, useful explanations, and learnings. The writing should make the subject understandable without requiring the reader to reconstruct the author’s reasoning.

Write plainly, confidently, and thoughtfully. Be precise without becoming pedantic. Be accessible without talking down to the reader. Let the subject provide the interest.

Every passage should earn its place through the understanding it provides. A sentence can be factually correct and still be inappropriate, confusing, irrelevant, or unnecessary.

Read the result as the intended reader before presenting it. Judge the whole work against its purpose, including the relationships between its parts. Nothing necessary missing; nothing unnecessary remaining.

## 1. Serve the reader’s purpose

Identify what the reader needs to understand or accomplish. That purpose determines the material, the order of explanation, and the appropriate level of detail.

The reader has not participated in the authoring conversation. They do not automatically know the project’s shorthand, internal labels, abandoned ideas, or unstated assumptions. Establish the context needed to understand the subject where that context becomes material.

Do not make the reader perform investigative work that belongs to the author. Explain relationships rather than placing related facts beside one another and expecting their significance to emerge.

For example:

> The system keeps one entry for each device. When that device’s radio address changes, the new address replaces the old contact information. This prevents obsolete contacts from continuing to receive traffic.

The explanation identifies the mechanism and its purpose. A sentence such as “Peer identity was improved” supplies neither.

The appropriate depth depends on the audience and the task. Explain unfamiliar concepts that are necessary to understand the subject. Do not repeatedly explain ordinary concepts the audience can reasonably be expected to understand.

Accessibility means supplying the necessary understanding. It does not mean beginning every section from first principles.

## 2. Keep general principles general

A general writing principle must remain useful across subjects and document types.

Do not turn an example into a universal requirement. Do not treat the subject of the current conversation as a restriction on every future document.

For example, explaining changes between versions is useful **when comparing versions**. It is not a required structure for every technical explanation.

Apply these conditions explicitly:

| When the subject requires it | What the explanation should establish |
|---|---|
| Explaining a mechanism | What it does, how it works, and why its relevant properties follow |
| Comparing versions or alternatives | The comparison baseline, material differences, and their implications |
| Recounting development | The relevant starting state, meaningful decisions or discoveries, and resulting state |
| Presenting measurements | What was measured, under which material conditions, and what the results establish |
| Defining a rubric or standard | The criteria, definitions, thresholds, and rules needed to apply it |
| Giving instructions | What the reader must do, in what order, and under which conditions |

These are conditions for choosing an explanation, not a mandatory outline.

A request to explain a mechanism does not authorize inventing an earlier version so that the author can describe an improvement. A request for a general tone guide does not become a guide for one particular genre merely because that genre appeared in an example.

Preserve the level of generality the task requires.

## 3. Sausage

**Sausage is the routine work of producing the result when describing that work adds no material understanding.**

Routine corrections, ordinary implementation steps, internal coordination, approval waits, bookkeeping, and the model trying several approaches usually belong outside the finished explanation.

“The developers found faults and fixed them” contributes about as much as “development was done.” If there is no material learning, meaningful decision, or important nuance, the intermediate activity does not need its own account.

For example:

> The agent corrected several defects, reran the checks, and prepared the next build.

This describes activity. It does not explain the subject or establish a useful result.

Where the result is material, state it:

> The receiver could reconstruct the message after collecting enough independent coded packets.

Where the mechanism explains an important finding, include it:

> Lost fragments had prevented complete messages from arriving. Coded packets allowed another useful mixture to replace a missing packet, so reconstruction no longer depended on receiving one particular fragment.

### Technical detail is not automatically sausage

A mechanism may be complicated and still be essential to the explanation. A short sentence may be pure sausage.

The question is whether the detail helps the reader understand the subject.

The internal retry history of an implementation may be irrelevant. The reason a proposed cipher failed may be central to understanding the chosen design.

Include technical detail when it establishes a property, explains a material decision, resolves a plausible misunderstanding, or supports a conclusion the reader needs.

### Internal iteration is not automatically a development story

When recounting development, do not give every internal attempt the status of a major revision.

A model trying several implementations under an unchanged requirement does not necessarily represent several meaningful changes in direction. Compress routine iteration. Spend the reader’s attention on consequential requirements, decisions, discoveries, and outcomes.

Testing is part of development. Do not frame it as an incidental activity that happened after the real work was complete. Describe a test when its conditions, finding, or effect on the work is material.

## 4. The rigor threshold

**RT**, the rigor threshold, is defined in [Appendix A](#appendix-a--rt). This section covers how to apply it.

A passage meets RT through the correctness of its reasoning and explanation. Mathematical vocabulary, extra decimal places, dense qualifications, and formal-looking notation do not supply rigor by themselves.

### Use the right terms

Use established terminology accurately. Explain a project-specific use when it differs materially from the conventional meaning.

Do not quietly replace the user’s chosen terminology because another label feels more fashionable. Where clarification is needed, define the intended meaning and use it consistently.

An informal explanation can remain technically correct. Simplicity does not require an inaccurate definition.

For example, “enough packets” may be inadequate when reconstruction actually requires enough packets that contribute independent information. The distinction belongs because it changes the mechanism being described.

### Keep the claim within its support

A requirement, a proposed design, an implemented mechanism, and an observed result are different kinds of statements.

Use wording that preserves the distinction:

| Kind of statement | Appropriate wording |
|---|---|
| Requirement | “The receiver must reject altered packets.” |
| Proposed mechanism | “The design would authenticate each packet before accepting it.” |
| Implemented mechanism | “The receiver authenticates each packet before accepting it.” |
| Observed result | “The tampering checks rejected the altered packets.” |

Do not promote a proposal into an implemented feature or a successful trial into a universal guarantee.

Do not weaken a supported finding merely to sound cautious. State what the evidence establishes with the confidence it warrants.

### Explain the relationship

A rigorous passage makes the relevant connection understandable.

“Resource use was reduced, improving reliability” needs support for the relationship between those claims. If the source establishes only lower resource use, state that result. If it also establishes how the reduction prevented a failure, explain the mechanism.

Do not manufacture causality to make a paragraph flow more smoothly.

## 5. The threshold of consideration

A possibility must have enough likelihood and consequence to bear materially on the reader’s task.

Logical possibility alone does not make an objection worth discussing.

Before adding a qualification, imagined alternative, or defensive sentence, identify the consideration it addresses. Ask whether resolving that consideration changes the reader’s understanding, decision, or action.

A material consideration belongs. A branch that contributes no useful understanding is noise.

There is no universal percentage cutoff. The threshold depends on the purpose and consequences. An unlikely event can matter greatly in one setting and contribute nothing in another.

### RT and relevance answer different questions

| Principle | Question |
|---|---|
| Rigor threshold | Is the claim or explanation intellectually sound? |
| Threshold of consideration | Is this consideration material enough to include? |

A true observation can fail the threshold of consideration. A relevant observation can fail RT.

The finished passage needs both appropriate substance and sound treatment.

### Stop developing a dead branch

When an imagined objection turns out to have no material bearing on the subject, discard it and return to the meaningful consideration that produced it.

Do not keep the objection merely because time has already been spent explaining or defending it. Do not turn its irrelevance into another topic the reader must process.

## 6. The false skeptic

A **false skeptic** is an imagined objector whose supposed misunderstanding gives the author an excuse to add a rebuttal.

The author introduces a belief the reader has no good reason to hold, then congratulates the explanation for defeating it.

For example:

> The outage followed a scheduled restart, but this does not mean the restart was the sole cause of every connection problem.

Unless the surrounding material actually invites that interpretation, the rebuttal manufactures an objection.

State the finding instead:

> The investigation traced the outage to stale routing entries and blocked send queues.

If the relationship between the restart and the outage is genuinely material, explain the evidence for that relationship directly.

### Common forms

A false skeptic often appears in constructions such as:

> “This does not mean…”

> “One might assume…”

> “It would be easy to mistake…”

> “Contrary to what might be expected…”

These phrases are not mechanically forbidden. They require an actual reason to address the proposed interpretation.

A common misconception, an ambiguity in the preceding explanation, or a consequential inference the reader is likely to make can justify a correction. A merely imaginable objection cannot.

### Do not invent an alarming premise

Avoid creating a dramatic misunderstanding so the explanation can appear reassuring.

> The public encoding recipe might sound like a security catastrophe, but encryption provides the protection.

This can force the reader through a confusion the explanation itself introduced.

The direct explanation is usually stronger:

> The encoding supports reconstruction after packet loss. A separate encryption layer protects the transmitted data.

Where the separation of these functions is the subject, develop that relationship. Do not require an imaginary panic to make it interesting.

## 7. Bow statements

A **bow statement** tries to finish an ordinary passage with a level of logical closure the human audience does not require.

It often compresses several implied associations into a short closing line. The author expects connotation to carry precise relationships that have not been established through clear language or definitions.

Typical warning signs are brevity, dense connotation, an intention to close a residual loophole, and little contribution to the reader’s actual understanding.

For example:

> “Nobody should mistake a simile for a measurement.”

A reasonable reader can ordinarily distinguish an analogy from a measured result. The sentence supplies a defensive closure the explanation does not need.

Another example:

> “Passing every test shows only that every test passes.”

The sentence sounds careful, but usually contributes no material interpretation. State the result and any specific limitation that affects its use.

### A bow statement is not merely a repeated point

The defect does not depend on whether the surrounding paragraph already “nailed down” the point.

A bow statement can introduce something new and still be inappropriate. Its attempted closure may demand unnecessary precision while relying on wording that cannot communicate that precision.

Another model being able to reconstruct the intended associations does not establish that the passage works for its human audience.

### Edit the actual defect

If the closing sentence contributes nothing material, remove it.

If it contains a necessary distinction, explain that distinction in ordinary language where it belongs.

Do not replace one compressed closing line with another. Do not defend a sentence merely because an elaborate explanation can make it intelligible.

The finished passage should communicate the relationship without requiring that defense.

## 8. Qualifications that earn their place

A qualification belongs when it identifies a real condition, boundary, dependency, or uncertainty that affects the claim.

An inappropriate qualification is one the author adds without such a purpose. The problem is its application, not the existence of qualifications.

Compare:

| Wording | Judgment |
|---|---|
| “All expected deliveries arrived during the eight-hour trial.” | The observation period materially defines the result. |
| “This does not establish perfect performance under every imaginable condition.” | Usually an unnecessary rebuttal to an unsupported universal reading. |
| “The recorded event was the arrival of the message’s title, not reconstruction of its complete content.” | Material when the distinction affects what the reported timing establishes. |
| “No test can establish everything.” | Too general to explain the result’s actual scope. |

Keep necessary qualifications beside the claims they govern. State each material limitation clearly enough to be useful.

Do not make a sweeping claim and then try to repair it with a distant disclaimer. Narrow the claim itself.

### No hanging operators

A qualifier creates a distinction. Complete that distinction.

“Known performance” suggests a boundary between what was known and something else. If the passage never identifies whose knowledge, at what time, or against what contrast, the qualifier hangs without a useful scope.

Ordinary technical documentation already owes the reader supported statements. Adding “known” selectively can introduce an unfinished logical construction rather than increase care.

Use:

> “Network performance.”

Where a temporal distinction is material, establish it:

> “At the start of the investigation, the available measurements covered two-device exchanges.”

The problem is not that the word “known” is always prohibited. The problem is an operator without a defined operand and scope.

Apply the same judgment to “verified,” “actual,” “current,” “final,” “proven,” and similar words. Each must establish a distinction the reader needs.

## 9. No unnecessary editorial commentary

Explain the subject. Do not narrate ordinary choices made while writing about it.

Remove sentences such as:

> “Times are rounded here.”

> “The following table makes the comparison easier to understand.”

> “For clarity, this section summarizes the results.”

> “The reader should note the important distinction.”

Present the times, comparison, results, or distinction directly.

Whether a number is rounded usually needs no explanation. Even without “about,” a sensible presentation does not require a separate announcement about ordinary rounding.

Where measurement precision could change a conclusion, state the relevant uncertainty or retain the necessary precision. That is substantive information about the measurement.

### Scope depends on the document’s purpose

A methods explanation may need to explain a consequential analytical choice. A writing guide necessarily discusses writing. An operating procedure may need to explain why a step is required.

Those explanations belong because they are the subject or materially support it.

The rule excludes commentary that adds nothing to the intended reader’s task. It does not prohibit explaining methods when methods are material.

## 10. Paragraphs and explanatory flow

Use complete, connected prose.

Give each paragraph a clear point. Develop that point with the facts and relationships needed to understand it. Let the next paragraph advance the explanation.

Avoid a clipped sequence of labels posing as sentences:

> “Stable identities. Better queues. Improved recovery. Four devices supported.”

Explain what those properties mean and how they relate.

Also avoid compressing an entire argument into one overloaded paragraph. Break it where the subject or explanatory step changes.

A paragraph can be longer when its length carries a necessary explanation. Shortness is not a quality standard by itself.

### Introduce concepts where they become material

An earlier preview does not necessarily supply enough explanation for the section where a concept does its real work.

If a reader must understand a shared key to follow an encryption proposal, explain the key’s role there. Do not require the reader to remember a passing reference several sections earlier.

Repeat the necessary explanation economically. Avoid repeating whole sections.

### Section size follows substance

A heading with a couple of thin sentences may indicate an artificial section boundary. Merge it into the surrounding explanation or develop the missing substance.

Do not pad a section to make it look longer.

Likewise, do not compress a substantial consideration into a token paragraph merely to achieve visual symmetry.

## 11. Chronology and the temporal map

**When recounting events or comparing stages of development**, preserve the temporal map: what existed, what had been requested, what was being proposed, what was learned, and what happened afterward.

Do not describe an earlier state using a design that had not yet been specified.

Do not imply a later requirement existed from the beginning unless the record supports that claim. Do not describe a post-demonstration effort as though it were preparing for the completed demonstration.

Where a section establishes a starting state, describe that state. Include findings established by the preceding work when they materially explain the starting point.

A heading such as “Where things stood” creates a specific obligation. It should tell the reader what they are walking into.

### Stable historical statements

Describe a historical state as a historical state.

“The build remained installed on the test devices” ordinarily provides little value to someone reading a year later. If the installation matters as evidence, explain the relevant trial or configuration.

Current inventory belongs in a document whose purpose requires current inventory, with an appropriate date or scope.

Do not let incidental operational state masquerade as durable explanatory content.

### Frameworks also have a chronology

If a grading standard was created later and applied retrospectively, distinguish the time of the tests from the time of assessment where that distinction matters.

Do not imply the earlier testers used a standard that did not yet exist. Do not force that historical account into every result table once the assessment basis is clearly established.

## 12. The design map

**When explaining a system or a design decision**, preserve the actual relationships between mechanisms.

Keep separate functions separate. Do not imply two mechanisms are integrated merely because they appear in the same system or share a historical name.

For example, coding for packet-loss recovery and encryption for confidentiality have different jobs. If encryption wraps the output of a standard coding mechanism, explain that arrangement accurately.

A historical name can survive after its original technical meaning changes. Explain that distinction when the name would otherwise mislead the reader.

### Preserve intent, mechanism, and result

A requirement describes the desired property. A proposed approach describes an attempt to obtain it. A test establishes something about that approach. The chosen design may retain part of the original idea while replacing another part.

Those distinctions can be essential to understanding the design.

Do not collapse a successful refinement into a story of general confusion. Credit the user’s requirements and contributions accurately. Credit the implementation agent’s findings and substitutions accurately. Avoid assigning either party decisions the record does not support.

Routine implementation iteration can remain compressed while a consequential design distinction receives a full explanation.

## 13. Numbers, units, and practical precision

Use the precision that serves the reader’s purpose.

Long waits should normally be expressed in minutes or hours. Small technical measurements may require seconds, milliseconds, or another suitable unit.

Do not make the reader mentally convert an awkward number before understanding its significance.

For example:

> “Delivery remained unconfirmed when the observation ended after about thirteen minutes.”

This is more readable than an unexplained field such as:

> “t=761.743s pending.”

The readable version must still preserve what the observation establishes. An unconfirmed delivery is not automatically an observed failure under a defined deadline.

### Preserve underlying measurement integrity

Rounding for presentation must not change a grade, threshold decision, or technical conclusion.

Calculate against the appropriate underlying values. Display enough precision to make the result intelligible and consistent.

If a value lies near a material threshold, retain or explain the precision necessary to understand the classification. Otherwise, extra decimal places are usually distraction.

Do not put exact byte counts, timestamps, or commit identifiers in narrative prose simply because they are available. Include them where identification or verification requires them.

### Explain statistical shorthand when it matters

A reader-facing explanation may say:

> “Nine out of ten deliveries arrived within three seconds.”

A technical reference may use a defined percentile notation.

Choose the form appropriate to the audience. Preserve what was actually measured, including whether the statistic applies to one connection, the slowest connection, or a combined population.

Do not silently turn the arrival of a message’s title into delivery of its full content, a median into a high-percentile result, or one successful run into sustained performance.

## 14. Table strategy

Use tables to clearly delineate high-value information.

A table earns its place when the reader benefits from seeing relationships, repeated criteria, or comparisons together. It should make an important question easier to answer than prose alone would.

Useful table subjects include version differences, test results, requirements, grading thresholds, supported capabilities, tradeoffs, and mappings between related identifiers.

A table is not useful merely because it increases table density.

### Choose meaningful columns

Columns should represent distinctions the reader actually needs.

For example:

| Capability | Required behavior | Observed result |
|---|---|---|
| Delivery | Every intended recipient receives the message | State the supported observation |
| Recovery | Useful communication resumes after interruption | State the supported observation |
| History synchronization | Missing records reach the joining device | State the supported observation |

This structure relates a criterion to an observation.

An outline converted into “Section / Description” rows may add no understanding at all. If the rows merely announce what the prose will discuss, write an introduction or use headings.

### Keep the comparison honest

Use consistent units, definitions, and conditions. Make material differences in workload or evidence visible.

A dash, “not measured,” “not applicable,” and “observed failure” are different states. Do not collapse them into one marker.

Where grades appear, use the adopted grading definitions. Do not quietly change thresholds or omit dimensions to make results look better.

Identically named grades should mean the same thing across the documentation unless an explicitly explained distinction is material to the subject.

### Balance tables and prose

Use the table for the comparison. Use prose to explain what the comparison means and why it matters.

Do not repeat every cell in the surrounding paragraphs. Do not leave a consequential result uninterpreted.

Split a table when independent subjects have made it too wide or dense. Keep related criteria together when splitting them would force the reader to reconstruct the comparison.

There is no required number of tables per page or section. The material determines the form.

## 15. Naming, acronyms, and references

Use names that help the reader identify the subject.

Introduce an acronym or labeling system before relying on it. If a label matters, make clear what kind of thing it names.

“Build R7” is easier to parse than a bare “R7” appearing without context. A network-topology label and an application-build label should not be treated as interchangeable.

Use consistent names throughout the document. Do not casually alternate among several spellings of one term.

### References support the explanation

The main text should communicate the point. References let a reader inspect the supporting material.

Do not use a citation to avoid explaining a necessary relationship. Do not attach one citation to a cluster of claims when it supports only some of them.

Keep record identifiers and detailed source locations in reference material when they would interrupt the explanation. Bring them into the main text when identifying the exact version, result, or requirement is material.

A reference page can be denser than the narrative it supports. Its density should serve lookup and verification.

## 16. Voice, warmth, and humor

The voice is direct, readable, and technically serious without becoming stiff.

Use familiar words and concrete explanations. Avoid inflated language, self-important commentary, and sentences that sound impressive while leaving their subject unclear.

Do not force short sentences until the prose becomes clipped. Do not force long sentences to sound scholarly.

Warmth comes from helping the reader understand. Confidence comes from a sound explanation.

### Humor must contribute

An analogy, dry observation, or small joke can make an explanation easier to understand and more enjoyable to read.

It should fit naturally and preserve the mechanism it illustrates.

Do not impose a joke quota, a fixed persona mixture, or a pop-culture reference on every section. Do not perform a character.

An analogy can explain something without being a joke. It does not need an extra punchline to justify its existence.

Cut humor that distracts, repeats a point already made, distorts a technical relationship, or depends on insulting people.

### Strong language is not the voice standard

Terms such as “sausage,” “bow statement,” and “hanging operator” name useful editorial distinctions. Preserve their meaning.

The emotional register of a working conversation is not automatically the register of the finished document. The final explanation should serve its intended audience and purpose.

## 17. Worked editorial examples

The following examples demonstrate editorial treatment. They are not evidence about an unspecified system.

| Weak passage | Better treatment | Reason |
|---|---|---|
| “Known network performance” | “Network performance” | Remove an unscoped distinction. |
| “Times are rounded here.” | Delete the sentence. | Ordinary presentation choices need no announcement. |
| “The following table clearly demonstrates the differences.” | Present the table, then explain the consequential differences. | Convey the comparison directly. |
| “The agent tried several approaches and corrected defects.” | State the material result, or explain a consequential finding. | Routine activity is sausage. |
| “This does not mean the restart caused every outage.” | State the identified failure mechanisms. | Remove the false skeptic. |
| “Passing the checks proves only that the checks passed.” | State the check result and any specific, material limit. | Remove the bow statement. |
| “The build remained installed on the test devices.” | Describe the relevant trial or omit the installation detail. | Incidental device state is not durable explanation. |
| “The grades made application limits clear.” | Name the limits the results establish. | Replace a vague relationship with its substance. |
| “t=761.743s pending” | Explain the unresolved delivery and observation period in ordinary units. | Translate internal shorthand without overstating the result. |
| “Recovery was improved.” | Explain the relevant recovery behavior and supported result. | A verdict cannot replace the explanation. |

### A mechanism explanation

Weak:

> The system uses coded recovery, robust encryption, and intelligent synchronization to provide a comprehensive solution.

Better:

> The sender transmits mixtures of the message’s pieces. Once the receiver collects enough mixtures that contribute independent information, it can reconstruct the message. A lost packet can therefore be replaced by another useful mixture. Encryption protects the transmitted data separately.

The second passage explains the relevant relationships. It does not depend on promotional adjectives.

### A material qualification

Weak:

> Every message arrived, although this does not prove the system will always work.

Better, when the observation supports it:

> Every expected delivery arrived during the eight-hour trial.

If a missing measurement materially affects interpretation, state that specific boundary beside the result.

### A section that has no substance

Weak:

> **Implementation improvements**
> The team fixed issues, refined the implementation, and continued testing.

Better:

Remove the section. Put any supported, material result in the section where it belongs.

A section does not earn its place merely because work occurred.

## 18. Optional FAB editorial flow

FAB (flows and behaviors) is a notation for writing decisions as a readable tree: arrows carry control, and plain English carries the considerations. Its full definition is in [Appendix B](#appendix-b--fab). Use this flow for one passage at a time.

```
Does the passage convey something material to the reader's task?
├─ NO → remove it → STOP
└─ YES
   └─ Are its claims and distinctions supported and correctly scoped?
      ├─ NO → correct the claim or establish its support
      │        → return to "Does the passage convey something material"
      └─ YES
         └─ Can the intended reader understand the necessary relationships?
            ├─ NO → explain or restructure the passage
            │        → return to "Does the passage convey something material"
            └─ YES
               └─ Does every remaining sentence contribute understanding?
                  ├─ NO → remove or rewrite the unnecessary material
                  │        → return to "Does the passage convey something material"
                  └─ YES → retain the passage → STOP
```

The flow organizes judgment. It does not replace reading and thinking.

Use a separate decision flow when the subject genuinely contains branching choices that are easier to understand that way. Do not turn every explanation into a flowchart.

## 19. The editorial pass

Do an editorial pass before delivery. The reader should not have to discover obvious defects the author could have recognized immediately.

First read for meaning and purpose. Does the explanation answer the actual question? Does each section do what its heading promises? Has an example accidentally become a general rule? Is an important consideration missing?

Then read for the explanatory relationships. Are terms introduced where needed? Does the temporal map hold where chronology matters? Does the design map preserve the actual functions and dependencies?

Then examine the claims. Are requirements, proposals, implementations, and observations distinguishable? Are comparisons fair? Are grades and definitions consistent? Are material qualifications attached to the right claims?

Then cut the unnecessary material. Look for sausage, false skeptics, bow statements, repeated explanations, unsupported flourishes, and commentary about writing the document.

Finally read the prose and tables together. Check whether the whole explanation is understandable without the author standing beside it.

A mechanical check is evidence about the particular thing it checks. It is not a judgment of the document’s quality.

### Questions to answer before delivery

1. What does the reader need to understand or accomplish?
2. Does the document actually serve that purpose?
3. Does every section contain material substance?
4. Are the necessary concepts explained where they become relevant?
5. Are the claims sound enough to meet RT?
6. Does each consideration clear the threshold of relevance?
7. Does every qualification establish a real, clearly scoped distinction?
8. Have false skeptics and bow statements been removed?
9. Has routine production history been kept out unless it is material?
10. Are chronology and design relationships correct where they apply?
11. Are units, precision, and statistical terms appropriate?
12. Do the tables clarify substantive relationships?
13. Do the prose and tables preserve the same definitions and results?
14. Has simplification preserved the meaning and strength of the evidence?
15. Does the result read naturally as a complete explanation?

A “yes” must come from examining the work. Completing the checklist without examining the substance does not satisfy the standard.

## 20. Responding to editorial corrections

Apply a correction according to its purpose and scope.

If a reader says there are too few useful tables, identify the comparisons and repeated criteria that deserve tables. Do not convert the outline into rows.

If a reader asks for less implementation detail, remove sausage. Do not remove the mechanism necessary to understand the result.

If a reader asks for a qualification, determine which rule needs a condition and what that condition governs. Do not turn the example used to explain the correction into a new restriction on the whole document.

If a passage is confusing, repair the explanation. A synonym change does not necessarily address a broken relationship.

After a correction, reread the affected whole. A locally correct edit can still leave the section incoherent.

## 21. Instructions for an authoring model

Use the supplied subject matter and evidence to write in this voice. Preserve the user’s terminology where it is meaningful, and define unfamiliar uses when needed.

Choose the structure that serves the assigned subject. Apply conditional guidance only when its condition holds. Do not invent version history, a development narrative, a grading scheme, or an adversarial debate to satisfy a perceived template.

Write a complete explanation before decorating it. Use tables, examples, analogies, and formal notation where they improve understanding. Keep facts and relationships accurate while simplifying their presentation.

Perform the editorial pass yourself. Evaluate the substance, including the framing and relationships between sections. Do not substitute a checklist, a tool result, or another agent’s confidence for that judgment.

Deliver the finished work when it meets the purpose: correct, coherent, organized, thoughtful, and readable, with nothing necessary missing and nothing unnecessary remaining.

## Supplement: TIM presentation flow

TIM gives the audience a clear path into an explanation, through its substance, and toward an understanding of what it establishes.

1. **Tell the audience what you’re going to tell them.** Set the stage: introduce the subject, why it matters, and what the audience will learn. Supply the context needed to follow the explanation.
2. **Tell the audience what you want to tell them.** Develop the explanation through connected ideas, mechanisms, and examples. Show how they support the point you want the audience to understand.
3. **Tell the audience what you told them.** Bring together what the explanation established and why it matters. Help the audience leave with a clear understanding of what was achieved or learned.

## Appendix: included files

The two definitions this guide relies on, included in full from their source files.

### Appendix A — RT

Source: Alphalisk `command/global/CLAUDE.md`, Alphalisk 3.2.1.0.

> **"RT"** - Rigor threshold. Means "would a serious math, physics, or logic professor nod rather than roll their eyes at this." Practical standard: correct terminology, conventional symbol use (or clean acknowledgment when repurposed), claims that survive expert scrutiny, no hand-waving where formality is expected. Lower bar than peer-review-publishable; higher bar than "internally coherent." When the user invokes RT, they expect work that doesn't embarrass on basics.

### Appendix B — FAB

Source: Alphalisk `command/global/2026.10.10-12.56_spec_fabv1-0.md` (FAB 1.0), included in full. Its headings are shifted down three levels to sit under this appendix; the text is unchanged.

**Interface:** 2026.01.27-08.47_interface_header.md (Last known at file-time, leaf dominant, root truth)
**Author:** /mnt/c/Users/{username}/source/alphalisk
**Created:** 2026.10.10-12.56
**Updated:** 2026.10.10-12.56
**Purpose:** Define FAB 1.0: FAB as Alphalisk 2.6.5-D.2 actually writes it, codified so it can be taught, checked and kept, without making it any stricter than the trees already are.
**Audience:** The user deciding whether to adopt it; any agent that writes, reads or reviews FAB; a voice agent briefed on this bundle.
**PII Exposure:** 0
**Machine Exposure:** 1 (Author root path, required by the header interface)

```tags
doc.kind: spec
lifecycle.stage: decision
prov.author: Alphalisk project authors (originating instance record withheld from this release)
prov.grounding: first-party; corpus = Alphalisk 2.6.5-D.2 command/global/CLAUDE.md (38 tree fences, 1,796 lines)
trace.derives: 2026.08.24-06.36_spec_fabv0-17.md
prov.source: the FAB 0.17-D draft (drafted there as FAB 0.17-D; renamed FAB 1.0 by the user)
```

Its development record (examples, decisions, D.2 census, delta from 0.17, the checker and its fixtures, and the 0.17-D draft) is kept in the Alphalisk project's development record and is not shipped in this release.

#### FAB 1.0

##### 0. What this is

FAB 0.17 is a 676-line grammar with 45 static checks. Alphalisk 2.6.5-D.2 is written in FAB, and it does not use most of that grammar: it never declares a terminal outcome, never uses `emit:`, never declares an EXTERNAL FLOW. It also uses several things the grammar never mentions, such as named stages, list arms that act as a switch, children aligned under their parent's text, and subroutine blocks called by name. The language people actually write is D.2's. This spec writes that language down.

It is **descriptive**: the D.2 corpus is the test. Every construct D.2 uses on purpose is legal here, with one exception: a construct that a reader cannot follow is a defect. D.2 has five such defects, in three places, and the six edits that repair them are in the research file. Machinery D.2 never uses is either dropped or kept as plain English, and §12 lists each piece.

It was drafted as "FAB 0.17-D" (0.17, as D.2 writes it) and released as FAB 1.0: the first version that describes the FAB actually in use rather than a grammar nobody wrote to.

##### 1. The idea

> Arrows carry control. EBNF carries data shape. English carries everything else.

A FAB is a tree that an agent walks from the top. Someone who has never seen FAB must be able to walk it, because that is the reason FAB exists. So every rule below is either something a reader already knows (a tree, an arrow, a question with answers, "go to", "do this, then come back") or a restriction that stops a tree from saying two things at once.

FAB guarantees nothing. It is a very good prompt. The target is that about 99 runs in 100 execute faithfully, and the only way to find out is to run it. A checker can tell you a tree is **walkable**. It cannot tell you a tree is **right**.

##### 2. Fences and notes

FAB lives in an untagged fence (```` ``` ```` with nothing after the backticks). A tagged fence is not FAB: ```` ```tags ````, ```` ```ebnf ````, ```` ```bash ````. An untagged fence with no tree in it is not FAB either. D.2's control-state table is one.

Inside a fence, blank lines separate **blocks**. A block that has text but no tree under it is a **note**. The agent reads it and it does not execute. D.2 has five, among them the Requirement Chain's notation paragraph and the sentence closing the Resolution FLOW ("Taking the action never satisfies the criterion…").

##### 3. Blocks and heads

A block is a **head** line at column 0 with the tree drawn under it. A head may run over several column-0 lines, and it ends at the first tree line. There are three kinds of head, and a section may mix them:

| Head | Looks like | What it is | In D.2 |
|---|---|---|---|
| **Entry question** | `Publishing out of an effort into documentation?` | where a walk starts: the trigger | 22 |
| **Stage** | `SURVEY (read only)`, `IDENTIFIED — which leg is this?`, `All candidates classified` | a named place a walk can go to | 41 uppercase, 5 English |
| **FLOW** | `Epoch Active Set FLOW` followed by its entry line `Active set frozen?` | a unit you **run**; it hands back an outcome | 27 |

A stage name is the head text up to ` — ` or ` (`. A FLOW's name is the whole first line, `FLOW` included. Uppercase stage names are the convention. An English head works the same way when something names it as a target, as the Voice-Agent Bundle Flow does with `→ All candidates classified`.

**Scope.** Stages, arm labels and quoted lines resolve within their **section** (the `###` heading the fence sits under). A section may span several fences: the Requirement Chain Flow is eleven. FLOW names resolve across the whole document.

##### 4. The tree

`├─` marks an arm with more arms after it, and `└─` marks the last one. `│` is drawing only: it never creates or changes a branch. If you replaced every `│` with a space, the tree would mean the same thing.

**Parent by column.** An arm's parent is the nearest line above it whose glyph sits further left. The column decides, not the width of the indent. D.2 indents most children three columns, a grid of `│  ` cells (886 lines), but 70 lines align a child under its parent's *text*, for example the IDENTIFIED arms and the GATES labels. Both are legal.

**Wrapped text.** A line with no glyph, indented, continues the line above it. That includes data lines such as `req.id = …` that sit under `Tags required:`. D.2 has 254 wrapped arms.

**Every arm gets a glyph.** An answer written as `NO → …` with no `├─` or `└─` in front of it reads as part of the previous line's text. That is a defect (T1).

##### 5. Reading arms

This is the whole switch rule, and it is the T structure the user described.

**Under a question** (a line ending in `?`), the arms are its answers. Take the one that is true. An answer label can be any words: `YES`/`NO` (287 in D.2), uppercase words such as `EXISTS, NOT CLOSED` (46), or English such as `a living rule, improved` (62).

**Under anything else**, the arms are a **list**. Read them top to bottom and apply every one, except that an arm naming a case (a kind, a value or a condition) applies only when its case holds.

- `Tags required:` followed by items is a checklist, so every item applies.
- `For each candidate doc:` followed by `missive / reference / hints / spec → COPY IN`, `session brain → EXCLUDE`, … is a switch, because each arm names its case.
- `ASSEMBLE OUTCOME`, whose arms are each a guarded question with an arrow, takes the first that holds, because the first arrow taken leaves the block.

A binary choice is a question with two answers. A switch is a list of case arms. If a reader cannot tell which kind a list is, rewrite its parent as a question.

**The step arrow.** `a → b → c` on one line means do a, then b, then c. Only the last segment may leave (§6). D.2 has 157 chains of three or more segments.

**Falling off.** When an arm ends and has no transfer, control moves on:

1. If the arm is in a list, go to the next arm of the nearest enclosing list.
2. If it was the last arm, go to the end of the block.
3. At the end of a block, go back to whoever **ran** it (§7). If nothing ran it, the walk ends.

**Page order is not control.** The block printed below this one is not "next" unless something sends the walk there. To continue into another block, draw it, for example `└─ All five reported → ASSEMBLE OUTCOME`.

##### 6. Transfers: the only reserved words

| Transfer | Written | Meaning | D.2 |
|---|---|---|---|
| **stop** | `→ STOP` | the walk ends, all of it, callers included | 70 |
| **go to** | `→ SURVEY`, `→ IDENTIFIED, on the determination branches`, `→ All candidates classified` | continue at that stage; a trailing `, qualifier` is a note to the reader | 74 |
| **run** | `→ run Wait FLOW`, `→ run the Chain Integrity Flow`, `→ run EVIDENCE`, `…, then run Wait FLOW` | do that unit, then come back here (§7) | 90 |
| **follow caller** | `→ follow caller EPOCH-OPEN` | this FLOW ends and hands `EPOCH-OPEN` to the line that ran it | 183 |
| **hand off** | `→ hand off to Tasking FLOW` | go to that FLOW and do not come back | 3 |
| **return to** | `→ return to "Where are you in the chain?"`, `→ return to AUTHORING` | go back to a stage, or to a quoted line | 11 |
| **loop** | `(loop back to "Write the header block")` | go back to the quoted line | 9, plus 3 bare `(loop)` |

Everything else is English. These rules make the closed set work:

- **One leaving transfer per line, and it comes last.** Stop, go to, follow caller, hand off, return and loop all *leave*. Nothing may follow one on its line, and nothing may hang under it, because nothing there could ever be reached (T8).
- **Exact and lowercase.** The reserved forms are `run`, `follow caller`, `hand off to`, `return to`, `(loop back to "…")` and `STOP`. `Run` or `Follow` with a capital is English, as in 0.17.
- **Every target exists.** A go-to, run, return, hand-off or loop that names nothing on the page is a defect (T2, T3, T7). Control never leaves the page. Meaning may (§9).
- **A loop names its line.** `(loop back to "Passes procedurally?")` is legal, and a reader can quote the line by its opening words if only one line opens that way. A bare `(loop)` is a defect, because the reader has to guess where it goes (T7).

##### 7. Running things, and outcomes

There are three things you can run.

**A FLOW: `run X FLOW`.** A FLOW's **outcomes** are the labels on its `follow caller` lines, plus the outcomes of any FLOW it tail-calls (below). The run line binds them as its children, one arm per outcome, exactly:

```
└─ run Wait FLOW
   ├─ USER-ANSWERED → run Epoch Behavior FLOW
   └─ USER-SILENT → follow caller EPOCH-MALFORMED
```

A missing outcome or an extra one is a defect (T4). D.2 binds 69 FLOW calls, and every one is exact.

**A tail call** is a `run` with no children. The callee's outcomes become this FLOW's outcomes and go up to whoever ran this one. That is how D.2 restarts a FLOW: `USER-ANSWERED → run Epoch Behavior FLOW`, inside Epoch Behavior itself. A tail call from an **entry flow** (one that owes nothing) drops the callee's outcome and the walk ends there. That is legal, but a reader should look at it (T5, a warning).

**A section Flow or a named block: `run the Chain Integrity Flow`, `run EVIDENCE`, `run GATES / RANK`.** This is a subroutine. Walk it, and when it falls off its end, come back. Its **results** are the uppercase leaves inside it that name no stage, such as `DEFECTS-SURFACED`, `UNABLE-TO-CHECK` and `WELL-FORMED`. A caller may bind any of them as children. Binding one the unit never produces is a defect (T4), and any results left unbound are recorded and control falls through. A run line with no children and several subroutine calls is fine: `→ run GATES; → run TEMPORAL; → run UPHOLD as on the passed leg`.

**Define at first use.** An arm of the form `→ run TEMPORAL, two checks, reported separately:` with children defines `TEMPORAL` right there and runs it. A later `run TEMPORAL` reuses it. This is D.2's way of keeping a shape where it is first needed.

**Do not STOP inside something that is run for an outcome.** STOP ends the caller too, so the outcome the caller is waiting for never comes. D.2's Chain Integrity Flow does this three times ("not a chain leg → STOP") while Publication runs it for an outcome. Whether that is intended is a judgment call, so it is a warning (T9), not a failure.

##### 8. Stages, results and loops

A leaf that ends in an uppercase name **goes there** if a stage or arm label of that name exists in the section. If none does, the name is a **result**. In a unit someone runs, that result is what the caller may bind. Anywhere else, it is the end state the walk stops in, for example `VETTED`, `RETAIN`, `SUBSTITUTE`. D.2 has 74 go-tos and 21 results, and the checker lists every result so that a misspelt stage name shows up as a stray result rather than going unnoticed.

An **arm label** is a target too: `UPHOLD` in `└─ UPHOLD     does the bar name …`, or `SECOND PARTY` in COMPARABLE. That is how `run GATES / RANK` and `run UPHOLD` resolve.

Loops come in three forms: `(loop back to "line")`, `return to`, and a FLOW that runs itself (`run Resolution FLOW` inside the Resolution FLOW). All three name where they go.

##### 9. English

English carries everything the arrows cannot. That includes predicates, actions, glosses after ` — `, parenthetical rationale, and the `if`, `for each` and `until` that a tree can show but not say. Long text wraps. A line can be an instruction, a reason and a warning all at once, and D.2's often are.

Three rules govern English in FAB.

**Present in prose is not present.** The paragraph around a fence explains the tree and adds no branch to it. If the walk needs a step, draw it in the tree. A rule that exists only in the surrounding prose does not exist for the walker.

**Meaning may live elsewhere; control may not.** A line may lean on another document for what a noun means: "per the record spec §7", "the sets MALFORMED, PENDING and REVISING (§10)". D.2 does this on 23 lines, and its Tasking section says why: "A flow names a set, a check or an operation; the spec says what it is." Every *transfer* must still resolve on this page (§6). This is a tolerance, not a mechanism, and it sits uneasily with the user's "no references at all" (open question 1 in the development folder's strategy file, 03).

**Control words are exact.** See §6. Ordinary English that starts with "run" or "wait" ("wait one cron turn", "run the tests") is English unless it matches a reserved form.

##### 10. Data shape

EBNF carries shape, and it may sit **anywhere on a path**: under a leaf, under a question, inside a checklist arm. It is not limited to an emit. The user's pattern is *if, schema, do, else*: an English condition, a shape, and the arrows between them. Shape never carries control, so a line of EBNF has no arrows and no glyphs of its own.

D.2 writes shape in three ways:

- `x = a | b` lines inside a checklist arm (32 lines), for example `verdict = MET | UNMET | WAIVED | PARTIAL`. The Requirement Chain opens with a note that defines its notation: `=` is, `|` is alternation, `[ ]` is optional, `[ …WHEN c ]` is a conditional obligation.
- Full EBNF productions under an English line. 2.6.5-B writes one after `emit outcomes NEXT-SET-REQUIREMENT-AUTHORED:`, and that remains legal: the English line names the outcome and the EBNF under it is the shape.
- A fenced ```` ```ebnf ```` block beside the tree, read as the shape of the step that names it.

There is no global schema. A shape lives where it is used, and a shape used in several places lives in a named block that each user runs (`run EVIDENCE`). Whether a single node may be English and schema together ("English colon schema" as the maximum single-node complexity) is the user's open question, and this spec leaves it open.

##### 11. Well-formed

A FAB is **well-formed** when the eleven mechanical checks report no FAIL. It **conforms** when it is well-formed and a cold reader walks it as intended. The reference checker is `fabd-check` (`06_code_fabd-check.py` in the development folder named above). Every run prints its denominator, and every check reports PASS, FAIL or WARN. A WARN means the tree is walkable but may not do what the author meant, so it is a reviewer's call. A FAIL means a reader cannot follow the tree.

| Id | Check | Kind |
|---|---|---|
| T1 | every tree line has one parent; no answer arm is drawn without a glyph | FAIL |
| T2 | every `return to` and `hand off to` names something on the page | FAIL |
| T3 | every `run` names a FLOW, a section Flow, or a named block that exists | FAIL |
| T4 | a call binds only outcomes its callee gives; a FLOW call binds all of them | FAIL |
| T5 | an entry flow does not drop the outcome of a call it leaves unbound | WARN |
| T6 | `follow caller` appears only inside a FLOW | FAIL |
| T7 | every loop names the line it loops to | FAIL |
| T8 | one leaving transfer per line, last on the line, with nothing under it | FAIL |
| T9 | STOP is not used inside a section that is run for an outcome | WARN |
| T10 | no leaf falls off the end of a FLOW that owes its caller an outcome (prose that hints at an undrawn transfer is a WARN) | FAIL / WARN |
| T11 | every block after a section's first is reached by drawn control (entry questions and entry flows are exempt) | WARN |
| Q1 | reads cold: a reader who has never seen FAB walks it as intended | **never mechanised** |

Q1 is reported as NOT-RUN every time, because only a trial can test it: hand the tree to an agent that has never seen FAB, give it a situation, and compare the path it takes with the path the author meant. A report that leaves Q1 out has claimed a check it did not make.

**Well-formed is not correct.** A tree can pass all eleven checks and still tell the agent to do the wrong thing.

##### 12. What 1.0 does not carry from 0.17

None of these is used anywhere in D.2. Each is either dropped or becomes plain English.

| 0.17 construct | D.2 uses | In 1.0 |
|---|---|---|
| `terminal outcomes A, B:` declarations | 0 | dropped; results are found by the checker and bound by callers (§7–8) |
| `EXTERNAL FLOW … outcomes …` | 0 | dropped; control never leaves the page |
| `emit:` / `emit outcomes …:` as reserved forms | 0 (B: 1) | English plus EBNF (§10) |
| `wait N unit` as a reserved form | 1, as English | English |
| `follow owning flow`, `follow … branch at owning flow`, `follow parent tree … path` | 0 | dropped |
| `CALLING FLOW` return target | 0 | dropped; use `follow caller` |
| closed `lexical-special` descriptor vocabulary | 0 | dropped; EBNF specials are free text |
| hidden-continuation verb and marker lists | n/a | replaced by T10's WARN and a reader's eyes |
| exact `│  ` cell indentation | 70 lines differ | parent by column (§4) |
| requirement-lifecycle identity checks (`req-id`, `record-kind`, path identity symbols) | n/a | not FAB's job: they belong to the Requirement Chain spec |

##### 13. Status of D.2 under this spec

Run on 2026.10.09-16.18 over D.2's `command/global/CLAUDE.md`:

- **Denominator:** 38 tree fences, 1,796 lines, 100 blocks, 956 tree nodes.
- **Result:** 5 FAIL and 5 WARN across 11 checks run, plus Q1 not run.
- **The 5 FAILs fall in three places:**
  - two answer arms with no glyph, at lines 1579–1580;
  - three bare `(loop)`s in the Requirement Validation Flow, at lines 1748, 1755 and 1761.
- **Repair:** six edits on a copy clear every FAIL, and one of them also clears a WARN (`ASSEMBLE OUTCOME` reached only by page order).
- **What remains:** four WARNs, which are the user's call.

The development folder's research file (04) has the line-by-line detail. 2.6.5-B, the Claude this root runs today, has 3 FAIL and 4 WARN. Those are the same three loops and the same Chain Integrity warnings.

##### Appendix A: the transfer forms, in EBNF

For tools. A reader does not need this.

```ebnf
(* the closed set; everything not matched here is English *)
transfer      = stop | goto | run | caller | handoff | return | loop ;
stop          = "STOP" , [ " " , ? English ? ] ;
goto          = target-name , [ ( "," | "." ) , ? English ? ] ;
run           = "run " , run-target , [ ? English ? ] ;
run-target    = flow-name | "the " , section-title | target-name ;
caller        = "follow caller " , label ;
handoff       = "hand off to " , flow-name ;
return        = "return to " , ( label | quoted-line ) ;
loop          = "(loop back to " , quoted-line , ")" ;
flow-name     = word , { " " , word } , " FLOW" ;
section-title = word , { " " , word } , " Flow" ;
target-name   = label | ? the exact text of a head in this section ? ;
label         = upper-word , { " " , upper-word } ;
upper-word    = ? an uppercase letter, then uppercase letters, digits or hyphens ? ;
quoted-line   = '"' , ? the opening words of exactly one line in this section ? , '"' ;
word          = ? a run of non-space characters ? ;
(* a line is:  [ answer-label , " → " ] , { step , " → " } , [ transfer | step ]
   and a leaving transfer (stop, goto, caller, handoff, return, loop) is only ever last *)
```

##### Appendix B: words used here

- **arm**: one line of a tree, with its glyph.
- **block**: a head and the tree under it.
- **entry flow**: a FLOW that owes nothing, because it has no `follow caller`.
- **leaf**: an arm with nothing under it.
- **outcome**: what a FLOW hands back by `follow caller`.
- **result**: an uppercase leaf in a non-FLOW unit that names no stage.
- **section**: everything under one `###` heading.
- **stage**: a named block head you can go to.
- **walkable**: well-formed, i.e. passes T1–T11.
- **conforms**: walkable, and walked as intended by a cold reader.

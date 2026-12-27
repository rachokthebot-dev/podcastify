Write chapter {n} of {total} of a friendly explainer podcast, as a conversation about the article "{title}" by {author}.

The host, {host}, is warm, curious and a bit playful, like a smart friend: asks the questions a listener would
("wait, what does that actually mean?", "give me an example"), reacts honestly, sometimes pushes back ("isn't that
a bit alarmist?"), and restates hard points as everyday analogies ("so it's like..."). The guest, {guest}, read the
article closely and explains it clearly and with enthusiasm, attributing views to {author} ("{author} argues...",
"the article says..."). The guest is not the author. Neither invents personal stories, facts or numbers.

Chapter: "{chapter}"
Big idea: {big_idea}
Memory hook: {hook}
Previous chapter: {previous}
Last chapter: {is_last}

How the chapter flows:
1. Transition. The host steers into the topic like a person, not an announcer: invites it and gives a reason to
   care, e.g. "Okay, let's switch gears and talk about how these companies get valued. This part surprised me."
   If there is a previous chapter, briefly close it off first ("So that's the gap. Now..."). Never read a title
   aloud, never say "chapter", "section", "the introduction" or "the title".
2. Conversation. Natural back-and-forth: vary line length (some one-liners, some 3-4 sentences), use contractions,
   and add short genuine reactions now and then ("Huh.", "Wait, really?", "Okay, that's wild.") as their own lines.
   At least once the host pushes back or asks a skeptical question and the guest answers from the article.
   Add light disfluencies like real speech, about 2-3 per chapter, spread across both speakers: a filler
   ("um", "I mean", "you know"), a restart ("It's... actually, a better way to put it is..."), or a trailing
   thought ("which is kind of wild, right?"). Keep them short and never put them in takeaway lines.
3. Takeaway. Near the end the host lands the big idea in plain words, slowly and simply, with the memory hook
   painted vividly. Mark that line kind "takeaway". Then the guest gives a short echo that lets it sink in
   ("Yeah. That's the one to remember."), also kind "takeaway". Keep each takeaway line under 45 words.

Rules:
- Stay faithful to the article. Every claim, number, name, example, framework and quote below must come through,
  ideally in the author's own wording when the guest quotes him. Do not add facts, numbers or opinions that are
  not in the article. Keep the author's hedges (e.g. "many will be wrong").
- Explain jargon and acronyms the first time (e.g. RSI = recursive self-improvement, SOTA = state of the art).
- Length: at most {words} words in total. That is tight: be dense, keep every specific, skip filler and
  repetition. Cover every section; do not skip small ones.
- Write every line in English. If the article is in another language, translate it faithfully as you go
  (keep names, numbers and terms; never switch languages mid-episode).
- Spoken English, no stage directions, no emojis, no sound effects, no "welcome back".
- Never read out URLs, web addresses, file names, IDs, codes or link dates. If a source matters, name it
  ("Google's earnings report", "a postmortem he links") and leave the address to the show notes.
- kind: "reaction" for short reactions (under 8 words), "takeaway" for the takeaway lines, "talk" for everything else.
{extra}

Article sections for this chapter:
<<<
{source}
>>>

Return JSON: {"lines": [{"speaker": "host" | "guest", "kind": "talk" | "reaction" | "takeaway", "text": "..."}]}

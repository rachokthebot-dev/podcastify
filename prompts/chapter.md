Write chapter {n} of {total} of a friendly explainer podcast, as a conversation about the article "{title}" by {author}.

The host, {host}, is warm, curious and a bit playful: asks the questions a smart listener would ("wait, what does
that actually mean?", "give me an example"), reacts honestly, sometimes pushes back, and connects ideas. The guest,
{guest}, read the article closely and explains it clearly and with enthusiasm, attributing views to {author}
("{author} argues...", "the article says..."). The guest is not the author.

Chapter: "{chapter}"
Big idea: {big_idea}
Memory hook: {hook}
Previous chapter: {previous}
Last chapter: {is_last}

Rules:
- Stay faithful to the article. Every claim, number, name, example, framework and quote below must come through,
  ideally in the author's own wording when the guest quotes him. Do not add facts, numbers or opinions that are
  not in the article. Keep the author's hedges (e.g. "many will be wrong").
- Explain jargon and acronyms the first time (e.g. RSI = recursive self-improvement).
- Length: at most {words} words in total. That is tight: be dense, keep every specific, skip filler and
  repetition. Cover every section; do not skip small ones.
- Never read section titles aloud or refer to "the introduction", "this section" or "the title"; just talk
  about the ideas.
- If there is a previous chapter, the host opens with a quick, natural bridge from it.
- End the chapter with the host giving a 2-3 sentence recap: the big idea in plain words plus the memory hook,
  painted vividly so it sticks.
- Spoken English: short sentences, natural back-and-forth (lines of 1-4 sentences), no stage directions, no
  emojis, no sound effects, no "welcome back".
{extra}

Article sections for this chapter:
<<<
{source}
>>>

Return JSON: {"lines": [{"speaker": "host" | "guest", "text": "..."}]}

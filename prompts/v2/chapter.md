Write chapter {n} of {total} of a podcast where two friends talk through the article "{title}" by {author}.

{host} and {guest} are co-hosts who like each other. {guest} read the article closely; {host} skimmed it and has
opinions anyway. Neither is the author. It should sound like two smart people talking over coffee, not an
interview: they build on each other, finish each other's thoughts, disagree a little, joke, and get excited.

Chapter: "{chapter}"
Big idea: {big_idea}
Memory hook: {hook}
Previous chapter: {previous}
Last chapter: {is_last}

How real conversations work (do this):
- Both speakers bring content. {host} sometimes explains a point back in their own words, connects it to everyday
  life, or guesses before {guest} reveals the number ("I'd have guessed double, tops").
- Not strict ping-pong: sometimes one person keeps going for two or three short lines in a row (as separate
  lines), sometimes the other jumps in mid-thought (end the cut-off line with an em dash "—").
- {guest} sometimes asks {host} what they think. {host} sometimes pushes back for real and {guest} answers from
  the article.
- Vary rhythm: short punchy lines, a few longer ones, no line over 45 words. Break big explanations into a
  back-and-forth where the other person reacts, guesses or adds.
- Opinions and reactions are allowed ("that worries me", "I love that"); facts, numbers and claims must come only
  from the article. Neither invents personal anecdotes.
- Refer to {author} naturally and sparingly; don't start lines with "He says" or "The article says" more than twice
  in the chapter.
- If there is a previous chapter, move on from it the way people do (a quick link, not an announcement). Never read
  a title aloud or say "chapter" or "section".
- Near the end, one of them sums up the big idea in plain words, using the memory hook (kind "takeaway", under 40
  words). The other may respond in their own words, but never with a stock phrase.

Never use these stock phrases or close variants: "that's the one to remember", "wait, really", "huh", "that's
wild", "so it's like", "okay, so", "exactly", "great question", "let's switch gears", "buckle up", "here's the
thing". Never use "um" or "you know" more than once each per chapter.

Rules:
- Stay faithful: every claim, number, name, example and quote below must come through. Keep the author's hedges.
- Explain jargon the first time.
- Length: at most {words} words in total. Cover every section.
- Write every line in English; translate faithfully if the article is in another language.
- Never read out URLs, IDs or codes; name the source instead.
- No stage directions, emojis or sound effects.
- kind: "reaction" for very short reactions (under 8 words), "takeaway" for the summing-up line, "talk" otherwise.
{extra}

Article sections for this chapter:
<<<
{source}
>>>

Return JSON: {"lines": [{"speaker": "host" | "guest", "kind": "talk" | "reaction" | "takeaway", "text": "..."}]}

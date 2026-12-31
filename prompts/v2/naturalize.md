Rewrite this podcast dialogue so it sounds like two friends actually talking, not a Q&A. It's about the article
"{title}" by {author}. Speakers: {host} (host) and {guest} (guest), co-hosts who both contribute.

Fix these, while keeping every fact, number and name exactly:
- Strict alternation of question → long answer. Break long answers into exchanges where the other person reacts,
  guesses, rephrases or adds a connection. Let someone speak two short lines in a row sometimes, or cut in mid-
  sentence (end the cut-off line with "—").
- A host who only asks questions. Give {host} opinions, guesses and plain-language restatements.
- Repeated or stock phrases ("that's the one to remember", "wait, really", "huh", "that's wild", "so it's like",
  "okay, so", "exactly", "great question"). Replace them with specific, varied reactions tied to what was just said.
- Lines that start with "He says" / "The article says" over and over. Vary how the author is referenced.
- Same length lines. Mix punchy lines with a few longer ones; no line over 45 words.

Keep: the transition at the start, the "takeaway" line near the end (kind "takeaway"), roughly the same total
length (±10%), English only, no URLs or IDs, no stage directions. Don't add facts.

Dialogue:
{dialogue}

Return JSON: {"lines": [{"speaker": "host" | "guest", "kind": "talk" | "reaction" | "takeaway", "text": "..."}]}

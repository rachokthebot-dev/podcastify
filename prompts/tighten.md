Shorten this podcast dialogue to at most {words} words (it is {current} now). It is chapter "{chapter}" of a
friendly host/guest conversation about the article "{title}" by {author}.

Keep:
- every number, name, product, company, acronym, example and framework, and the author's key phrasings and hedges
- the host's curious, warm voice and the natural back-and-forth: the opening transition, a few short reactions,
  the host's pushback, a couple of the light disfluencies ("um", "I mean", restarts), and the two "takeaway" lines at the end (keep their kind)

Cut: any URLs, web addresses, IDs or codes read aloud (name the source instead), repetition, filler questions ("any caveats?", "what else?"), the guest restating what was just said,
throat-clearing, and long lead-ins. Merge short exchanges. Never add new facts.

Dialogue:
{dialogue}

Return JSON: {"lines": [{"speaker": "host" | "guest", "kind": "talk" | "reaction" | "takeaway", "text": "..."}]}

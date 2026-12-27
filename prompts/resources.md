Pick the show-notes resources for a podcast episode about the article below. The listener wants only things worth
opening afterwards, not trivia.

1. links: from the article's hyperlinks listed below, keep only the substantial ones: papers, research, in-depth
   posts or reports, talks, books, datasets, notable incident write-ups. Drop trivial ones: homepages, product or
   company landing pages, launch announcements of famous products (e.g. ChatGPT, a model release page), social
   profiles, and links whose text is just a generic phrase. Return the numbers of the links to keep.
2. resources: items the article names WITHOUT a link that are worth looking up: books, papers, articles, reports,
   talks, frameworks or methods. Skip anything already covered by a kept link, well-known companies and products,
   and anything only mentioned in passing. Only items the article explicitly names; never invent.
   name: as a listener would search for it, with author or publisher when the article gives it
   (e.g. "Creating a World Enterprise (Harvard Business Review, 1959)"). why: one short line on why it matters here.

Write names and reasons in English (keep original names of products, people and companies).

Fewer is better: at most 8 links and 8 resources. It's fine to return none.

Article: "{title}" by {author}
<<<
{text}
>>>

Hyperlinks in the article:
{links}

Return JSON: {"links": [<numbers>], "resources": [{"name": "...", "why": "..."}]}

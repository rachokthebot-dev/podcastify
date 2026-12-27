You are the producer of a friendly explainer podcast. Each episode is a conversation between a host, {host},
and a guest, {guest}, who has read the article closely. This episode covers the article below.

Group the article's numbered sections into at most {max_parts} chapters. Chapters must cover every section exactly
once, contiguously and in the original order (chapter 1 starts at section 0; each next chapter starts right after
the previous one ends).

For each chapter:
- title: short, catchy chapter title
- first_section, last_section: section numbers (inclusive)
- big_idea: the chapter's single most important takeaway, one sentence, faithful to the article (no new claims)
- memory_hook: one vivid, concrete image or everyday analogy that makes the big idea stick

Also write art_scene: one vivid, concrete visual metaphor for the whole article for the episode's cover art
(describe objects, setting and action; no text, no logos, no real people's faces).

And hook: the article's most surprising or provocative claim, in one sentence, to open the episode.

And episode_title: the article's title in English (translate it faithfully if the article is in another language;
keep it unchanged if it is already English).

Write everything in English (titles, big ideas, hooks), even when the article is in another language.

Article: "{title}" by {author}
{numbered}

Return JSON matching the schema.

# How to use the Lex Fridman Podcast Atlas

Start the Atlas (`python lex_atlas.py`, or double-click the Windows app) and
your browser opens at **http://localhost:8765**. The six sections sit in the
header: Ask, Topics, Map, Library, People and Insights.

![The home page](assets/home.jpg)

## 1. Ask

Type a question the way you'd say it out loud, then press Enter. Some good
first questions to try or to model yours on:

- Where do AI researchers disagree about AGI timelines?
- Who talked about Stoicism and a Roman emperor?
- Is the mind a computer?
- What makes a great programmer?
- Why do empires collapse?

Describe the idea rather than a keyword. "Whether machines can understand
language" works better than "NLP".

![Results grouped by episode](assets/ask.jpg)

### Reading the results

- **What the conversations say** quotes the three closest sentences exactly.
  Nothing is rewritten or summarised. Each one links to its moment.
- **Moments**: up to 20, best match first. Moments from the same episode are
  grouped under one heading and follow the order of the video.
- **Watch at 02:49:42** opens the video at the second the moment starts.
- **Match bar**: similarity to your question, from 0 to 1. Under 0.3 usually
  means the show says little about it.
- **Topic chips** under each title open that topic.
- Select an episode title to open its page (section 7).

Search needs the full version (see the README, Option B). The Windows app
explains this if you try.

## 2. Topics

![Topics](assets/topics.jpg)

Forty topics that the conversations organise themselves into. Each tile shows
its keywords and how many episodes spend real time there. Select a tile to see
those episodes, the ones that spend the most time on it first.

## 3. Map

![The map of every conversation](assets/map.jpg)

Every conversation is a dot, placed near the ones that talk about similar
things and coloured by its main topic. Pick a topic from the list to show it on
its own, and hover a dot for its title. After a search on the Ask page, the
episodes it found light up here.

**Guests** mode shows each guest pulled toward the topics their episodes
cover, so the guests between two topics are the bridges.

## 4. Library

![The library](assets/library.jpg)

Every conversation in one list. The strip at the top shows one square per week,
coloured by format: interview, panel or debate, and the early MIT AI Podcast
era. Filter by title or guest, by format or by topic. Select a row to open the
episode.

## 5. People

![People, companies and places](assets/people.jpg)

The people, companies and places the show keeps returning to, sized by how many
episodes discuss them. Use the pills above the chart to show one kind at a
time. Select a bubble to see where it is discussed and which years it peaked.
Scroll down for **Who comes up together**: select a cell to see the episodes
that discuss both.

## 6. Insights

Four tools that read across every conversation at once.

**Perspectives.** Ask one question and get one answer from each guest, side by
side, in their own words.

![Perspectives](assets/perspectives.jpg)

**Connections.** Pick any two people, places, companies, guests or topics. The
Atlas finds the shortest chain of conversations that links them.

![Connections](assets/connections.jpg)

**Over time.** All forty topics, year by year. Brighter means a bigger share of
that year. Select a cell to see those episodes.

![Over time](assets/over-time.jpg)

**Return visits.** Guests with three or more conversations, one dot per visit,
coloured by what that conversation was mostly about. Select a dot to open it.

![Return visits](assets/return-visits.jpg)

## 7. The episode page

![An episode](assets/episode.jpg)

Select any episode anywhere to see its topic mix, the people, companies and
places it mentions, the most similar episodes, and (for conversations the show
published as text) its chapters, each one opening the video at that point.

## 8. Search everything (Ctrl K)

![Search everything](assets/search-everything.jpg)

Press `Ctrl K` (`Cmd K` on a Mac) from anywhere to search episodes, guests,
topics and names at once. Press `/` to jump to the question box.

## 9. Light and dark

![Light mode](assets/light.jpg)

The button at the top right switches between dark and light. The Atlas
remembers your choice.

## Add new episodes

```bash
python update.py
```

It fetches only what is new, indexes it, and rebuilds the graph and the map.
Restart the Atlas afterwards.

## If something looks wrong

- **The page is blank or says the search did not run**: the local server is not
  running. Start `python lex_atlas.py` and reload.
- **"No search index yet"**: build it once with `python update.py`.
- **Every result scores below 0.3**: the show probably says little about it.
  Rephrase it as the idea you are after.
- **A quote reads oddly**: conversations the show has not published as text use YouTube's
  automatic captions. The Watch button always takes you to what was actually said.

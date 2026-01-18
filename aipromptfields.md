# Available Prompt Fields

The following fields can be used in `aiprompt.md` and will be replaced with dynamic data from Anki:

| Field Name | Description |
| :--- | :--- |
| `{front_content}` | The question/front side of the card (cleaned text). |
| `{back_content}` | The correct answer(s) from the back of the card. |
| `{user_answer}` | The answer typed or spoken by the user. |
| `{elapsed_time}` | Time taken to answer in seconds. |
| `{deck_name}` | Name of the deck the card belongs to. |
| `{easy_threshold}` | Setting: Time (s) for "Easy" rating. |
| `{good_threshold}` | Setting: Time (s) for "Good" rating. |
| `{hard_threshold}` | Setting: Time (s) for "Hard" rating. |
| `{language}` | The target language setting (e.g., "English"). |
| `{previous_conversation}` | History of previous chat messages (formatted string). |
| `{source_context}` | Additional context (currently maps to Deck Name + Card Type info). |

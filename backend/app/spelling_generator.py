"""Spelling word generator with OpenAI integration and template fallback.

Generates grade-appropriate spelling word lists.  When an OpenAI API key
is configured, words are dynamically generated via gpt-4o-mini for variety.
Otherwise, a curated set of template words (grades 1-6) is used.
Grades 7-12 reuse the grade 6 word pool.
"""

import random
from dataclasses import dataclass

from app.openai_client import generate_spelling_words


@dataclass
class SpellingWord:
    """A single spelling word with its hint and difficulty level."""
    word: str
    hint: str
    difficulty: str  # "easy", "medium", or "hard"


# ---------------------------------------------------------------------------
# Template-based fallback words by grade level
# ---------------------------------------------------------------------------

_GRADE_WORDS: dict[int, list[dict[str, str]]] = {
    1: [
        {"word": "cat", "hint": "A small furry pet that meows", "difficulty": "easy"},
        {"word": "dog", "hint": "A pet that barks and wags its tail", "difficulty": "easy"},
        {"word": "sun", "hint": "The bright star in the sky during the day", "difficulty": "easy"},
        {"word": "bed", "hint": "Where you sleep at night", "difficulty": "easy"},
        {"word": "hat", "hint": "Something you wear on your head", "difficulty": "easy"},
        {"word": "run", "hint": "To move your legs fast", "difficulty": "easy"},
        {"word": "big", "hint": "The opposite of small", "difficulty": "easy"},
        {"word": "red", "hint": "The color of a fire truck", "difficulty": "easy"},
        {"word": "fish", "hint": "An animal that lives in water", "difficulty": "medium"},
        {"word": "tree", "hint": "A tall plant with leaves", "difficulty": "medium"},
        {"word": "milk", "hint": "A white drink from a cow", "difficulty": "medium"},
        {"word": "ball", "hint": "A round toy you can throw", "difficulty": "medium"},
        {"word": "bird", "hint": "An animal with feathers that can fly", "difficulty": "medium"},
        {"word": "jump", "hint": "To push yourself up into the air", "difficulty": "medium"},
        {"word": "hand", "hint": "The part of your body at the end of your arm", "difficulty": "medium"},
        {"word": "blue", "hint": "The color of the sky", "difficulty": "hard"},
        {"word": "play", "hint": "To have fun with toys or games", "difficulty": "hard"},
        {"word": "come", "hint": "To move toward someone", "difficulty": "hard"},
    ],
    2: [
        {"word": "about", "hint": "Concerning or regarding something", "difficulty": "easy"},
        {"word": "water", "hint": "A clear liquid you drink", "difficulty": "easy"},
        {"word": "happy", "hint": "Feeling glad and joyful", "difficulty": "easy"},
        {"word": "house", "hint": "A building where people live", "difficulty": "easy"},
        {"word": "night", "hint": "The dark time when you sleep", "difficulty": "medium"},
        {"word": "sleep", "hint": "What you do in bed with your eyes closed", "difficulty": "medium"},
        {"word": "plant", "hint": "A living thing that grows in soil", "difficulty": "medium"},
        {"word": "table", "hint": "A piece of furniture you eat at", "difficulty": "medium"},
        {"word": "mouse", "hint": "A small animal with a long tail", "difficulty": "medium"},
        {"word": "laugh", "hint": "The sound you make when something is funny", "difficulty": "hard"},
        {"word": "friend", "hint": "Someone you like to spend time with", "difficulty": "hard"},
        {"word": "school", "hint": "A place where children learn", "difficulty": "hard"},
        {"word": "please", "hint": "A polite word when asking for something", "difficulty": "hard"},
        {"word": "would", "hint": "Used to talk about something possible", "difficulty": "hard"},
        {"word": "climb", "hint": "To go up something using hands and feet", "difficulty": "hard"},
    ],
    3: [
        {"word": "because", "hint": "A word that gives a reason", "difficulty": "easy"},
        {"word": "before", "hint": "Earlier in time", "difficulty": "easy"},
        {"word": "animal", "hint": "A living creature that is not a plant", "difficulty": "easy"},
        {"word": "family", "hint": "Your parents, siblings, and relatives", "difficulty": "medium"},
        {"word": "garden", "hint": "A place where flowers and vegetables grow", "difficulty": "medium"},
        {"word": "listen", "hint": "To pay attention with your ears", "difficulty": "medium"},
        {"word": "island", "hint": "Land surrounded by water", "difficulty": "medium"},
        {"word": "people", "hint": "More than one person", "difficulty": "medium"},
        {"word": "enough", "hint": "As much as needed", "difficulty": "hard"},
        {"word": "thought", "hint": "An idea in your mind", "difficulty": "hard"},
        {"word": "through", "hint": "Going from one side to the other", "difficulty": "hard"},
        {"word": "caught", "hint": "Past tense of catch", "difficulty": "hard"},
        {"word": "believe", "hint": "To think something is true", "difficulty": "hard"},
        {"word": "imagine", "hint": "To create a picture in your mind", "difficulty": "hard"},
        {"word": "special", "hint": "Different from usual, important", "difficulty": "hard"},
    ],
    4: [
        {"word": "calendar", "hint": "Shows the days, weeks, and months of the year", "difficulty": "easy"},
        {"word": "remember", "hint": "To keep something in your memory", "difficulty": "easy"},
        {"word": "important", "hint": "Having great value or meaning", "difficulty": "medium"},
        {"word": "different", "hint": "Not the same as something else", "difficulty": "medium"},
        {"word": "separate", "hint": "To move apart or keep away from", "difficulty": "medium"},
        {"word": "February", "hint": "The second month of the year", "difficulty": "medium"},
        {"word": "beautiful", "hint": "Very pretty or pleasing to look at", "difficulty": "hard"},
        {"word": "knowledge", "hint": "What you know from learning", "difficulty": "hard"},
        {"word": "surprise", "hint": "Something unexpected", "difficulty": "hard"},
        {"word": "Wednesday", "hint": "The day in the middle of the work week", "difficulty": "hard"},
        {"word": "temporary", "hint": "Lasting only for a short time", "difficulty": "hard"},
        {"word": "chocolate", "hint": "A sweet brown treat made from cocoa", "difficulty": "medium"},
        {"word": "dinosaur", "hint": "A large reptile that lived millions of years ago", "difficulty": "medium"},
        {"word": "favorite", "hint": "The one you like the most", "difficulty": "easy"},
        {"word": "dangerous", "hint": "Something that could cause harm", "difficulty": "hard"},
    ],
    5: [
        {"word": "accomplish", "hint": "To finish or achieve something", "difficulty": "easy"},
        {"word": "adventure", "hint": "An exciting journey or experience", "difficulty": "easy"},
        {"word": "community", "hint": "A group of people living in the same area", "difficulty": "medium"},
        {"word": "environment", "hint": "The natural world around us", "difficulty": "medium"},
        {"word": "government", "hint": "The group that rules a country", "difficulty": "medium"},
        {"word": "immediately", "hint": "Right away, without delay", "difficulty": "hard"},
        {"word": "necessary", "hint": "Something that is needed", "difficulty": "hard"},
        {"word": "opportunity", "hint": "A chance to do something good", "difficulty": "hard"},
        {"word": "temperature", "hint": "How hot or cold something is", "difficulty": "medium"},
        {"word": "experience", "hint": "Something that happens to you", "difficulty": "medium"},
        {"word": "vocabulary", "hint": "All the words a person knows", "difficulty": "hard"},
        {"word": "restaurant", "hint": "A place where you go to eat meals", "difficulty": "hard"},
        {"word": "communicate", "hint": "To share ideas with others", "difficulty": "hard"},
        {"word": "appreciate", "hint": "To be thankful for something", "difficulty": "medium"},
        {"word": "independent", "hint": "Able to do things by yourself", "difficulty": "hard"},
    ],
    6: [
        {"word": "accommodate", "hint": "To provide space or make room for", "difficulty": "medium"},
        {"word": "acknowledge", "hint": "To accept or recognize something", "difficulty": "medium"},
        {"word": "conscience", "hint": "The inner sense of right and wrong", "difficulty": "hard"},
        {"word": "enthusiasm", "hint": "A strong feeling of excitement", "difficulty": "medium"},
        {"word": "exaggerate", "hint": "To make something seem bigger than it is", "difficulty": "hard"},
        {"word": "guarantee", "hint": "A promise that something will happen", "difficulty": "hard"},
        {"word": "mischievous", "hint": "Playfully causing trouble", "difficulty": "hard"},
        {"word": "occurrence", "hint": "Something that happens or takes place", "difficulty": "hard"},
        {"word": "privilege", "hint": "A special right or advantage", "difficulty": "hard"},
        {"word": "rhythm", "hint": "A regular pattern of beats or sounds", "difficulty": "hard"},
        {"word": "definitely", "hint": "Without any doubt", "difficulty": "medium"},
        {"word": "curiosity", "hint": "A strong desire to know something", "difficulty": "medium"},
        {"word": "fascinate", "hint": "To attract and hold attention", "difficulty": "medium"},
        {"word": "mysterious", "hint": "Hard to explain or understand", "difficulty": "medium"},
        {"word": "consequence", "hint": "The result of an action", "difficulty": "hard"},
    ],
}

# Grades 7-12 reuse grade 6 words since the template pool is limited.
# When OpenAI is configured, dynamically generated words are used instead.
for _grade in range(7, 13):
    _GRADE_WORDS[_grade] = _GRADE_WORDS[6]


def generate_spelling_list(
    grade_level: int,
    num_words: int,
) -> list[SpellingWord]:
    """Generate a list of spelling words for the given grade level.

    Tries OpenAI first; falls back to templates if unavailable.
    """
    # Try OpenAI first
    ai_words = generate_spelling_words(grade_level, num_words)
    if ai_words and len(ai_words) >= num_words:
        return [
            SpellingWord(
                word=w["word"],
                hint=w.get("hint", ""),
                difficulty=w.get("difficulty", "medium"),
            )
            for w in ai_words[:num_words]
        ]

    # Fallback to templates
    clamped_grade = max(1, min(grade_level, max(_GRADE_WORDS.keys())))
    pool = list(_GRADE_WORDS[clamped_grade])

    # If we need more words than available, repeat the pool
    while len(pool) < num_words:
        pool.extend(_GRADE_WORDS[clamped_grade])

    selected = random.sample(pool, num_words)
    return [
        SpellingWord(word=w["word"], hint=w["hint"], difficulty=w["difficulty"])
        for w in selected
    ]

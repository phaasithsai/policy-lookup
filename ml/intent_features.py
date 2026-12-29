import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def clean(text):
    return " ".join(re.findall("[a-z]+", re.sub(r"\{\{.*?\}\}", " ", text.lower())))


def features(text):
    words = text.split()
    yield from words
    for i, word in enumerate(words):
        if i:
            yield words[i-1] + " " + word
        padded = "^" + word + "$"
        for j in range(len(padded)-2):
            yield "#" + padded[j:j+3]

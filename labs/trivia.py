import html
import json
import re
import secrets
from urllib.request import urlopen
from .network import tls_context

from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from .models import Lesson

URL = 'https://opentdb.com/api.php?amount=50&category=17&type=multiple'
STOP = set('physics model models inside effect energy field motion change simple ideal light first second force temperature waves'.split())


def pool():
    # Share science batches across labs and back off after failed requests.
    questions = cache.get('science-bank', {})
    if cache.add('science-lock', True, 60):
        try:
            with urlopen(URL, timeout=3, context=tls_context()) as response:
                rows = json.load(response)['results']
            for row in rows:
                prompt = html.unescape(row['question']).strip()
                choices = [html.unescape(a).strip() for a in
                           [row['correct_answer'], *row['incorrect_answers']]]
                if prompt and len(choices) == len(set(choices)) == 4 and all(choices):
                    questions[prompt] = choices
            questions = dict(list(questions.items())[-2000:])
            cache.set('science-bank', questions, 86400)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
    return questions


def tokens(text):
    return {w.rstrip('s') for w in re.findall('[a-z]{5,}', text.lower()) if w not in STOP}


@never_cache
@require_GET
def trivia(request, slug):
    lab = get_object_or_404(Lesson, pk=slug)
    topic = tokens(lab.title)
    context = tokens(' '.join([lab.question, lab.law, lab.prompt, lab.correct]))
    matches = []
    for prompt, choices in pool().items():
        words = tokens(prompt + ' ' + choices[0])
        if topic & words or len(context & words) >= 2:
            matches.append(dict(prompt=prompt, choices=choices))
    secrets.SystemRandom().shuffle(matches)
    return JsonResponse({'questions': matches[:100]})

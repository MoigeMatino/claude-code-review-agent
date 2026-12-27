"""The idea behind each kind of problem: a short lesson in plain words, and where to read more.

One lesson per finding category. They're written by hand, not by Claude, so they're the same every
time, cost nothing, and can be checked. The links go to sources a junior can trust and keep using.
"""

from __future__ import annotations

# Only these sites may be linked: long-lived, free, and written by people who maintain the subject.
TRUSTED_SITES = (
    "owasp.org",
    "cheatsheetseries.owasp.org",
    "docs.python.org",
    "docs.djangoproject.com",
    "en.wikipedia.org",
    "refactoring.com",
)

LESSONS: dict[str, dict[str, str]] = {
    "security": {
        "title": "Never trust what comes from outside",
        "text": (
            "Anything a user, a file or another system sends you can be shaped by someone who "
            "means harm. Treat it as data, never as part of a command: hand it to the database as "
            "a parameter, escape it before it goes into a page, and check it before you act on it."
        ),
        "link": "https://owasp.org/www-project-top-ten/",
        "link_label": "The OWASP Top 10: the most common web security risks",
    },
    "correctness": {
        "title": "Check the edges",
        "text": (
            "Most logic bugs hide at the edges: the first and last item, an empty list, a date "
            "that is exactly today, a comparison the wrong way round. Write a test for each edge "
            "before you trust the middle."
        ),
        "link": "https://en.wikipedia.org/wiki/Boundary-value_analysis",
        "link_label": "Boundary-value analysis: testing at the edges",
    },
    "reliability": {
        "title": "Plan for things going wrong",
        "text": (
            "Networks drop, files go missing, and two requests arrive at once. Reliable code says "
            "what happens then: it handles the errors it expects, cleans up after itself, and "
            "never fails silently."
        ),
        "link": "https://docs.python.org/3/tutorial/errors.html",
        "link_label": "Errors and exceptions, in the Python tutorial",
    },
    "performance": {
        "title": "Count the trips",
        "text": (
            "Slow code is usually doing one expensive thing many times: a database query inside a "
            "loop, the same file read again and again. Ask how often a line runs when the data is "
            "a hundred times bigger."
        ),
        "link": "https://docs.djangoproject.com/en/stable/topics/db/optimization/",
        "link_label": "Database access optimisation, in the Django docs",
    },
    "maintainability": {
        "title": "Write for the next reader",
        "text": (
            "The next person to change this code might be you in six months. Clear names, small "
            "pieces and one way of doing each thing make it safe to change without breaking "
            "something else."
        ),
        "link": "https://refactoring.com/catalog/",
        "link_label": "The refactoring catalogue: small, safe ways to improve code",
    },
}

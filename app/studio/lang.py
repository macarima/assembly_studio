"""Korean and English text of the window.

T('한국어', 'English') gives the text in the current language. Texts that stay on the screen go through say() or
follow() instead, so that they change at once when the user picks the other language, also during a run.
"""
import shiboken6

LANGUAGES = (('ko', '한국어'), ('en', 'English'))

_now = 'ko'
_live = {}  # what is on the screen: key -> function that writes it again


def language():
    return _now


def T(ko, en):
    return ko if _now == 'ko' else en


def follow(key, write):
    """call write() now and after every change of the language; a later call with the same key replaces it"""
    _live[key] = write
    write()


def say(widget, setter, ko, en=None):
    """widget.setter(text); one text is enough if it is the same in both languages"""
    follow((widget, setter), lambda: getattr(widget, setter)(ko if en is None else T(ko, en)))


def set_language(code):
    global _now
    if code not in dict(LANGUAGES):
        raise ValueError(code)
    _now = code
    for key, write in list(_live.items()):
        owner = key[0] if isinstance(key, tuple) else key
        if isinstance(owner, shiboken6.Object) and not shiboken6.isValid(owner):
            _live.pop(key, None)  # Qt has deleted this part of the window
        else:
            write()

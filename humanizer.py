"""Conservative spoken English edits adapted from blader/humanizer 772ddef."""
import json
import re
import subprocess
import director
import creator_tools

CUE = re.compile(r'^(\s*(?:\[[^\]\n]*\]\s*)?(?:[A-Z][\w -]{0,24}:\s+)?)')
INTRO = re.compile(r"^(?:here['’]s what you need to know[.:]|here['’]s the thing:|it['’]s worth noting that|it is (?:important|worthwhile) to note that|let['’]s dive in[.!])\s+", re.I)
PLAIN = {
    "in order to": "to", "due to the fact that": "because",
    "at this point in time": "now", "in the event that": "if",
    "prior to": "before", "subsequent to": "after", "on a daily basis": "every day",
    "at the present time": "now", "a large number of": "many",
}
DIALOGUE = {"I am":"I'm", "I will":"I'll", "you are":"you're", "we are":"we're",
            "they are":"they're", "it is":"it's", "that is":"that's"}
PROTECTED = re.compile(r'''["“”‘]|(?<!\w)['’]|['’](?!\w)|https?://|\S+@\S+|\[|\]''')

def edit_line(line):
    prefix = CUE.match(line)[0]
    body = line[len(prefix):]
    if not body or PROTECTED.search(body):
        return line
    text = body
    while INTRO.match(text):
        text = INTRO.sub('', text)
    if text != body:
        text = text[:1].upper() + text[1:]
    rules = PLAIN
    if prefix.rstrip().endswith(':'):
        rules = {**PLAIN, **DIALOGUE}
    for phrase, short in rules.items():
        def replace(m):
            if m[0].isupper() or m[0][1:] != phrase[1:]:
                return m[0]
            return short[:1].upper()+short[1:] if m[0][0].isupper() else short
        suffix = r'(?=\s+\w)' if phrase in DIALOGUE else ''
        text = re.sub(r'\b'+phrase+r'\b'+suffix,replace,text,flags=re.I)
    return prefix + text if text.strip() else line


def polish(script, kind=None):
    if not isinstance(script,str) or len(script)>1500 or script.lstrip().lower().startswith('[lift]'):
        return script
    lines = script.split('\n')
    # If a quote crosses a shot boundary, keep the whole draft verbatim.
    quotes = re.compile(r'''["“”‘]|(?<!\w)['’]|['’](?!\w)''')
    if any(len(quotes.findall(line)) % 2 for line in lines):
        return script
    result = '\n'.join(edit_line(line) for line in lines)
    if kind == 'Story 3D' and len(lines)==1:
        boundary = r'(?<=[.!?])\s+'
        if len(re.split(boundary,result)) != len(re.split(boundary,script)):
            return script
    return script if len(result.strip())<12 else result


def suggest(script, mode="auto", leader="base"):
    guide=creator_tools.brief(mode,leader)
    first, sep, rest = script.partition('\n')
    prefix = CUE.match(first)[0]
    body = first[len(prefix):].strip()
    if not body or len(body)>300 or PROTECTED.search(body) or '[lift]' in prefix.lower():
        raise ValueError('Use an unquoted opening line up to 300 characters outside the locked lift story.')
    if not director._busy.acquire(blocking=False):
        raise ValueError('The local director is busy. Try again shortly.')
    try:
        if creator_tools.model()!='builtin':
            hook=creator_tools.external_hook(body,guide)
        else:
            proc=subprocess.run(['node',str(director.CINEMA/'hook.mjs')],input=json.dumps(dict(body=body,guide=guide)),
                                text=True,capture_output=True,check=True,timeout=90)
            hook=json.loads(proc.stdout.splitlines()[-1])['hook'].strip()
    except (OSError, subprocess.SubprocessError, IndexError, KeyError, ValueError) as exc:
        raise ValueError('Local AI unavailable. Check the director setup or use Clean up script.') from exc
    finally:
        director._busy.release()
    if re.match(r"^(?:I['’]m thrilled to announce|here['’]s the thing|let['’]s dive in|as an AI)\b",hook,re.I):
        hook=edit_line(body)
    if (not hook or len(hook)>300 or len(hook.splitlines())!=1 or PROTECTED.search(hook)
            or re.findall(r'\d+',hook)!=re.findall(r'\d+',body)):
        raise ValueError('The suggested opening changed protected details. Your draft is unchanged.')
    return prefix + hook + sep + rest

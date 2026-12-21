"""One change per experiment. No script, credential or financial data in scores."""
from types import SimpleNamespace
from vendor.learning.selectors import get_accuracy, EpsilonGreedyCandidateSelector
import random
import statistics
from collections import defaultdict

LABELS = {'base':'Standard cut','hook':'Opening emphasis','story':'Setup and reveal',
          'edit':'Gentle zoom','captions':'Two-word captions'}
SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments(
 clip_id TEXT PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE,
 variant TEXT NOT NULL, reason TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS performance(
 clip_id TEXT REFERENCES experiments(clip_id) ON DELETE CASCADE,
 platform TEXT, views INTEGER NOT NULL, likes INTEGER, held INTEGER, completed INTEGER,
 evidence TEXT NOT NULL, origin TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(clip_id,platform), UNIQUE(platform,evidence));
CREATE TABLE IF NOT EXISTS learning_settings(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER);
INSERT OR IGNORE INTO learning_settings VALUES(1,1);
"""


def record(db,clip_id,platform,views,likes,held,completed,evidence,origin):
    if platform not in ('YouTube','TikTok','Instagram','Facebook'):
        raise ValueError('Select a supported destination.')
    if type(views)!=int or not 0<views<=10**12:
        raise ValueError('Enter a positive view count.')
    if all(n is None for n in (likes,held,completed)):
        raise ValueError('Enter at least one performance count.')
    for n in (likes,held,completed):
        if n is not None and (type(n)!=int or not 0<=n<=views):
            raise ValueError('Use whole counts between zero and total views.')
    if held is not None and completed is not None and completed>held:
        raise ValueError('Completions cannot exceed three-second views.')
    if not db.execute("""SELECT 1 FROM experiments JOIN clips ON clips.id=experiments.clip_id
            WHERE clip_id=? AND status='approved' AND quality='passed'""",(clip_id,)).fetchone():
        raise ValueError('Select an approved, quality-checked automatic edit.')
    db.execute("""INSERT INTO performance(clip_id,platform,views,likes,held,completed,evidence,origin)
        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(clip_id,platform) DO UPDATE SET
        views=excluded.views,likes=excluded.likes,held=excluded.held,completed=excluded.completed,
        evidence=excluded.evidence,origin=excluded.origin,updated=CURRENT_TIMESTAMP
        WHERE performance.origin!='reported' OR excluded.origin='reported'""",
        (clip_id,platform,views,likes,held,completed,evidence,origin))


def report(db):
    enabled=bool(db.execute('SELECT enabled FROM learning_settings').fetchone()[0])
    groups=defaultdict(list)
    count=0
    for row in db.execute("""SELECT p.*,e.variant,c.source_path FROM performance p
            JOIN experiments e USING(clip_id) JOIN clips c ON c.id=p.clip_id
            WHERE c.status='approved' AND c.quality='passed'"""):
        count+=1
        if row['views']<100:
            continue
        for metric in ('held','completed','likes'):
            if row[metric] is not None:
                groups[row['platform'],row['variant'],metric,row['source_path']].append(row[metric]/row['views'])
    samples=defaultdict(list)
    for (platform,arm,metric,_),rates in groups.items():
        samples[platform,arm,metric].append(statistics.mean(rates))
    scores={'base':0}
    comparisons=[]
    for arm in list(LABELS)[1:]:
        deltas=[]
        for platform in ('YouTube','TikTok','Instagram','Facebook'):
            order=('held','completed','likes') if arm=='hook' else ('completed','held','likes')
            for metric in order:
                control=samples[platform,'base',metric]
                trial=samples[platform,arm,metric]
                if min(len(control),len(trial))<3:
                    continue
                diff=statistics.median(trial)-statistics.median(control)
                wins=get_accuracy([SimpleNamespace(data={'correct':value>statistics.median(control)}) for value in trial])
                comparisons.append(dict(platform=platform,variant=arm,metric=metric,
                       control=len(control),trial=len(trial),win_rate=round(100*wins),points=round(diff*100,2)))
                deltas.append(diff if wins>=.6 else min(0,diff))
                break
        # Autoresearch-style strict improvement. Never promote on a single viral post.
        if deltas and min(deltas)>=0 and statistics.mean(deltas)>=.03-1e-9:
            scores[arm]=statistics.mean(deltas)
    return dict(enabled=enabled,labels=LABELS,results=count,comparisons=comparisons,
                leader=max(scores,key=scores.get),scores=scores)


def choose(db,rng=random):
    state=report(db)
    if not state['enabled']:
        return 'base','Learning paused'
    if not state['comparisons']:
        counts=dict(db.execute('SELECT variant,count(DISTINCT source_path) FROM experiments JOIN clips ON clips.id=clip_id GROUP BY variant'))
        return min(LABELS,key=lambda a:counts.get(a,0)),'Collecting comparison data'
    candidates=list(LABELS)
    selection=SimpleNamespace(program_candidates=candidates,
        program_full_scores_val_set=[state['scores'].get(a,-1) for a in candidates])
    selected=candidates[EpsilonGreedyCandidateSelector(.2,rng).select_candidate_idx(selection)]
    return selected,'Current leader' if selected==state['leader'] else 'Exploring an alternative'


def assign(db,clip_id,decision=None):
    prior=db.execute('SELECT variant FROM experiments WHERE clip_id=?',(clip_id,)).fetchone()
    if prior:
        return prior[0]
    arm,reason=decision or choose(db)
    db.execute('INSERT INTO experiments(clip_id,variant,reason) VALUES(?,?,?)',(clip_id,arm,reason))
    return arm

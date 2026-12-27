#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect football fixtures from official competition sources into fixtures.json.

Sources (official only):
  * Premier League  -> premierleague.com data API (footballapi.pulselive.com)
  * LaLiga / Serie A / Bundesliga / Ligue 1 -> laliga.com public-service API
Every kickoff is stored in Asia/Riyadh (+03:00). Nothing is invented: a league
whose source fails is reported in coverage.json and its matches are kept from
the previous run (never fabricated).
"""
import datetime, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from names_ar import NAMES_AR

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
LALIGA_KEY = 'a6781bdf919c4264acafff29b78a8c37'   # public key used by laliga.com
RIYADH = datetime.timezone(datetime.timedelta(hours=3))
SEASON = 2026                                      # 2026/27 season year
BACK_DAYS, FWD_DAYS = 2, 14

LEAGUES = [
    dict(key='pl', leagueId=8,  league='الدوري الإنجليزي',
         source='premierleague.com', url='https://footballapi.pulselive.com/football'),
    dict(key='laliga', leagueId=11, league='الدوري الإسباني',
         source='laliga.com', url='https://apim.laliga.com/public-service/api/v1',
         slug='primera-division'),
    dict(key='seriea', leagueId=17, league='الدوري الإيطالي',
         source='laliga.com (Serie A feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='italian-serie-a'),
    dict(key='bundesliga', leagueId=25, league='الدوري الألماني',
         source='laliga.com (Bundesliga feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='german-bundesliga'),
    dict(key='ligue1', leagueId=35, league='الدوري الفرنسي',
         source='laliga.com (Ligue 1 feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='french-ligue-1'),
]
ORDER = {l['leagueId']: i for i, l in enumerate(LEAGUES)}


def get(url, headers=None, tries=3):
    h = {'User-Agent': UA, 'Accept': 'application/json'}
    if headers:
        h.update(headers)
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:                       # noqa: BLE001
            err = e
            time.sleep(1 + i)
    raise err


def pl_get(path):
    return get('https://footballapi.pulselive.com/football/' + path,
               {'Origin': 'https://www.premierleague.com'})


def laliga_get(path):
    return get('https://apim.laliga.com/public-service/api/v1/' + path,
               {'Ocp-Apim-Subscription-Key': LALIGA_KEY,
                'Origin': 'https://www.laliga.com'})


def ar(name):
    return NAMES_AR.get(name, name)


def _int(v):
    return None if v is None else int(v)


def iso(dt):
    return dt.astimezone(RIYADH).isoformat(timespec='seconds')


def live_text(elapsed_min):
    if elapsed_min is None:
        return 'مباشر'
    return 'الشوط الأول' if elapsed_min <= 45 else 'الشوط الثاني'


# ---------------------------------------------------------------- Premier League
PL_STATUS = {'U': 'scheduled', 'C': 'finished', 'L': 'live',
             'P': 'postponed', 'S': 'postponed', 'A': 'cancelled'}


def fetch_pl(win_start, win_end):
    season = pl_get('competitions/1/compseasons?page=0&pageSize=5&sort=desc')['content'][0]
    data = pl_get('fixtures?comps=1&compSeasons=%d&page=0&pageSize=500&sort=asc'
                  % int(season['id']))
    out = []
    for f in data['content']:
        ko = datetime.datetime.fromtimestamp(f['kickoff']['millis'] / 1000.0,
                                            datetime.timezone.utc)
        if not (win_start <= ko <= win_end):
            continue
        status = PL_STATUS.get(f['status'], 'scheduled')
        secs = (f.get('clock') or {}).get('secs')
        text = {'scheduled': 'لم تبدأ', 'finished': 'انتهت',
                'postponed': 'مؤجل', 'cancelled': 'ملغاة'}.get(status)
        if status == 'live':
            text = live_text(None if secs is None else secs / 60.0)
        home, away = f['teams'][0], f['teams'][1]
        out.append(dict(
            id='pl-%s' % int(f['id']), leagueId=8,
            start=iso(ko),
            home=ar(home['team']['name']), away=ar(away['team']['name']),
            homeScore=_int(home.get('score')) if status != 'scheduled' else None,
            awayScore=_int(away.get('score')) if status != 'scheduled' else None,
            status=status, statusText=text))
    return out


# ------------------------------------------------------- laliga.com feeds
LG_STATUS = {'PreMatch': 'scheduled', 'FullTime': 'finished', 'Finished': 'finished',
             'Live': 'live', 'FirstHalf': 'live', 'HalfTime': 'live',
             'SecondHalf': 'live', 'ExtraTime': 'live', 'Penalties': 'live',
             'Postponed': 'postponed', 'Cancelled': 'cancelled',
             'Suspended': 'postponed', 'Abandoned': 'cancelled'}


def lg_week(slug, week):
    d = laliga_get('matches?season=%d&competition=%s&week=%d' % (SEASON, slug, week))
    return d.get('matches', [])


def parse_lg_date(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))


def fetch_laliga_league(cfg, win_start, win_end):
    slug = cfg['slug']
    w1 = lg_week(slug, 1)
    if not w1:
        raise RuntimeError('no week 1 data for %s' % slug)
    season_start = min(parse_lg_date(m['date']) for m in w1)
    week = max(1, int((win_start - season_start).days // 7) + 1)
    cache = {}

    def getw(w):
        if w < 1:
            return []
        if w not in cache:
            cache[w] = lg_week(slug, w)
        return cache[w]

    for _ in range(8):
        ms = getw(week)
        if not ms:
            week += 1
            continue
        dates = [parse_lg_date(m['date']) for m in ms]
        if max(dates) < win_start:
            week += 1
            continue
        if min(dates) > win_end:
            week -= 1
            continue
        break

    merged = {}
    for w in (week - 1, week, week + 1):
        for m in getw(w):
            merged[m['id']] = m

    out = []
    for m in merged.values():
        ko = parse_lg_date(m['date'])
        if not (win_start <= ko <= win_end):
            continue
        status = LG_STATUS.get(m['status'], 'scheduled')
        text = {'scheduled': 'لم تبدأ', 'finished': 'انتهت',
                'postponed': 'مؤجل', 'cancelled': 'ملغاة'}.get(status)
        if status == 'live':
            text = live_text(None)
        out.append(dict(
            id='%s-%s' % (cfg['key'], m['id']), leagueId=cfg['leagueId'],
            start=iso(ko),
            home=ar(m['home_team'].get('nickname') or m['home_team']['name']),
            away=ar(m['away_team'].get('nickname') or m['away_team']['name']),
            homeScore=_int(m.get('home_score')) if status != 'scheduled' else None,
            awayScore=_int(m.get('away_score')) if status != 'scheduled' else None,
            status=status, statusText=text))
    return out


# ---------------------------------------------------------------------- main
def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    win_start = now - datetime.timedelta(days=BACK_DAYS)
    win_end = now + datetime.timedelta(days=FWD_DAYS)

    prev = {'games': []}
    prev_path = os.path.join(HERE, 'fixtures.json')
    if os.path.exists(prev_path):
        try:
            prev = json.load(open(prev_path, encoding='utf-8'))
        except Exception:
            pass
    prev_by_league = {}
    for g in prev.get('games', []):
        prev_by_league.setdefault(g.get('leagueId'), []).append(g)

    games, coverage = [], []
    for cfg in LEAGUES:
        try:
            if cfg['key'] == 'pl':
                got = fetch_pl(win_start, win_end)
            else:
                got = fetch_laliga_league(cfg, win_start, win_end)
            # never drop a still-relevant match from the previous run that the
            # source no longer lists (postponed / rescheduled edge cases)
            have = {g['id'] for g in got}
            for old in prev_by_league.get(cfg['leagueId'], []):
                try:
                    old_start = datetime.datetime.fromisoformat(old['start'])
                except Exception:
                    continue
                if old['id'] not in have and win_start <= old_start <= win_end:
                    got.append(old)
            games.extend(got)
            coverage.append(dict(leagueId=cfg['leagueId'], league=cfg['league'],
                                 source=cfg['source'], url=cfg['url'],
                                 lastSuccess=iso(now), matchCount=len(got),
                                 ok=True))
        except Exception as e:                       # noqa: BLE001
            kept = prev_by_league.get(cfg['leagueId'], [])
            games.extend(kept)
            coverage.append(dict(leagueId=cfg['leagueId'], league=cfg['league'],
                                 source=cfg['source'], url=cfg['url'],
                                 lastSuccess=None, matchCount=len(kept),
                                 ok=False, error=str(e)[:300]))

    # league display name comes from config so it never drifts per source
    name_by_id = {l['leagueId']: l['league'] for l in LEAGUES}
    for g in games:
        g['league'] = name_by_id.get(g['leagueId'], g.get('league', ''))
    games.sort(key=lambda g: (ORDER.get(g['leagueId'], 99), g['start'], g['home']))

    doc = {'generated': iso(now), 'tz': 'Asia/Riyadh', 'games': games}
    with open(prev_path, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    with open(os.path.join(HERE, 'coverage.json'), 'w', encoding='utf-8') as fh:
        json.dump({'generated': iso(now), 'leagues': coverage}, fh,
                  ensure_ascii=False, indent=1)
        fh.write('\n')

    print('wrote %d games' % len(games))
    for c in coverage:
        print('  %-28s %3d  ok=%s %s' % (c['league'], c['matchCount'], c['ok'],
                                         c.get('error', '')))
    missing = sorted({g['home'] for g in games} | {g['away'] for g in games})
    unmapped = [n for n in missing if not any(ch in n for ch in 'ءآأإئببتثجحخدذرزسشصضطظعغفقكلمنهوي')]
    if unmapped:
        print('teams without Arabic name (%d): %s' % (len(unmapped), ', '.join(unmapped)))


if __name__ == '__main__':
    main()

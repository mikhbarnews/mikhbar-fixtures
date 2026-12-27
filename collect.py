#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect football fixtures from official competition sources into fixtures.json.

Sources (official only):
  * Saudi Pro League -> spl.com.sa (api-sdp.spl.com.sa, the league's own data platform)
  * Premier League   -> premierleague.com data API (footballapi.pulselive.com)
  * LaLiga / Serie A / Bundesliga / Ligue 1 -> laliga.com public-service API
  * UEFA Champions League -> uefa.com match API (match.uefa.com)

Every kickoff is stored in Asia/Riyadh (+03:00), taken from the source's UTC
timestamp. Nothing is invented: a league whose source fails keeps its previous
matches and is reported in coverage.json.
"""
import datetime, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from names_ar import NAMES_AR

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
LALIGA_KEY = 'a6781bdf919c4264acafff29b78a8c37'   # public key used by laliga.com
SPL_COMP = 'spl::Football_Competition::47d9987fd5044e0dba6c6c1df7d6cfa8'
RIYADH = datetime.timezone(datetime.timedelta(hours=3))
SEASON = 2026                                      # 2026/27 season year (laliga.com)
UCL_SEASON = 2027                                  # seasonYear = year the season ends
BACK_DAYS, FWD_DAYS = 2, 21

# priority: 1 = most important for an Arabic audience, ascending.
LEAGUES = [
    dict(key='spl', leagueId=649, priority=1, league='الدوري السعودي',
         source='spl.com.sa', url='https://api-sdp.spl.com.sa'),
    dict(key='egypt', leagueId=552, priority=2, league='الدوري المصري',
         source='efa.com.eg (بيانات رسمية)', url='https://www.efa.com.eg',
         carry_over=False,
         notes=['التوقيت المعلن في بيانات الاتحاد بتوقيت القاهرة (Africa/Cairo). '
                'ودجت موقع الاتحاد يعرض نفس الأرقام (17:00 و20:00) لمباريات بيانها '
                '«الخامسة مساءً» و«الثامنة مساءً»، أي أنه بتوقيت القاهرة لا الرياض. '
                'الفرق إلى الرياض: +1 ساعة شتاءً (UTC+2 مقابل UTC+3) وصفر صيفًا '
                'خلال التوقيت الصيفي المصري.',
                'المباراة تُسحب من الملف بعد انطلاقها لأن الاتحاد لا ينشر نتائج رسمية '
                'على الموقع، فلا نعرض حالة غير مؤكدة.',
                'التغطية يوم أو يومان قدام فقط: بيانات «حكام مباريات الجولة» تنزل قبل '
                'المباريات بيوم وتغطي مباريات اليوم التالي.']),
    dict(key='pl', leagueId=8, priority=3, league='الدوري الإنجليزي',
         source='premierleague.com', url='https://footballapi.pulselive.com/football'),
    dict(key='laliga', leagueId=11, priority=4, league='الدوري الإسباني',
         source='laliga.com', url='https://apim.laliga.com/public-service/api/v1',
         slug='primera-division'),
    dict(key='seriea', leagueId=17, priority=5, league='الدوري الإيطالي',
         source='laliga.com (Serie A feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='italian-serie-a'),
    dict(key='bundesliga', leagueId=25, priority=6, league='الدوري الألماني',
         source='laliga.com (Bundesliga feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='german-bundesliga'),
    dict(key='ligue1', leagueId=35, priority=7, league='الدوري الفرنسي',
         source='laliga.com (Ligue 1 feed)', url='https://apim.laliga.com/public-service/api/v1',
         slug='french-ligue-1'),
    dict(key='ucl', leagueId='ucl', priority=8, league='دوري أبطال أوروبا',
         source='uefa.com', url='https://match.uefa.com/v5'),
]
ORDER = {l['leagueId']: l['priority'] for l in LEAGUES}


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


def spl_get(path):
    return get('https://api-sdp.spl.com.sa/v1/spl/football/' + path,
               {'Origin': 'https://www.spl.com.sa'})


def uefa_get(path):
    return get('https://match.uefa.com/v5/' + path, {'Origin': 'https://www.uefa.com'})


def ar(name):
    return NAMES_AR.get(name, name)


def _int(v):
    return None if v is None else int(v)


def parse_utc(s):
    dt = datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)


def iso(dt):
    return dt.astimezone(RIYADH).isoformat(timespec='seconds')


def live_text(elapsed_min):
    if elapsed_min is None:
        return 'مباشر'
    return 'الشوط الأول' if elapsed_min <= 45 else 'الشوط الثاني'


def base_text(status):
    return {'scheduled': 'لم تبدأ', 'finished': 'انتهت',
            'postponed': 'مؤجل', 'cancelled': 'ملغاة'}.get(status)



# A match cannot stay "live" for ever: if a source stops updating, a match that
# kicked off more than LIVE_MAX minutes ago is closed out instead of showing a
# wrong live state. UEFA knockouts can run to extra time and penalties.
LIVE_MAX = {'ucl': 160}
LIVE_MAX_DEFAULT = 115


def close_stale_live(games, now):
    closed = 0
    for g in games:
        if g.get('status') != 'live':
            continue
        try:
            start = datetime.datetime.fromisoformat(g['start'])
        except Exception:
            continue
        age = (now - start).total_seconds() / 60.0
        if age > LIVE_MAX.get(g.get('leagueId'), LIVE_MAX_DEFAULT):
            g['status'] = 'finished'
            g['statusText'] = 'انتهت'
            closed += 1
    return closed


def make_game(cfg, mid, ko, home, away, hs, as_, status, text):
    return dict(id=mid, leagueId=cfg['leagueId'], priority=cfg['priority'],
                start=iso(ko), home=ar(home), away=ar(away),
                homeScore=hs, awayScore=as_, status=status, statusText=text)


# ------------------------------------------------------------ Saudi Pro League
SPL_STATUS = {'UPCOMING': 'scheduled', 'FINISHED': 'finished', 'LIVE': 'live',
              'IN_PROGRESS': 'live', 'POSTPONED': 'postponed',
              'CANCELLED': 'cancelled', 'CANCELED': 'cancelled',
              'ABANDONED': 'cancelled'}


def fetch_spl(cfg, win_start, win_end):
    seasons = spl_get('competitions/%s/seasons?locale=en-GB' % SPL_COMP)['seasons']
    season = seasons[0]['seasonId']          # newest first
    data = spl_get('seasons/%s/matches?matchDayId=&locale=en-GB' % season)
    out, skipped = [], 0
    for m in data['matches']:
        if not m.get('matchDateUtc'):
            continue
        ko = parse_utc(m['matchDateUtc'])
        if not (win_start <= ko <= win_end):
            continue
        status = SPL_STATUS.get(m['status'])
        if status is None:
            skipped += 1
            continue
        hs = _int(m.get('homeScorePush')) if status != 'scheduled' else None
        as_ = _int(m.get('awayScorePush')) if status != 'scheduled' else None
        out.append(make_game(cfg, 'spl-%s' % m['matchId'].split('::')[-1], ko,
                             m['home']['shortName'], m['away']['shortName'],
                             hs, as_, status, base_text(status)))
    return out, skipped


# ---------------------------------------------------------------- Premier League
PL_STATUS = {'U': 'scheduled', 'C': 'finished', 'L': 'live',
             'P': 'postponed', 'S': 'postponed', 'A': 'cancelled'}


def fetch_pl(cfg, win_start, win_end):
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
        text = base_text(status)
        if status == 'live':
            secs = (f.get('clock') or {}).get('secs')
            text = live_text(None if secs is None else secs / 60.0)
        home, away = f['teams'][0], f['teams'][1]
        out.append(make_game(cfg, 'pl-%s' % int(f['id']), ko,
                             home['team']['name'], away['team']['name'],
                             _int(home.get('score')) if status != 'scheduled' else None,
                             _int(away.get('score')) if status != 'scheduled' else None,
                             status, text))
    return out, 0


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
    return parse_utc(s)


def fetch_laliga(cfg, win_start, win_end):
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
        text = base_text(status)
        if status == 'live':
            text = live_text(None)
        out.append(make_game(cfg, '%s-%s' % (cfg['key'], m['id']), ko,
                             m['home_team'].get('nickname') or m['home_team']['name'],
                             m['away_team'].get('nickname') or m['away_team']['name'],
                             _int(m.get('home_score')) if status != 'scheduled' else None,
                             _int(m.get('away_score')) if status != 'scheduled' else None,
                             status, text))
    return out, 0


# ------------------------------------------------------------ UEFA competitions
UEFA_STATUS = {'FINISHED': 'finished', 'UPCOMING': 'scheduled', 'LIVE': 'live',
               'POSTPONED': 'postponed', 'CANCELLED': 'cancelled',
               'ABANDONED': 'cancelled', 'AWARDED': 'finished'}


def uefa_name(team):
    t = (team.get('translations') or {}).get('displayName') or {}
    return t.get('AR') or team.get('internationalName') or ''


def fetch_ucl(cfg, win_start, win_end):
    data = uefa_get('matches?competitionId=1&seasonYear=%d&limit=300&offset=0&order=ASC'
                    % UCL_SEASON)
    out = []
    for m in data:
        ko = parse_utc(m['kickOffTime']['dateTime'])
        if not (win_start <= ko <= win_end):
            continue
        status = UEFA_STATUS.get(m['status'])
        if status is None:
            continue
        sc = (m.get('score') or {}).get('total') or {}
        hs = _int(sc.get('home')) if status != 'scheduled' else None
        as_ = _int(sc.get('away')) if status != 'scheduled' else None
        out.append(make_game(cfg, 'ucl-%s' % m['id'], ko,
                             uefa_name(m['homeTeam']), uefa_name(m['awayTeam']),
                             hs, as_, status, base_text(status)))
    return out, 0


# --------------------------------------------------------------- Egyptian league
# Only matches whose kickoff the EFA itself published are used. The EFA site sits
# behind a bot check, so the announcement text is captured into inputs/egypt.json
# and read here; times are Cairo local time as stated by the federation.
def fetch_egypt(cfg, win_start, win_end):
    path = os.path.join(HERE, 'inputs', 'egypt.json')
    if not os.path.exists(path):
        raise RuntimeError('no EFA input file (inputs/egypt.json)')
    data = json.load(open(path, encoding='utf-8'))
    try:
        from zoneinfo import ZoneInfo
        cairo = ZoneInfo('Africa/Cairo')
    except Exception:
        raise RuntimeError('zoneinfo/Africa/Cairo unavailable')
    out = []
    for i, m in enumerate(data.get('matches', [])):
        hh, mm = [int(x) for x in m['time'].split(':')]
        y, mo, d = [int(x) for x in m['date'].split('-')]
        ko = datetime.datetime(y, mo, d, hh, mm, tzinfo=cairo)
        if not (win_start <= ko <= win_end):
            continue
        # results are not published by the EFA feed we use, so a match is only
        # listed while it is still ahead; after kickoff it is dropped rather
        # than shown with a guessed status.
        if ko <= datetime.datetime.now(datetime.timezone.utc):
            continue
        out.append(make_game(cfg, 'eg-%s-%s-%s' % (m['date'], m['time'].replace(':', ''),
                                                   i), ko,
                             m['home'], m['away'], None, None, 'scheduled',
                             base_text('scheduled')))
    return out, 0


FETCHERS = {'spl': fetch_spl, 'pl': fetch_pl, 'ucl': fetch_ucl, 'egypt': fetch_egypt}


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
            fn = FETCHERS.get(cfg['key'], fetch_laliga)
            got, skipped = fn(cfg, win_start, win_end)
            have = {g['id'] for g in got}
            # Egypt manages its own lifecycle: a match is dropped once it kicks
            # off, so a previous copy must not be carried back in as scheduled.
            for old in (prev_by_league.get(cfg['leagueId'], [])
                        if cfg.get('carry_over', True) else []):
                try:
                    old_start = datetime.datetime.fromisoformat(old['start'])
                except Exception:
                    continue
                if old['id'] not in have and win_start <= old_start <= win_end:
                    got.append(old)
            games.extend(got)
            entry = dict(leagueId=cfg['leagueId'], priority=cfg['priority'],
                         league=cfg['league'], source=cfg['source'], url=cfg['url'],
                         lastSuccess=iso(now), matchCount=len(got), ok=True)
            if cfg.get('notes'):
                entry['notes'] = cfg['notes']
            if skipped:
                entry['skippedUnknownStatus'] = skipped
            coverage.append(entry)
        except Exception as e:                       # noqa: BLE001
            kept = prev_by_league.get(cfg['leagueId'], [])
            games.extend(kept)
            entry = dict(leagueId=cfg['leagueId'], priority=cfg['priority'],
                         league=cfg['league'], source=cfg['source'],
                         url=cfg['url'], lastSuccess=None,
                         matchCount=len(kept), ok=False, error=str(e)[:300])
            if cfg.get('notes'):
                entry['notes'] = cfg['notes']
            coverage.append(entry)

    closed = close_stale_live(games, now)

    name_by_id = {l['leagueId']: l['league'] for l in LEAGUES}
    for g in games:
        g['league'] = name_by_id.get(g['leagueId'], g.get('league', ''))
        g['priority'] = ORDER.get(g['leagueId'], 99)
    games.sort(key=lambda g: (g['priority'], g['start'], g['home']))

    doc = {'generated': iso(now), 'tz': 'Asia/Riyadh', 'games': games}
    with open(prev_path, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    if closed:
        print('closed %d stale live match(es)' % closed)
    with open(os.path.join(HERE, 'coverage.json'), 'w', encoding='utf-8') as fh:
        json.dump({'generated': iso(now),
                   'note': 'هذا الملف سجل مصادر. الموقع يقرأ fixtures.json فقط.',
                   'leagues': coverage}, fh,
                  ensure_ascii=False, indent=1)
        fh.write('\n')

    print('wrote %d games' % len(games))
    for c in coverage:
        print('  p%-2s %-28s %3d  ok=%s %s' % (c['priority'], c['league'],
                                               c['matchCount'], c['ok'],
                                               c.get('error', '')))
    names = sorted({g['home'] for g in games} | {g['away'] for g in games})
    unmapped = [n for n in names if not any('\u0600' <= ch <= '\u06ff' for ch in n)]
    if unmapped:
        print('teams without Arabic name (%d): %s' % (len(unmapped), ', '.join(unmapped)))


if __name__ == '__main__':
    main()

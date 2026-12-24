"""Build the static homepage with the Python standard library."""
import argparse
from html import escape
from itertools import groupby
import json
from pathlib import Path
import re
from string import Template

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TAGS = {'worldmodel': 'World Models', 'vision3d4d': '3D/4D Vision', 'imgvid': 'Image & Video'}


def load(name):
    return json.loads((HERE / (name + '.json')).read_text(encoding='utf-8'))


def link(url, label):
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def code_url(item):
    if 'repo' in item:
        return 'https://github.com/' + item['repo']
    return item['links'].get('Code')


def render_news(items, catalog):
    entries = []
    for event in sorted(items, key=lambda item: item['date'], reverse=True):
        works = [catalog[key] for key in event['works']]
        names = []
        for paper in works:
            target = (paper.get('project') or paper.get('links', {}).get('Project')
                      or code_url(paper) or paper['paper'])
            names.append(link(target, paper['name']))
        subject = names[0] if len(names) == 1 else (
            ', '.join(names[:-1]) + (',' if len(names) > 2 else '') + ' and ' + names[-1])
        verb = 'was' if len(names) == 1 else 'were'
        if event.get('release'):
            text = f'{subject} {verb} released.'
        else:
            # Journal articles presented at a conference share its news entry.
            venues = {(p['venue'].split(' · ')[-1], p['year']) for p in works}
            if len(venues) != 1:
                raise ValueError(f'Inconsistent news group: {event}')
            venue, year = venues.pop()
            suffix = ' (Journal)' if all(p['venue'].startswith('ACM TOG') for p in works) else ''
            text = f'{subject} {verb} accepted to {escape(venue)} {year}{suffix}.'
        if event.get('city'):
            text += f' <span class="news-trip">See you in {escape(event["city"])}.</span>'
        entries.append(f'<li><span class="news-date">{escape(event["date"])}</span>'
                       f'<span class="news-text">{text}</span></li>')
    return '\n          '.join(entries)


def preview(paper):
    name = escape(paper['name'])
    poster = escape(paper['poster'])
    if 'video' not in paper:
        return f'<img src="{poster}" loading="lazy" alt="{name} results">'
    video = escape(paper['video'])
    label = escape(paper.get('alt', paper['name'] + ' preview'))
    return (f'<video muted loop playsinline preload="none" poster="{poster}" '
            f'data-src="{video}" aria-label="{label}"></video>'
            f'<button type="button" class="playback" aria-label="Play {name}" '
            f'data-name="{name}" hidden><span aria-hidden="true">▶</span></button>')


def paper_actions(paper, catalog):
    label = 'Report' if paper['venue'] == 'Technical Report' else 'Paper'
    actions = [link(paper['paper'], label)]
    if code_url(paper):
        actions.append(link(code_url(paper), 'Code'))
    elif 'Project' in paper['links']:
        actions.append(link(paper['links']['Project'], 'Project'))
    for resource in ('Demo', 'Video'):
        if resource in paper['links']:
            actions.append(link(paper['links'][resource], resource))
    if 'earlier' in paper:
        previous = catalog[paper['earlier']]
        target = '#' + previous['id'] if 'id' in previous else previous['paper']
        actions.append(link(target, previous['name']))
    return actions


def highlight(paper, catalog):
    name = paper.get('highlight_name', paper['name'])
    media = {**paper, **paper.get('highlight_preview', {})}
    if 'id' in paper:
        target = '#' + paper['id']
        actions = paper_actions(paper, catalog)
    else:
        target = paper['links']['Project']
        actions = [link(url, label) for label, url in paper['links'].items()]
    return f'''<article class="feature">
            <div class="preview">{preview(media)}</div>
            <h3>{link(target, name)}</h3>
            <p>{escape(paper["summary"])}</p>
            <div class="resources">{" ".join(actions)}</div>
          </article>'''


def authors(value):
    text = escape(value).replace('Zhenwei Wang', '<strong>Zhenwei Wang</strong>')
    return re.sub(r'([*^†]+)', r'<sup>\1</sup>', text)


def publication(paper, seen):
    actions = [link(url, name) for name, url in paper['links'].items()]
    repo = paper.get('repo')
    if repo and repo not in seen:
        count = f'{paper["stars"]:,}' if 'stars' in paper else ''
        badge = (f'<span class="star-count" data-repo="{escape(repo)}">'
                 f'<span aria-hidden="true">★</span> <span>{count}</span></span>')
        actions.append(f'<a class="star-link" href="{escape(code_url(paper))}">Code {badge}</a>')
        seen.add(repo)
    elif repo:
        actions.append(link(code_url(paper), 'Code'))
    bib = escape(paper['bibtex']).replace('\n', '&#10;')
    actions.append(f'<button type="button" class="cite-btn" data-bibtex="{bib}" '
                   f'aria-label="Cite {escape(paper["name"])}" aria-haspopup="dialog" hidden>Cite</button>')
    return f'''<article id="{paper["id"]}" class="media-item" data-category="{" ".join(paper["tags"])}">
              <div class="media-thumb preview">{preview(paper)}</div>
              <div class="media-body">
                <h3 class="media-title">{link(paper["paper"], paper["title"])}</h3>
                <p class="media-authors">{authors(paper["authors"])}</p>
                <p class="media-venue"><em>{escape(paper["venue"])}, {paper["year"]}</em></p>
                <p class="media-desc">{escape(paper["summary"])}</p>
                <div class="media-links">{" ".join(actions)}</div>
              </div>
            </article>'''


def render_publications(papers):
    groups, seen = [], set()
    ordered = sorted(papers, key=lambda p: p['year'], reverse=True)
    for year, entries in groupby(ordered, key=lambda p: p['year']):
        cards = '\n            '.join(publication(p, seen) for p in entries)
        groups.append(f'''<div class="year-group" data-year="{year}">
          <div class="year-header"><span class="y">{year}</span><span class="line"></span></div>
          <div class="media-list">
            {cards}
          </div>
        </div>''')
    return '\n        '.join(groups)


def build():
    projects = load('projects')
    papers = load('publications')
    catalog = projects['archive'].copy()
    catalog.update(projects['standalone'])
    for p in papers:
        key = p['id']
        if not re.fullmatch(r'[a-z0-9-]+', key) or key in catalog:
            raise ValueError('Invalid or duplicate publication ID: ' + key)
        if not p['tags'] or set(p['tags']).difference(TAGS):
            raise ValueError('Check publication tags: ' + key)
        if not re.search(r'\byear\s*=\s*[{"]' + str(p['year']) + r'[}"]', p['bibtex']):
            raise ValueError('Check citation year: ' + key)
        catalog[key] = p
    for item in catalog.values():
        for media in (item, item.get('highlight_preview', {})):
            for key in ('poster', 'video'):
                if key in media and not (ROOT / media[key]).is_file():
                    raise FileNotFoundError(media[key])
    filters = '\n          '.join(
        f'<button class="filter-btn" type="button" data-filter="{key}" aria-pressed="false">{escape(name)}</button>'
        for key, name in TAGS.items())
    return Template((HERE / 'page.html').read_text(encoding='utf-8')).substitute(
        highlights='\n          '.join(highlight(catalog[key], catalog) for key in projects['highlights']),
        news=render_news(load('news'), catalog),
        filters=filters, publications=render_publications(papers))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='Only verify that index.html is up to date')
    output = ROOT / 'index.html'
    result = build()
    if parser.parse_args().check:
        if output.read_text(encoding='utf-8') != result:
            raise SystemExit('Run python3 _homepage/build.py to regenerate index.html')
    else:
        output.write_text(result, encoding='utf-8')

"""A self-contained 'Wrapped'-style HTML page with headline stats for each year."""
from html import escape
from pathlib import Path

import pandas as pd

from chart_common import ARTIST_COLUMN, prepare_frame, music_rows, to_bool, skip_tracked


def _year_stats(yd, music, first_artist, first_track, year):
    plays = len(yd)
    hours = yd['minutes'].sum() / 60
    ym = music[music['year'] == year]
    top_artists = ym[ARTIST_COLUMN].value_counts().head(5)
    top_tracks = ym['track_artist'].value_counts().head(5)
    new_artists = int((first_artist.dt.year == year).sum())
    new_tracks = int((first_track.dt.year == year).sum())
    daily = yd.groupby(yd['local_time'].dt.date)['minutes'].sum()
    busiest_day = daily.idxmax() if not daily.empty else None
    top_hour = int(yd['local_time'].dt.hour.mode().iloc[0]) if plays else None
    tracked = skip_tracked(yd)
    skip_rate = to_bool(tracked['skipped']).mean() if len(tracked) >= 0.5 * plays and plays else None
    return {
        'year': year, 'plays': plays, 'hours': hours,
        'artists': ym[ARTIST_COLUMN].nunique(), 'tracks': ym['track_artist'].nunique(),
        'new_artists': new_artists, 'new_tracks': new_tracks, 'skip_rate': skip_rate,
        'days_listened': len(daily), 'busiest_day': busiest_day,
        'busiest_minutes': daily.max() if not daily.empty else 0, 'top_hour': top_hour,
        'top_artists': top_artists, 'top_tracks': top_tracks,
    }


def _ranked_list(series):
    items = ''.join(
        f'<li><span class="name">{escape(str(name))}</span><span class="val">{count:,}</span></li>'
        for name, count in series.items()
    )
    return f'<ol>{items}</ol>'


def create_wrapped_summary(df, first_heard_df, timezone='America/New_York', output_dir='Results'):
    """Write Results/wrapped_summary.html with one card of stats per year, newest first."""
    data = prepare_frame(df, timezone)
    history = music_rows(prepare_frame(first_heard_df, timezone))
    if data.empty:
        return None
    data['year'] = data['local_time'].dt.year
    music = music_rows(data)

    first_artist = history.groupby(ARTIST_COLUMN)['local_time'].min()
    first_track = history.groupby('track_artist')['local_time'].min()
    history_start_year = history['local_time'].min().year if not history.empty else None

    stats = [_year_stats(yd, music, first_artist, first_track, year)
             for year, yd in data.groupby('year')]
    max_hours = max(s['hours'] for s in stats) or 1

    overview = ''.join(
        f'<div class="ov-row"><span class="ov-year">{s["year"]}</span>'
        f'<span class="ov-track"><span class="ov-bar" style="width:{s["hours"] / max_hours * 100:.1f}%"></span></span>'
        f'<span class="ov-val">{s["hours"]:,.0f} h</span></div>'
        for s in stats
    )

    cards = []
    for s in reversed(stats):
        first_year_note = (' <span class="muted">(start of history)</span>'
                           if s['year'] == history_start_year else '')
        skip = f'{s["skip_rate"]:.0%}' if s['skip_rate'] is not None else 'n/a'
        busiest = (f'{s["busiest_day"]:%b %d} · {s["busiest_minutes"] / 60:.1f} h'
                   if s['busiest_day'] else 'n/a')
        hour = f'{s["top_hour"]:02d}:00' if s['top_hour'] is not None else 'n/a'
        cards.append(f'''
<section class="card">
  <h2>{s["year"]}</h2>
  <div class="hero"><span class="hero-num">{s["hours"]:,.0f}</span><span class="hero-unit">hours</span>
    <span class="muted">{s["plays"]:,} plays across {s["days_listened"]} days</span></div>
  <div class="tiles">
    <div class="tile"><div class="t-label">Artists</div><div class="t-val">{s["artists"]:,}</div></div>
    <div class="tile"><div class="t-label">Tracks</div><div class="t-val">{s["tracks"]:,}</div></div>
    <div class="tile"><div class="t-label">New artists{first_year_note}</div><div class="t-val">{s["new_artists"]:,}</div></div>
    <div class="tile"><div class="t-label">New tracks</div><div class="t-val">{s["new_tracks"]:,}</div></div>
    <div class="tile"><div class="t-label">Skip rate</div><div class="t-val">{skip}</div></div>
    <div class="tile"><div class="t-label">Peak hour</div><div class="t-val">{hour}</div></div>
    <div class="tile wide"><div class="t-label">Biggest day</div><div class="t-val">{busiest}</div></div>
  </div>
  <div class="lists">
    <div><h3>Top artists <span class="muted">plays</span></h3>{_ranked_list(s["top_artists"])}</div>
    <div><h3>Top tracks <span class="muted">plays</span></h3>{_ranked_list(s["top_tracks"])}</div>
  </div>
</section>''')

    range_text = f'{data["local_time"].min():%Y-%m-%d} to {data["local_time"].max():%Y-%m-%d}'
    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wrapped Summary</title>
<style>
:root {{
  color-scheme: light;
  --surface-0: #f5f4f1; --surface-1: #fcfcfb; --border: #e6e5e0;
  --text-primary: #0b0b0b; --text-secondary: #52514e; --text-muted: #77766f;
  --accent: #2a78d6; --track: #e6e5e0;
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    color-scheme: dark;
    --surface-0: #111110; --surface-1: #1a1a19; --border: #2e2e2c;
    --text-primary: #f0efec; --text-secondary: #c3c2b7; --text-muted: #9a998f;
    --accent: #3987e5; --track: #2e2e2c;
  }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--surface-0); color: var(--text-primary);
  font: 15px/1.5 Inter, "Segoe UI", Helvetica, Arial, sans-serif; }}
main {{ max-width: 960px; margin: 0 auto; padding: 32px 16px 64px; }}
h1 {{ font-size: 28px; margin: 0 0 4px; }}
h2 {{ font-size: 22px; margin: 0 0 12px; }}
h3 {{ font-size: 14px; margin: 0 0 8px; color: var(--text-secondary); font-weight: 600; }}
.muted {{ color: var(--text-muted); font-weight: 400; font-size: 13px; }}
.card {{ background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px;
  padding: 24px; margin-top: 20px; }}
.hero {{ display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }}
.hero-num {{ font-size: 44px; font-weight: 700; line-height: 1; font-variant-numeric: tabular-nums; }}
.hero-unit {{ font-size: 18px; color: var(--text-secondary); margin-right: 8px; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 10px; margin-bottom: 20px; }}
.tile {{ border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
.tile.wide {{ grid-column: span 2; }}
.t-label {{ font-size: 12px; color: var(--text-secondary); }}
.t-val {{ font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }}
.lists {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }}
ol {{ margin: 0; padding-left: 20px; }}
li {{ display: list-item; padding: 2px 0; }}
li .name {{ display: inline-block; max-width: calc(100% - 60px); overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; vertical-align: bottom; }}
li .val {{ float: right; color: var(--text-secondary); font-variant-numeric: tabular-nums; }}
.ov-row {{ display: grid; grid-template-columns: 48px 1fr 72px; align-items: center; gap: 10px; padding: 3px 0; }}
.ov-year {{ color: var(--text-secondary); font-variant-numeric: tabular-nums; }}
.ov-track {{ height: 12px; background: var(--track); border-radius: 4px; overflow: hidden; }}
.ov-bar {{ display: block; height: 100%; background: var(--accent); border-radius: 0 4px 4px 0; }}
.ov-val {{ text-align: right; font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>
<main>
  <h1>Wrapped Summary</h1>
  <div class="muted">{escape(range_text)} · times in {escape(timezone)}</div>
  <section class="card">
    <h2>Hours per year</h2>
    {overview}
  </section>
  {''.join(cards)}
</main>
</body>
</html>
'''
    output_path = Path(output_dir) / 'wrapped_summary.html'
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding='utf-8')
    print(f"Wrapped summary saved to: {output_path}")
    return str(output_path)

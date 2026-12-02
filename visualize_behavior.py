"""Listening-behavior visualizations: skip rate by context, how much of each
track gets heard, and how plays start and end."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from chart_common import (TEMPLATE, PRIMARY, CATEGORICAL, NEUTRAL, TEXT_SECONDARY,
                          ARTIST_COLUMN, prepare_frame, music_rows, titled, to_bool, skip_tracked, save_figure)


REASON_LABELS = {
    'trackdone': 'Track finished',
    'fwdbtn': 'Forward button',
    'backbtn': 'Back button',
    'clickrow': 'Clicked a track',
    'playbtn': 'Play button',
    'appload': 'App opened',
    'endplay': 'Stopped playback',
    'logout': 'Logged out',
    'remote': 'Remote / connect',
    'popup': 'Popup',
    'trackerror': 'Track error',
    'persisted': 'Persisted',
    'unexpected-exit': 'Unexpected exit',
    'unexpected-exit-while-paused': 'Exit while paused',
    'unknown': 'Unknown',
}


def _skip_rate_table(data, column, min_plays=200, max_categories=8):
    table = data.groupby(column).agg(plays=('skipped', 'size'), skip_rate=('skipped', 'mean'))
    table = table[table['plays'] >= min_plays].sort_values('plays', ascending=False).head(max_categories)
    return table.reset_index()


def create_skip_rate_by_context(df, timezone='America/New_York', output_dir='Results'):
    """Small multiples of skip rate split by shuffle, how the play started, platform, and hour."""
    data = prepare_frame(df, timezone)
    if data.empty or 'skipped' not in data.columns:
        return None
    all_rows = len(data)
    data = skip_tracked(data).copy()
    if data.empty:
        print("Skipping skip-rate-by-context chart: no skips recorded in range.")
        return None
    data['skipped'] = to_bool(data['skipped'])
    overall = data['skipped'].mean()

    panels = []
    if 'shuffle' in data.columns:
        data['shuffle_label'] = to_bool(data['shuffle']).map({True: 'Shuffle on', False: 'Shuffle off'})
        panels.append(('Shuffle', _skip_rate_table(data, 'shuffle_label', min_plays=1)))
    if 'reason_start' in data.columns:
        data['start_label'] = data['reason_start'].map(REASON_LABELS).fillna(data['reason_start'])
        panels.append(('How the play started', _skip_rate_table(data, 'start_label')))
    if 'platform_family' in data.columns:
        panels.append(('Platform', _skip_rate_table(data, 'platform_family')))
    data['hour'] = data['local_time'].dt.hour
    hourly = data.groupby('hour').agg(plays=('skipped', 'size'), skip_rate=('skipped', 'mean')) \
        .reindex(range(24)).reset_index()
    hourly['hour'] = hourly['hour'].map(lambda h: f'{h:02d}')
    panels.append((f'Hour of day ({timezone})', hourly))

    fig = make_subplots(rows=2, cols=2, subplot_titles=[p[0] for p in panels],
                        vertical_spacing=0.18, horizontal_spacing=0.08)
    for i, (name, table) in enumerate(panels):
        r, c = divmod(i, 2)
        key = table.columns[0]
        fig.add_trace(go.Bar(
            x=table[key], y=table['skip_rate'], marker_color=PRIMARY, showlegend=False,
            customdata=table[['plays']].values,
            hovertemplate='%{x}<br>skip rate %{y:.1%}<br>%{customdata[0]:,} plays<extra></extra>',
        ), row=r + 1, col=c + 1)
        fig.add_hline(y=overall, line=dict(color=TEXT_SECONDARY, dash='dot', width=1), row=r + 1, col=c + 1)
    fig.update_yaxes(tickformat='.0%', rangemode='tozero')
    fig.update_xaxes(tickangle=-30)
    fig.update_layout(
        template=TEMPLATE, height=800,
        title=titled('Skip Rate by Context', data,
                     note=(f'dotted line = overall {overall:.1%}; categories with <200 plays hidden; '
                           f'only months where Spotify logged skips ({len(data) / all_rows:.0%} of plays)')),
    )
    return save_figure(fig, 'skip_rate_by_context.html', output_dir, 'Skip rate by context')


def create_track_completion_chart(df, first_heard_df, timezone='America/New_York',
                                  n_artists=15, min_track_plays=3, output_dir='Results'):
    """
    How much of each track you hear, per top artist. Track length isn't in the export,
    so it's estimated as the longest single play of that track across your whole history.
    """
    data = music_rows(prepare_frame(df, timezone))
    history = music_rows(prepare_frame(first_heard_df, timezone))
    if data.empty:
        return None

    stats = history.groupby('track_artist')['ms_played'].agg(['max', 'size'])
    est_length = stats.loc[stats['size'] >= min_track_plays, 'max']
    data = data[data['track_artist'].isin(est_length.index)].copy()
    data['completion'] = (data['ms_played'] / data['track_artist'].map(est_length)).clip(0, 1)

    top = data[ARTIST_COLUMN].value_counts().head(n_artists).index
    sub = data[data[ARTIST_COLUMN].isin(top)]
    order = sub.groupby(ARTIST_COLUMN)['completion'].median().sort_values().index.tolist()

    fig = go.Figure()
    for artist in order:
        vals = sub.loc[sub[ARTIST_COLUMN] == artist, 'completion']
        fig.add_trace(go.Box(
            x=vals, name=artist, orientation='h', marker_color=PRIMARY, line=dict(width=1.5),
            boxpoints=False, showlegend=False,
            hovertemplate=f'<b>{artist}</b><br>%{{x:.0%}}<extra></extra>',
        ))
        fig.add_annotation(x=1.02, y=artist, xref='x', text=f'{(vals >= 0.9).mean():.0%} heard 90%+',
                           showarrow=False, xanchor='left', font=dict(size=10, color=TEXT_SECONDARY))
    fig.update_layout(
        template=TEMPLATE,
        title=titled('Track Completion', data,
                     note=f'share of each track heard, top {n_artists} artists; '
                          'track length estimated as its longest play; sorted by median'),
        xaxis=dict(title='Share of the track played', tickformat='.0%', range=[0, 1.18]),
        yaxis=dict(title=None, automargin=True), height=max(500, 36 * len(order) + 160), margin=dict(r=40),
    )
    return save_figure(fig, 'track_completion.html', output_dir, 'Track completion')


def create_start_end_flow(df, timezone='America/New_York', max_categories=7, output_dir='Results'):
    """Sankey diagram from how plays started (reason_start) to how they ended (reason_end)."""
    data = prepare_frame(df, timezone)
    if data.empty or not {'reason_start', 'reason_end'}.issubset(data.columns):
        return None

    def collapse(series):
        labels = series.fillna('unknown').map(lambda r: REASON_LABELS.get(r, r))
        keep = labels.value_counts().head(max_categories).index
        return labels.where(labels.isin(keep), 'Other')

    data['start'] = collapse(data['reason_start'])
    data['end'] = collapse(data['reason_end'])
    flows = data.groupby(['start', 'end']).size().rename('plays').reset_index()

    starts = data['start'].value_counts().index.tolist()
    ends = data['end'].value_counts().index.tolist()
    if 'Other' in starts:
        starts.append(starts.pop(starts.index('Other')))
    if 'Other' in ends:
        ends.append(ends.pop(ends.index('Other')))
    nodes = [f'{s} ' for s in starts] + [f' {e}' for e in ends]  # padded so names can repeat per side
    idx = {n: i for i, n in enumerate(nodes)}

    end_colors = {e: (NEUTRAL if e == 'Other' else CATEGORICAL[i % len(CATEGORICAL)]) for i, e in enumerate(ends)}

    def rgba(hex_color, alpha):
        h = hex_color.lstrip('#')
        return f'rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})'

    total = flows['plays'].sum()
    fig = go.Figure(go.Sankey(
        arrangement='snap',
        node=dict(label=nodes, pad=14, thickness=14, line=dict(width=0),
                  color=['#52514e'] * len(starts) + [end_colors[e] for e in ends],
                  hovertemplate='%{label}<br>%{value:,} plays<extra></extra>'),
        link=dict(
            source=[idx[f'{s} '] for s in flows['start']],
            target=[idx[f' {e}'] for e in flows['end']],
            value=flows['plays'],
            color=[rgba(end_colors[e], 0.35) for e in flows['end']],
            customdata=(flows['plays'] / total).values,
            hovertemplate='%{source.label} → %{target.label}<br>%{value:,} plays '
                          '(%{customdata:.1%})<extra></extra>',
        ),
    ))
    fig.update_layout(template=TEMPLATE, height=600,
                      title=titled('Play Start/End Flow', data,
                                   note='how plays start (left) and end (right)'))
    return save_figure(fig, 'play_start_end_flow.html', output_dir, 'Start/end flow')

"""Taste-over-time visualizations: artist ranks, artist share, discovery,
favorite-track lifespans, listening concentration, and artist/album depth."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from chart_common import (TEMPLATE, CATEGORICAL, NEUTRAL, PRIMARY, SECONDARY, TEXT_SECONDARY,
                          ARTIST_COLUMN, ALBUM_COLUMN, prepare_frame, music_rows, titled,
                          period_freq, to_period_start, save_figure)


LOG_TICKS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000]


def _rank_period(data):
    """Rank artists per year when the range spans 2+ years, otherwise per month."""
    years = data['local_time'].dt.year.nunique()
    if years >= 2:
        return data['local_time'].dt.year.astype(str), 'Year'
    return data['local_time'].dt.strftime('%Y-%m'), 'Month'


def create_artist_bump_chart(df, timezone='America/New_York', top_n=10, highlight=8, output_dir='Results'):
    """Bump chart of each artist's rank per year (or month), for artists that made a top-N."""
    data = music_rows(prepare_frame(df, timezone))
    if data.empty:
        return None
    data['period'], period_label = _rank_period(data)

    counts = data.groupby(['period', ARTIST_COLUMN]).size().rename('plays').reset_index()
    counts['rank'] = counts.groupby('period')['plays'].rank(method='first', ascending=False).astype(int)
    ranked = counts[counts['rank'] <= top_n]
    if ranked['period'].nunique() < 2:
        print("Skipping artist bump chart: need at least two periods.")
        return None

    periods = sorted(ranked['period'].unique())
    xpos = list(range(len(periods)))
    artists = ranked.groupby(ARTIST_COLUMN)['plays'].sum().sort_values(ascending=False)
    colored = list(artists.index[:highlight])

    fig = go.Figure()
    # Gray context lines first so highlighted artists draw on top
    for artist in list(artists.index[highlight:]) + colored[::-1]:
        a = ranked[ranked[ARTIST_COLUMN] == artist].set_index('period').reindex(periods)
        is_hl = artist in colored
        color = CATEGORICAL[colored.index(artist)] if is_hl else NEUTRAL
        fig.add_trace(go.Scatter(
            x=xpos, y=a['rank'].to_numpy(float), mode='lines+markers', name=artist,
            line=dict(color=color, width=3 if is_hl else 1.5),
            marker=dict(size=10 if is_hl else 6, color=color, line=dict(color='#fcfcfb', width=2)),
            connectgaps=False, showlegend=is_hl, legendrank=colored.index(artist) if is_hl else 1000,
            opacity=1 if is_hl else 0.7,
            customdata=list(zip(periods, a['plays'].fillna(0).astype(int))),
            hovertemplate=f'<b>{artist}</b><br>%{{customdata[0]}}: #%{{y}} · %{{customdata[1]:,}} plays<extra></extra>',
        ))
        if is_hl:
            last = a['rank'].last_valid_index()
            fig.add_annotation(x=periods.index(last), y=a.loc[last, 'rank'], text=artist, showarrow=False,
                               xanchor='left', xshift=10, font=dict(size=11, color=TEXT_SECONDARY))

    fig.update_layout(
        template=TEMPLATE,
        title=titled('Artist Rank Bump Chart', data,
                     note=f'top {top_n} artists by {period_label.lower()}; top {highlight} overall in color'),
        xaxis=dict(title=None, tickvals=xpos, ticktext=periods, showgrid=False,
                   range=[-0.3, len(periods) - 0.7]),
        yaxis=dict(title='Rank', autorange='reversed', dtick=1, range=[top_n + 0.5, 0.5]),
        height=600, margin=dict(r=180),
    )
    return save_figure(fig, 'artist_rank_bump_chart.html', output_dir, 'Artist bump chart')


def create_artist_share_area(df, timezone='America/New_York', top_n=7, output_dir='Results'):
    """100% stacked area of the top artists' share of plays over time, everything else as 'Other'."""
    data = music_rows(prepare_frame(df, timezone))
    if data.empty:
        return None
    freq = period_freq(data)
    data['period'] = to_period_start(data['local_time'], freq)

    top = data[ARTIST_COLUMN].value_counts().head(top_n).index.tolist()
    data['group'] = data[ARTIST_COLUMN].where(data[ARTIST_COLUMN].isin(top), 'Other')
    table = data.groupby(['period', 'group']).size().unstack(fill_value=0)
    share = table.div(table.sum(axis=1), axis=0)

    fig = go.Figure()
    for i, group in enumerate(top + ['Other']):
        if group not in share.columns:
            continue
        color = CATEGORICAL[i] if group != 'Other' else NEUTRAL
        fig.add_trace(go.Scatter(
            x=share.index, y=share[group], name=group, stackgroup='one', mode='lines',
            line=dict(width=0.5, color='#fcfcfb'), fillcolor=color,
            customdata=table[group].values,
            hovertemplate=f'{group}: %{{y:.1%}} (%{{customdata:,}} plays)<extra></extra>',
        ))
    bucket = 'Month' if freq == 'M' else 'Quarter'
    fig.update_layout(
        template=TEMPLATE,
        title=titled('Artist Share Over Time', data,
                     note=f'share of plays per {bucket.lower()}; top {top_n} artists overall, everything else is Other'),
        yaxis=dict(title='Share of plays', tickformat='.0%', range=[0, 1]),
        xaxis_title=None, hovermode='x unified', legend=dict(traceorder='normal'),
    )
    return save_figure(fig, 'artist_share_over_time.html', output_dir, 'Artist share area')


def create_discovery_chart(df, first_heard_df, timezone='America/New_York', fresh_days=90, output_dir='Results'):
    """
    New artists/tracks discovered per month, and the share of plays that went to
    tracks first heard within the previous `fresh_days` days.
    """
    data = music_rows(prepare_frame(df, timezone))
    history = music_rows(prepare_frame(first_heard_df, timezone))
    if data.empty or history.empty:
        return None

    first_track = history.groupby('track_artist')['ts'].min()
    first_artist = history.groupby(ARTIST_COLUMN)['ts'].min()
    history_start = history['ts'].min()

    start, end = data['ts'].min(), data['ts'].max()
    freq = 'M'
    new_tracks = first_track[(first_track >= start) & (first_track <= end)]
    new_artists = first_artist[(first_artist >= start) & (first_artist <= end)]

    def per_period(series):
        local = series.dt.tz_convert(timezone)
        return to_period_start(local, freq).value_counts().sort_index()

    data['period'] = to_period_start(data['local_time'], freq)
    periods = pd.Index(sorted(data['period'].unique()))
    nt = per_period(new_tracks).reindex(periods, fill_value=0)
    na = per_period(new_artists).reindex(periods, fill_value=0)

    data['first_heard'] = data['track_artist'].map(first_track)
    data['fresh'] = (data['ts'] - data['first_heard']) <= pd.Timedelta(days=fresh_days)
    fresh_share = data.groupby('period')['fresh'].mean().reindex(periods)

    # The first months of your whole history are all "new" by definition; flag them
    warmup_end = to_period_start(pd.Series([history_start + pd.Timedelta(days=fresh_days)]).dt.tz_convert(timezone), freq)[0]

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=('New tracks and artists per month',
                                        f'Share of plays on tracks first heard in the last {fresh_days} days'))
    fig.add_trace(go.Scatter(x=periods, y=nt, name='New tracks', line=dict(color=PRIMARY),
                             hovertemplate='%{y:,} new tracks<extra></extra>'), row=1, col=1)
    fig.add_trace(go.Scatter(x=periods, y=na, name='New artists', line=dict(color=SECONDARY),
                             hovertemplate='%{y:,} new artists<extra></extra>'), row=1, col=1)
    fig.add_trace(go.Scatter(x=periods, y=fresh_share, name='Fresh-play share', showlegend=False,
                             line=dict(color=PRIMARY), fill='tozeroy', fillcolor='rgba(42,120,214,0.12)',
                             hovertemplate='%{y:.1%} of plays were fresh<extra></extra>'), row=2, col=1)
    if periods.min() <= warmup_end:
        for r in (1, 2):
            fig.add_vrect(x0=periods.min(), x1=warmup_end, fillcolor='#e6e5e0', opacity=0.5,
                          line_width=0, row=r, col=1)
        fig.add_annotation(x=periods.min(), y=1, yref='y domain', xanchor='left', showarrow=False,
                           text='start of history: everything is new', font=dict(size=10, color=TEXT_SECONDARY))
    fig.update_yaxes(title_text='Count', row=1, col=1)
    fig.update_yaxes(title_text='Share of plays', tickformat='.0%', range=[0, 1], row=2, col=1)
    fig.update_layout(template=TEMPLATE, title=titled('Music Discovery', data),
                      hovermode='x unified', height=700)
    return save_figure(fig, 'music_discovery.html', output_dir, 'Discovery chart')


def create_track_lifespan_chart(df, history_df, timezone='America/New_York', top_n=25, output_dir='Results'):
    """
    For the top tracks: every play as a tick, spanning first play to last play.

    Tracks are the top `top_n` by play count in `df` (date range + play filters).
    Ticks come from `history_df`, which should be the full history (no date filter)
    with the same play filters applied, so plays before the start date are shown
    but plays excluded by SPOTIFY_DEFINED_PLAY / MUSIC_ONLY_MODE are not.
    """
    data = music_rows(prepare_frame(df, timezone))
    history = music_rows(prepare_frame(history_df, timezone))
    if data.empty:
        return None

    top = data['track_artist'].value_counts().head(top_n).index
    plays = history[history['track_artist'].isin(top)]
    plays = plays[plays['ts'] <= data['ts'].max()]
    span = plays.groupby('track_artist')['local_time'].agg(['min', 'max', 'size']).sort_values('min')
    order = span.index.tolist()

    fig = go.Figure()
    for track, row in span.iterrows():
        days = (row['max'] - row['min']).days
        fig.add_trace(go.Scatter(
            x=[row['min'], row['max']], y=[track, track], mode='lines',
            line=dict(color='#e6e5e0', width=8), showlegend=False,
            hovertemplate=(f'<b>{track}</b><br>first {row["min"]:%Y-%m-%d} · last {row["max"]:%Y-%m-%d}'
                           f'<br>{days:,} days · {row["size"]:,} plays<extra></extra>'),
        ))
    fig.add_trace(go.Scatter(
        x=plays['local_time'], y=plays['track_artist'], mode='markers',
        marker=dict(symbol='line-ns-open', size=12, color=PRIMARY, opacity=0.35, line=dict(width=1.5)),
        showlegend=False, hovertemplate='%{y}<br>%{x|%Y-%m-%d %H:%M}<extra></extra>',
    ))
    fig.update_layout(
        template=TEMPLATE,
        title=titled('Track Lifespans', data,
                     note=f'your top {top_n} tracks; each tick is a play; sorted by first listen'),
        yaxis=dict(categoryorder='array', categoryarray=order[::-1], title=None, showgrid=False,
                   automargin=True),
        xaxis_title=None, height=max(500, 30 * len(order) + 160),
    )
    return save_figure(fig, 'track_lifespans.html', output_dir, 'Track lifespans')


# Log-axis ticks for "weeks since first listen" (week 1 = the week of the first play)
_WEEK_TICKS = [(1, 'Week 1'), (2, 'Week 2'), (4, '1 mo'), (13, '3 mo'), (26, '6 mo'), (52, '1 yr'),
               (104, '2 yr'), (260, '5 yr'), (520, '10 yr')]


def _week_bins(max_week):
    """Week-index bins [start, end): single weeks early on, wider bins later so the tail isn't noisy."""
    edges = list(range(0, 9)) + list(range(12, 53, 4)) + list(range(65, max_week + 13, 13))
    edges = sorted({e for e in edges if e <= max_week} | {max_week})
    return list(zip(edges[:-1], edges[1:]))


def _lifecycle(counts, observed, bins, min_songs):
    """Average plays per song per week and share of songs played, per bin, counting only observed weeks."""
    rows = []
    for a, b in bins:
        obs = observed[:, a:b]
        song_weeks = obs.sum()
        songs = int(obs[:, 0].sum())
        if songs < min_songs or song_weeks == 0:
            continue
        c = counts[:, a:b]
        rows.append(dict(x=(a + 1 + b) / 2, start=a + 1, end=b, songs=songs,
                         plays=(c * obs).sum() / song_weeks,
                         active=((c > 0) & obs).sum() / song_weeks))
    return pd.DataFrame(rows)


def _cohorts(first_year, max_groups=4, min_size=20):
    """Split songs into up to `max_groups` runs of whole discovery years with similar song counts."""
    years = first_year.value_counts().sort_index()
    if len(years) < 2:
        return None
    groups = min(max_groups, len(first_year) // min_size, len(years))
    if groups < 2:
        return None
    cuts = np.ceil(years.cumsum() / years.sum() * groups).clip(1, groups).astype(int)
    labels = {}
    for g in sorted(cuts.unique()):
        ys = cuts.index[cuts == g]
        labels[g] = str(ys.min()) if ys.min() == ys.max() else f'{ys.min()}-{ys.max()}'
    return first_year.map(cuts).map(labels)


def create_heavy_rotation_chart(history_df, timezone='America/New_York', min_plays=30,
                                min_songs=10, output_dir='Results'):
    """
    Lifecycle of heavily played songs, aligned on each song's first listen.

    Uses `history_df`: the full history (no date filter, since a lifecycle spans years)
    with the play filters applied. Songs are tracks with `min_plays`+ plays.
    For each week since first listen, shows the average plays per song and the share
    of songs played at least once. Songs first heard recently only count toward weeks
    that have fully happened, so the tail isn't dragged down by songs too new to have one.
    """
    history = music_rows(prepare_frame(history_df, timezone))
    if history.empty:
        return None

    totals = history['track_artist'].value_counts()
    songs = totals[totals >= min_plays].index
    if len(songs) < min_songs:
        print(f"Skipping heavy rotation chart: only {len(songs)} songs with {min_plays}+ plays.")
        return None

    first = history.groupby('track_artist')['ts'].min()
    plays = history[history['track_artist'].isin(songs)]
    data_end = history['ts'].max()
    first = first.loc[songs]
    song_idx = pd.Series(np.arange(len(songs)), index=songs)
    week = ((plays['ts'] - plays['track_artist'].map(first)).dt.days // 7).to_numpy()
    observed_weeks = ((data_end - first).dt.days // 7).to_numpy()  # complete weeks seen per song
    max_week = int(observed_weeks.max())
    if max_week < 2:
        return None

    counts = np.zeros((len(songs), max_week + 1))
    keep = week < max_week + 1
    np.add.at(counts, (song_idx[plays['track_artist']].to_numpy()[keep], week[keep]), 1)
    counts = counts[:, :max_week]
    observed = np.arange(max_week)[None, :] < observed_weeks[:, None]
    bins = _week_bins(max_week)

    overall = _lifecycle(counts, observed, bins, min_songs)
    first_local = first.dt.tz_convert(timezone)
    cohorts = _cohorts(pd.Series(first_local.dt.year.to_numpy(), index=songs))

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=['Average plays per song per week',
                                        'Share of songs played at least once that week'])
    series = []
    if cohorts is not None:
        for i, label in enumerate(dict.fromkeys(cohorts.sort_values())):
            mask = (cohorts == label).to_numpy()
            series.append((f'First heard {label}', _lifecycle(counts[mask], observed[mask], bins, min_songs),
                           dict(color=CATEGORICAL[i], width=2), int(mask.sum())))
    series.append(('All songs', overall, dict(color='#0b0b0b', width=3.5), len(songs)))

    for name, frame, line, n in series:
        if frame.empty:
            continue
        span = np.where(frame['start'] == frame['end'], 'week ' + frame['start'].astype(str),
                        'weeks ' + frame['start'].astype(str) + '-' + frame['end'].astype(str))
        custom = np.column_stack([span, frame['songs']])
        legend_name = f'{name} ({n:,} songs)'
        fig.add_trace(go.Scatter(
            x=frame['x'], y=frame['plays'], name=legend_name, legendgroup=name, mode='lines',
            line=line, customdata=custom,
            hovertemplate=f'<b>{name}</b><br>%{{customdata[0]}}<br>%{{y:.2f}} plays per song per week'
                          '<br>%{customdata[1]} songs observed<extra></extra>',
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=frame['x'], y=frame['active'], name=legend_name, legendgroup=name, mode='lines',
            line=line, customdata=custom, showlegend=False,
            hovertemplate=f'<b>{name}</b><br>%{{customdata[0]}}<br>%{{y:.0%}} of songs played'
                          '<br>%{customdata[1]} songs observed<extra></extra>',
        ), row=2, col=1)

    # Headline stats from the all-songs curve (single weeks, not bins)
    obs_n = observed.sum(axis=0)
    weekly_active = ((counts > 0) & observed).sum(axis=0) / np.maximum(obs_n, 1)
    weekly_plays = (counts * observed).sum(axis=0) / np.maximum(obs_n, 1)
    valid = obs_n >= min_songs
    below_half = np.where(valid & (weekly_active < 0.5))[0]
    half_note = f'fewer than half are still played by week {below_half[0] + 1}' if len(below_half) else ''
    year_note = ''
    if max_week > 52 and valid[48:52].all():
        year_note = f'{weekly_active[48:52].mean():.0%} are still played in a given week a year later'
    stats = '; '.join(s for s in [f'week 1 averages {weekly_plays[0]:.1f} plays', half_note, year_note] if s)

    ticks = [(v, t) for v, t in _WEEK_TICKS if v <= max_week]
    fig.update_xaxes(type='log', tickvals=[v for v, _ in ticks], ticktext=[t for _, t in ticks],
                     range=[0, np.log10(max_week)])
    fig.update_xaxes(title='Time since first listen (log scale)', row=2, col=1)
    fig.update_yaxes(rangemode='tozero', title='Plays', row=1, col=1)
    fig.update_yaxes(rangemode='tozero', tickformat='.0%', title='Songs', row=2, col=1)
    fig.update_layout(
        template=TEMPLATE, height=760,
        title=titled('Heavy Rotation', history,
                     note=f'full history; songs with {min_plays}+ plays, aligned on first listen; {stats}'),
        legend=dict(orientation='h', y=-0.12, x=0, yanchor='top'),
    )
    return save_figure(fig, 'heavy_rotation.html', output_dir, 'Heavy rotation')


def create_concentration_chart(df, timezone='America/New_York', top_n=10, output_dir='Results'):
    """Per year: share of plays going to that year's top-N artists, and distinct artists played."""
    data = music_rows(prepare_frame(df, timezone))
    if data.empty:
        return None
    data['year'] = data['local_time'].dt.year

    rows = []
    for year, yd in data.groupby('year'):
        counts = yd[ARTIST_COLUMN].value_counts()
        rows.append({'year': str(year),
                     'top_share': counts.head(top_n).sum() / counts.sum(),
                     'top1_share': counts.iloc[0] / counts.sum(),
                     'top1': counts.index[0],
                     'artists': len(counts), 'plays': counts.sum()})
    summary = pd.DataFrame(rows)

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                        subplot_titles=(f"Share of plays going to that year's top {top_n} artists",
                                        'Distinct artists played'))
    fig.add_trace(go.Scatter(
        x=summary['year'], y=summary['top_share'], mode='lines+markers+text', line=dict(color=PRIMARY),
        text=summary['top_share'].map(lambda v: f'{v:.0%}'), textposition='top center',
        textfont=dict(size=10, color=TEXT_SECONDARY), showlegend=False,
        customdata=summary[['top1', 'top1_share', 'plays']].values,
        hovertemplate=('%{x}: %{y:.1%} of plays<br>#1 %{customdata[0]} (%{customdata[1]:.1%})'
                       '<br>%{customdata[2]:,} plays<extra></extra>'),
    ), row=1, col=1)
    fig.add_trace(go.Bar(
        x=summary['year'], y=summary['artists'], marker_color=PRIMARY, showlegend=False,
        hovertemplate='%{x}: %{y:,} artists<extra></extra>',
    ), row=2, col=1)
    fig.update_yaxes(tickformat='.0%', range=[0, 1.05], title_text='Share', row=1, col=1)
    fig.update_yaxes(title_text='Artists', row=2, col=1)
    fig.update_xaxes(type='category')
    fig.update_layout(template=TEMPLATE, height=650,
                      title=titled('Listening Concentration', data,
                                   note='by year; lower share = more variety'))
    return save_figure(fig, 'listening_concentration.html', output_dir, 'Concentration chart')


def create_depth_charts(df, timezone='America/New_York', top_n=20, n_artists=40, output_dir='Results'):
    """Top albums by plays, and artist depth (distinct tracks played vs plays per track)."""
    data = music_rows(prepare_frame(df, timezone))
    if data.empty:
        return []
    paths = []

    if ALBUM_COLUMN in data.columns:
        albums = (data.dropna(subset=[ALBUM_COLUMN])
                  .groupby([ALBUM_COLUMN, ARTIST_COLUMN])
                  .agg(plays=('ts', 'size'), tracks=('track_artist', 'nunique'), minutes=('minutes', 'sum'))
                  .nlargest(top_n, 'plays').reset_index())
        albums['label'] = albums[ALBUM_COLUMN] + ' - ' + albums[ARTIST_COLUMN]
        fig = go.Figure(go.Bar(
            x=albums['plays'], y=albums['label'], orientation='h', marker_color=PRIMARY,
            customdata=albums[['tracks', 'minutes']].assign(minutes=albums['minutes'] / 60).values,
            hovertemplate='%{y}<br>%{x:,} plays · %{customdata[0]} distinct tracks · '
                          '%{customdata[1]:,.1f} h<extra></extra>',
        ))
        fig.update_layout(template=TEMPLATE, title=titled('Top Albums', data, note=f'top {top_n} by play count'),
                          xaxis_title='Plays', yaxis=dict(autorange='reversed', title=None),
                          height=max(450, 28 * len(albums) + 150))
        paths.append(save_figure(fig, 'top_albums.html', output_dir, 'Top albums'))

    artists = (data.groupby(ARTIST_COLUMN)
               .agg(plays=('ts', 'size'), tracks=('track_artist', 'nunique'))
               .nlargest(n_artists, 'plays').reset_index())
    artists['plays_per_track'] = artists['plays'] / artists['tracks']
    label_mask = artists.index < 12
    fig = go.Figure(go.Scatter(
        x=artists['tracks'], y=artists['plays_per_track'], mode='markers+text',
        text=np.where(label_mask, artists[ARTIST_COLUMN], ''), textposition='top center',
        textfont=dict(size=10, color=TEXT_SECONDARY),
        marker=dict(size=np.sqrt(artists['plays']) / np.sqrt(artists['plays'].max()) * 36 + 6,
                    color=PRIMARY, opacity=0.75, line=dict(color='#fcfcfb', width=2)),
        customdata=artists[[ARTIST_COLUMN, 'plays']].values,
        hovertemplate=('<b>%{customdata[0]}</b><br>%{x} distinct tracks<br>'
                       '%{y:.1f} plays per track · %{customdata[1]:,} plays<extra></extra>'),
    ))
    fig.update_layout(
        template=TEMPLATE,
        title=titled('Artist Depth', data,
                     note=f'top {n_artists} artists; right = deep catalog listening; '
                          'up = a few tracks on repeat; size = plays'),
        xaxis=dict(title='Distinct tracks played', type='log', tickvals=LOG_TICKS),
        yaxis=dict(title='Plays per track', type='log', tickvals=LOG_TICKS), height=650,
    )
    paths.append(save_figure(fig, 'artist_depth.html', output_dir, 'Artist depth'))
    return paths

"""Time and habit visualizations: calendar heatmap, weekday x hour grid,
minutes-based rankings, and listening sessions."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from chart_common import (TEMPLATE, PRIMARY, SEQUENTIAL, WEEKDAYS, TEXT_SECONDARY,
                          prepare_frame, music_rows, titled, period_freq,
                          to_period_start, save_figure)


def create_calendar_heatmap(df, timezone='America/New_York', output_dir='Results'):
    """GitHub-style calendar of minutes listened per day, one row per year."""
    data = prepare_frame(df, timezone)
    if data.empty:
        return None

    data['day'] = data['local_time'].dt.tz_localize(None).dt.normalize()
    daily = data.groupby('day').agg(minutes=('minutes', 'sum'), plays=('minutes', 'size'))

    all_days = pd.date_range(daily.index.min(), daily.index.max(), freq='D')
    daily = daily.reindex(all_days, fill_value=0)
    daily['year'] = daily.index.year
    daily['weekday'] = daily.index.weekday
    jan1_weekday = pd.to_datetime(daily['year'].astype(str) + '-01-01').dt.weekday.values
    daily['week'] = (daily.index.dayofyear - 1 + jan1_weekday) // 7

    years = sorted(daily['year'].unique())
    zmax = float(np.percentile(daily.loc[daily['minutes'] > 0, 'minutes'], 98)) if (daily['minutes'] > 0).any() else 1

    fig = make_subplots(rows=len(years), cols=1, subplot_titles=[str(y) for y in years],
                        vertical_spacing=min(0.06, 0.4 / max(len(years), 1)))
    for i, year in enumerate(years, start=1):
        yd = daily[daily['year'] == year]
        z = np.full((7, 54), np.nan)
        text = np.full((7, 54), '', dtype=object)
        wd, wk = yd['weekday'].to_numpy(int), yd['week'].to_numpy(int)
        z[wd, wk] = yd['minutes'].to_numpy()
        text[wd, wk] = [f"{day:%a %Y-%m-%d}<br>{m:.0f} min · {int(p)} plays"
                        for day, m, p in zip(yd.index, yd['minutes'], yd['plays'])]
        fig.add_trace(go.Heatmap(
            z=z, text=text, hoverinfo='text', x=list(range(54)), y=WEEKDAYS,
            colorscale=SEQUENTIAL, zmin=0, zmax=zmax, xgap=2, ygap=2,
            showscale=(i == 1),
            colorbar=dict(title='Minutes', thickness=12, len=min(1, 3 / len(years)), y=1, yanchor='top'),
        ), row=i, col=1)
        fig.update_yaxes(autorange='reversed', showgrid=False, tickfont=dict(size=10), row=i, col=1)
        fig.update_xaxes(showgrid=False, showticklabels=False, zeroline=False, row=i, col=1)

    fig.update_layout(
        template=TEMPLATE,
        title=titled('Calendar Heatmap', data,
                     note='minutes listened per day; color capped at the 98th percentile'),
        height=140 * len(years) + 120,
    )
    return save_figure(fig, 'calendar_heatmap.html', output_dir, 'Calendar heatmap')


def create_weekday_hour_heatmap(df, timezone='America/New_York', output_dir='Results'):
    """7 x 24 grid of average minutes listened per weekday/hour (local time)."""
    data = prepare_frame(df, timezone)
    if data.empty:
        return None

    data['weekday'] = data['local_time'].dt.weekday
    data['hour'] = data['local_time'].dt.hour
    grid = (data.groupby(['weekday', 'hour'])['minutes'].sum()
            .unstack(fill_value=0).reindex(index=range(7), columns=range(24), fill_value=0))

    # Average per calendar week so ranges of different lengths are comparable
    n_weeks = max((data['local_time'].max() - data['local_time'].min()).days / 7, 1)
    avg = grid / n_weeks

    hover = [[f"{WEEKDAYS[d]} {h:02d}:00<br>{avg.iloc[d, h]:.1f} min per week<br>"
              f"{grid.iloc[d, h] / 60:,.0f} hours total" for h in range(24)] for d in range(7)]

    fig = go.Figure(go.Heatmap(
        z=avg.values, x=[f'{h:02d}' for h in range(24)], y=WEEKDAYS,
        text=hover, hoverinfo='text', colorscale=SEQUENTIAL, zmin=0, xgap=2, ygap=2,
        colorbar=dict(title='Min / week', thickness=12),
    ))
    fig.update_layout(
        template=TEMPLATE,
        title=titled(f'Day of Week x Hour Heatmap ({timezone})', data,
                     note='average minutes listened per week'),
        xaxis_title='Hour of day', yaxis=dict(autorange='reversed', showgrid=False),
        xaxis=dict(showgrid=False), height=420,
    )
    return save_figure(fig, 'day_of_week_x_hour_heatmap.html', output_dir, 'Day of week x hour heatmap')


def _horizontal_hours_bar(frame, label_col, title, data, filename, output_dir, label, note=None):
    fig = go.Figure(go.Bar(
        x=frame['hours'], y=frame[label_col], orientation='h', marker_color=PRIMARY,
        text=frame['hours'].map(lambda h: f'{h:,.1f} h'), textposition='outside',
        textfont=dict(color=TEXT_SECONDARY, size=11),
        customdata=frame[['plays']].values,
        hovertemplate='%{y}<br>%{x:,.1f} hours · %{customdata[0]:,} plays<extra></extra>',
    ))
    fig.update_layout(
        template=TEMPLATE, title=titled(title, data, note=note),
        xaxis_title='Hours listened', yaxis=dict(autorange='reversed', title=None),
        height=max(450, 28 * len(frame) + 150),
    )
    return save_figure(fig, filename, output_dir, label)


def create_minutes_based_charts(df, timezone='America/New_York', top_n=20, output_dir='Results'):
    """Top artists, top tracks, and the listening trend measured in time instead of play counts."""
    data = prepare_frame(df, timezone)
    if data.empty:
        return []
    paths = []
    music = music_rows(data)

    artists = (music.groupby('master_metadata_album_artist_name')
               .agg(minutes=('minutes', 'sum'), plays=('minutes', 'size'))
               .nlargest(top_n, 'minutes').reset_index())
    artists['hours'] = artists['minutes'] / 60
    paths.append(_horizontal_hours_bar(artists, 'master_metadata_album_artist_name',
                                       'Top Artists by Hours', data,
                                       'top_artists_by_hours.html', output_dir, 'Top artists by hours',
                                       note=f'top {top_n} by time listened'))

    tracks = (music.groupby('track_artist')
              .agg(minutes=('minutes', 'sum'), plays=('minutes', 'size'))
              .nlargest(top_n, 'minutes').reset_index())
    tracks['hours'] = tracks['minutes'] / 60
    paths.append(_horizontal_hours_bar(tracks, 'track_artist',
                                       'Top Tracks by Hours', data,
                                       'top_tracks_by_hours.html', output_dir, 'Top tracks by hours',
                                       note=f'top {top_n} by time listened'))

    data['month'] = to_period_start(data['local_time'], 'M')
    monthly = data.groupby('month').agg(minutes=('minutes', 'sum'), plays=('minutes', 'size')).reset_index()
    monthly['hours'] = monthly['minutes'] / 60
    fig = go.Figure(go.Scatter(
        x=monthly['month'], y=monthly['hours'], mode='lines', line=dict(color=PRIMARY),
        fill='tozeroy', fillcolor='rgba(42,120,214,0.12)',
        customdata=monthly[['plays']].values,
        hovertemplate='%{x|%b %Y}<br>%{y:,.1f} hours · %{customdata[0]:,} plays<extra></extra>',
    ))
    fig.update_layout(template=TEMPLATE, title=titled('Monthly Hours', data, note='hours listened per month'),
                      xaxis_title=None, yaxis_title='Hours', hovermode='x unified')
    paths.append(save_figure(fig, 'monthly_hours.html', output_dir, 'Monthly hours'))
    return paths


def build_sessions(data, gap_minutes=20):
    """
    Group plays into listening sessions. Spotify's `ts` is when a play *ended*,
    so a play's start is ts - ms_played. A new session begins when the gap between
    the previous play's end and this play's start exceeds `gap_minutes`.
    """
    d = data.sort_values('ts').copy()
    d['end'] = d['ts']
    d['start'] = d['ts'] - pd.to_timedelta(d['ms_played'].fillna(0), unit='ms')
    gap = (d['start'] - d['end'].shift()).dt.total_seconds() / 60
    d['session_id'] = (gap.isna() | (gap > gap_minutes)).cumsum()
    sessions = d.groupby('session_id').agg(
        start=('start', 'min'), end=('end', 'max'),
        plays=('ts', 'size'), listened=('minutes', 'sum'),
    )
    sessions['length_min'] = (sessions['end'] - sessions['start']).dt.total_seconds() / 60
    return sessions


def create_session_charts(df, timezone='America/New_York', gap_minutes=20, output_dir='Results'):
    """Distribution of session lengths and when sessions start."""
    data = prepare_frame(df, timezone)
    if data.empty:
        return []
    sessions = build_sessions(data, gap_minutes)
    sessions['start_local'] = sessions['start'].dt.tz_convert(timezone)
    paths = []
    note = f'a new session starts after {gap_minutes}+ min of silence'

    bins = [0, 5, 15, 30, 60, 120, 240, 480, np.inf]
    labels = ['<5 min', '5-15 min', '15-30 min', '30-60 min', '1-2 h', '2-4 h', '4-8 h', '8 h+']
    sessions['bucket'] = pd.cut(sessions['length_min'], bins=bins, labels=labels, right=False)
    dist = sessions.groupby('bucket', observed=False).agg(
        sessions=('plays', 'size'), hours=('listened', 'sum')).reset_index()
    dist['hours'] = dist['hours'] / 60
    dist['share'] = dist['sessions'] / dist['sessions'].sum()

    fig = go.Figure(go.Bar(
        x=dist['bucket'].astype(str), y=dist['sessions'], marker_color=PRIMARY,
        customdata=dist[['share', 'hours']].values,
        hovertemplate='%{x}<br>%{y:,} sessions (%{customdata[0]:.0%})<br>'
                      '%{customdata[1]:,.0f} hours listened<extra></extra>',
    ))
    median = sessions['length_min'].median()
    fig.update_layout(
        template=TEMPLATE,
        title=titled('Session Length', data,
                     note=f'median {median:.0f} min across {len(sessions):,} sessions; {note}'),
        xaxis_title='Session length', yaxis_title='Sessions',
    )
    paths.append(save_figure(fig, 'session_length.html', output_dir, 'Session length'))

    sessions['hour'] = sessions['start_local'].dt.hour
    by_hour = sessions.groupby('hour').agg(
        sessions=('plays', 'size'), median_len=('length_min', 'median')
    ).reindex(range(24), fill_value=0).reset_index()
    fig = go.Figure(go.Bar(
        x=by_hour['hour'], y=by_hour['sessions'], marker_color=PRIMARY,
        customdata=by_hour[['median_len']].values,
        hovertemplate='%{x:02d}:00<br>%{y:,} sessions started<br>'
                      'median length %{customdata[0]:.0f} min<extra></extra>',
    ))
    fig.update_layout(
        template=TEMPLATE,
        title=titled(f'Session Start Times ({timezone})', data, note=note),
        xaxis=dict(title='Hour of day', dtick=1), yaxis_title='Sessions started',
    )
    paths.append(save_figure(fig, 'session_start_times.html', output_dir, 'Session start times'))
    return paths

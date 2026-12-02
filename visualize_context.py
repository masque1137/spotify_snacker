"""Context visualizations: offline/incognito use, and podcasts vs music."""
import pandas as pd
import plotly.graph_objects as go

from chart_common import (TEMPLATE, PRIMARY, SECONDARY, CATEGORICAL, TEXT_SECONDARY, TRACK_COLUMN,
                          prepare_frame, titled, to_bool, period_freq, to_period_start, save_figure)


def create_offline_incognito_chart(df, timezone='America/New_York', output_dir='Results'):
    """Monthly share of plays that happened offline or in a private (incognito) session."""
    data = prepare_frame(df, timezone)
    cols = [c for c in ('offline', 'incognito_mode') if c in data.columns]
    if data.empty or not cols:
        return None
    for c in cols:
        data[c] = to_bool(data[c])
    data['month'] = to_period_start(data['local_time'], 'M')
    monthly = data.groupby('month')[cols].agg(['mean', 'sum'])
    plays = data.groupby('month').size()

    names = {'offline': 'Offline', 'incognito_mode': 'Private session'}
    colors = {'offline': PRIMARY, 'incognito_mode': SECONDARY}
    fig = go.Figure()
    for c in cols:
        if monthly[(c, 'sum')].sum() == 0:
            continue
        fig.add_trace(go.Scatter(
            x=monthly.index, y=monthly[(c, 'mean')], name=names[c], mode='lines',
            line=dict(color=colors[c], shape='hv'),
            customdata=pd.concat([monthly[(c, 'sum')], plays], axis=1).values,
            hovertemplate=f'{names[c]}: %{{y:.1%}} (%{{customdata[0]:,}} of %{{customdata[1]:,}} plays)<extra></extra>',
        ))
    if not fig.data:
        print("Skipping offline/incognito chart: no offline or private-session plays.")
        return None
    totals = ', '.join(f"{names[c].lower()} {data[c].mean():.1%}" for c in cols)
    fig.update_layout(
        template=TEMPLATE, hovermode='x unified',
        title=titled('Offline & Private Sessions', data,
                     note=f'monthly share of plays; overall: {totals}'),
        yaxis=dict(title='Share of plays', tickformat='.0%', rangemode='tozero'), xaxis_title=None,
    )
    return save_figure(fig, 'offline_and_private_sessions.html', output_dir, 'Offline & private sessions')


def _content_type(data):
    kind = pd.Series('Music', index=data.index)
    if 'episode_name' in data.columns:
        kind[data['episode_name'].notna()] = 'Podcast'
    if 'audiobook_title' in data.columns:
        kind[data['audiobook_title'].notna()] = 'Audiobook'
    kind[(kind == 'Music') & data[TRACK_COLUMN].isna()] = 'Unknown'
    return kind


def create_podcast_vs_music_charts(df, timezone='America/New_York', top_n=15, output_dir='Results'):
    """
    Hours per month by content type, and top podcast shows by hours.
    Expects data that has NOT had MUSIC_ONLY_MODE applied.
    """
    data = prepare_frame(df, timezone)
    if data.empty:
        return []
    data['kind'] = _content_type(data)
    if not (data['kind'] == 'Podcast').any() and not (data['kind'] == 'Audiobook').any():
        print("Skipping podcast charts: no podcast or audiobook plays in range.")
        return []
    paths = []

    freq = period_freq(data)
    data['period'] = to_period_start(data['local_time'], freq)
    table = data.groupby(['period', 'kind'])['minutes'].sum().unstack(fill_value=0) / 60
    order = [k for k in ('Music', 'Podcast', 'Audiobook', 'Unknown') if k in table.columns]
    colors = {'Music': PRIMARY, 'Podcast': SECONDARY, 'Audiobook': CATEGORICAL[2], 'Unknown': '#c3c2b7'}
    fig = go.Figure()
    for k in order:
        fig.add_trace(go.Bar(x=table.index, y=table[k], name=k, marker_color=colors[k],
                             hovertemplate=f'{k}: %{{y:,.1f}} h<extra></extra>'))
    bucket = 'Month' if freq == 'M' else 'Quarter'
    shares = data.groupby('kind')['minutes'].sum()
    shares = shares / shares.sum()
    fig.update_layout(
        template=TEMPLATE, barmode='stack', bargap=0.1, hovermode='x unified',
        title=titled('Podcasts vs Music', data,
                     note=f'hours per {bucket.lower()}; '
                          + ', '.join(f'{k.lower()} {shares[k]:.0%}' for k in order)),
        yaxis_title='Hours', xaxis_title=None,
    )
    paths.append(save_figure(fig, 'podcasts_vs_music.html', output_dir, 'Podcasts vs music'))

    pods = data[data['kind'] == 'Podcast']
    if 'episode_show_name' in pods.columns and not pods.empty:
        shows = (pods.groupby('episode_show_name')
                 .agg(minutes=('minutes', 'sum'), episodes=('episode_name', 'nunique'))
                 .nlargest(top_n, 'minutes').reset_index())
        shows['hours'] = shows['minutes'] / 60
        fig = go.Figure(go.Bar(
            x=shows['hours'], y=shows['episode_show_name'], orientation='h', marker_color=SECONDARY,
            text=shows['hours'].map(lambda h: f'{h:,.1f} h'), textposition='outside',
            textfont=dict(size=11, color=TEXT_SECONDARY),
            customdata=shows[['episodes']].values,
            hovertemplate='%{y}<br>%{x:,.1f} hours · %{customdata[0]} episodes<extra></extra>',
        ))
        fig.update_layout(template=TEMPLATE, title=titled('Top Podcasts', pods, note=f'top {top_n} by hours listened'),
                          xaxis_title='Hours listened', yaxis=dict(autorange='reversed', title=None),
                          height=max(450, 28 * len(shows) + 150))
        paths.append(save_figure(fig, 'top_podcasts.html', output_dir, 'Top podcasts'))
    return paths

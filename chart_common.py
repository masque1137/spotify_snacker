"""Shared theme, data preparation, and save helpers for the extended visualizations."""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio


# ---------------------------------------------------------------------------
# Palette (validated categorical order; see README "Chart styling")
# ---------------------------------------------------------------------------
SURFACE = '#fcfcfb'
TEXT_PRIMARY = '#0b0b0b'
TEXT_SECONDARY = '#52514e'
GRID = '#e6e5e0'
NEUTRAL = '#c3c2b7'  # "Other" / de-emphasized series

CATEGORICAL = [
    '#2a78d6',  # blue
    '#eb6834',  # orange
    '#1baf7a',  # aqua
    '#eda100',  # yellow
    '#e87ba4',  # magenta
    '#008300',  # green
    '#6250d6',  # violet
    '#e34948',  # red
]

# Single-hue sequential ramp (blue, light -> dark)
SEQUENTIAL = [
    [0.0, '#f0efec'],
    [0.000001, '#cde2fb'],
    [0.25, '#86b6ef'],
    [0.5, '#3987e5'],
    [0.75, '#1c5cab'],
    [1.0, '#0d366b'],
]

PRIMARY = CATEGORICAL[0]
SECONDARY = CATEGORICAL[1]

TRACK_COLUMN = 'master_metadata_track_name'
ARTIST_COLUMN = 'master_metadata_album_artist_name'
ALBUM_COLUMN = 'master_metadata_album_album_name'

WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


def _build_template():
    template = go.layout.Template()
    template.layout = go.Layout(
        font=dict(family='Inter, Segoe UI, Helvetica, Arial, sans-serif', size=13, color=TEXT_PRIMARY),
        title=dict(font=dict(size=18, color=TEXT_PRIMARY), x=0.01, xanchor='left'),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        colorway=CATEGORICAL,
        hovermode='closest',
        hoverlabel=dict(bgcolor='white', bordercolor=GRID, font=dict(color=TEXT_PRIMARY)),
        legend=dict(font=dict(color=TEXT_SECONDARY)),
        xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID,
                   tickfont=dict(color=TEXT_SECONDARY), title=dict(font=dict(color=TEXT_SECONDARY))),
        yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID, automargin=True,
                   tickfont=dict(color=TEXT_SECONDARY), title=dict(font=dict(color=TEXT_SECONDARY))),
        colorscale=dict(sequential=SEQUENTIAL),
        bargap=0.25,
        margin=dict(t=90, l=70, r=40, b=60),
    )
    template.data.bar = [go.Bar(marker=dict(line=dict(width=0)))]
    template.data.scatter = [go.Scatter(line=dict(width=2), marker=dict(size=8))]
    return template


pio.templates['snacker'] = _build_template()
TEMPLATE = 'snacker'


# ---------------------------------------------------------------------------
# Data preparation
# ---------------------------------------------------------------------------
def platform_family(platform):
    """Collapse Spotify's very specific platform strings into a handful of families."""
    if not isinstance(platform, str):
        return 'Unknown'
    p = platform.lower()
    if 'android' in p:
        return 'Android'
    if 'ios' in p or 'iphone' in p or 'ipad' in p:
        return 'iOS'
    if 'windows' in p:
        return 'Windows'
    if 'os x' in p or 'osx' in p or 'mac' in p:
        return 'macOS'
    if 'web' in p:
        return 'Web player'
    if 'linux' in p:
        return 'Linux'
    if 'cast' in p:
        return 'Cast'
    if any(k in p for k in ('tv', 'roku', 'xbox', 'playstation', 'ps4', 'ps5')):
        return 'TV / console'
    if any(k in p for k in ('sonos', 'alexa', 'echo', 'speaker', 'google_home', 'partner')):
        return 'Speaker / partner'
    return 'Other'


def to_bool(series):
    """Normalize booleans that may have round-tripped through CSV as strings."""
    if series.dtype == bool:
        return series
    mapping = {'true': True, '1': True, '1.0': True, 'false': False, '0': False, '0.0': False}
    return series.astype(str).str.strip().str.lower().map(mapping).fillna(False).astype(bool)


def prepare_frame(df, timezone='America/New_York', date_column='ts'):
    """
    Return a copy of the streaming data with common derived columns:
    ts (UTC datetime), local_time, minutes, track_artist, platform_family.
    """
    out = df.copy()
    out[date_column] = pd.to_datetime(out[date_column], errors='coerce', utc=True)
    out = out.dropna(subset=[date_column])
    out['local_time'] = out[date_column].dt.tz_convert(timezone)
    out['minutes'] = out['ms_played'].fillna(0) / 60000
    if TRACK_COLUMN in out.columns and ARTIST_COLUMN in out.columns:
        out['track_artist'] = out[TRACK_COLUMN] + ' - ' + out[ARTIST_COLUMN]
    if 'platform' in out.columns:
        out['platform_family'] = out['platform'].map(platform_family)
    return out


def skip_tracked(df):
    """
    Rows from months where Spotify actually recorded skips. The `skipped` flag is
    False for every play in some stretches of history (it simply wasn't logged),
    which would otherwise read as a 0% skip rate.
    """
    if 'skipped' not in df.columns or df.empty:
        return df.iloc[0:0]
    skipped = to_bool(df['skipped'])
    ts = pd.to_datetime(df['ts'], errors='coerce', utc=True)
    month = ts.dt.tz_localize(None).dt.to_period('M')
    tracked_months = month[skipped].unique()
    return df[month.isin(tracked_months)]


def music_rows(df):
    """Rows that are music tracks (have a track and artist name)."""
    return df.dropna(subset=[TRACK_COLUMN, ARTIST_COLUMN])


def time_range_subtitle(df, date_column='local_time'):
    """Short 'YYYY-MM-DD to YYYY-MM-DD' subtitle for a prepared frame."""
    if df.empty:
        return ''
    return f"{df[date_column].min():%Y-%m-%d} to {df[date_column].max():%Y-%m-%d}"


def titled(title, df, note=None):
    """Chart title with the data's date range (and an optional note) as a subtitle."""
    sub = time_range_subtitle(df)
    if note:
        sub = f'{sub} · {note}' if sub else note
    return f'{title}<br><sup>{sub}</sup>' if sub else title


def period_freq(df, date_column='local_time'):
    """Pick a sensible time bucket: monthly for short ranges, quarterly for long ones."""
    span_days = (df[date_column].max() - df[date_column].min()).days
    return 'M' if span_days <= 6 * 365 else 'Q'


def to_period_start(series, freq):
    """Convert local timestamps to naive period-start timestamps."""
    return series.dt.tz_localize(None).dt.to_period(freq).dt.start_time


def save_figure(fig, filename, output_dir='Results', label='Chart'):
    output_path = Path(output_dir) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(output_path)
    print(f"{label} saved to: {output_path}")
    return str(output_path)

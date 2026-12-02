# Spotify Snacker 🎵

> Because Spotify's Yearly Wrapped has gotten lame

A Python-based tool to analyze your Spotify Extended Streaming History and generate comprehensive visualizations of your listening habits.

## Features

### Data Analysis
- **Extended Streaming History Support**: Processes Spotify's extended streaming history JSON files
- **Date Range Filtering**: Analyze specific time periods or entire listening history
- **Smart Filtering Options**:
  - Filter by minimum play duration (30+ seconds for "real" plays)
  - Music-only mode (exclude podcasts)
  - Timezone-aware analysis

### Visualizations

The tool generates interactive HTML visualizations using Plotly. Each chart's title matches its name below, and it is saved to `Results/` under the file name shown in parentheses.

#### Temporal Analysis
- **Daily Listening Histogram** (`daily_listening_histogram.html`): Track count per day over time
- **Hourly Listening Patterns** (`hourly_listening_patterns.html`): See when you listen most throughout the day (timezone-aware)
- **Monthly Trends** (`monthly_trends.html`): Track count per month over time

#### Content Analysis
- **Top Artists** (`top_artists.html`): Your top 20 most-played artists
- **Top Tracks** (`top_tracks.html`): Your top 20 most-played songs (with artist attribution)
- **First Heard vs Yearly Rank** (`first_heard_vs_yearly_rank.html`): When you first heard each year's top 20 tracks, against their rank that year
- **Same-Year Discovery Rate** (`same_year_discovery_rate.html`): Percentage of each year's top 20 tracks that were first heard in that same year
- **Platform Distribution** (`platform_distribution.html`): Where you listen (desktop, mobile, web, etc.)
- **Country Distribution** (`country_distribution.html`): Geographic breakdown of plays
- **Reason End Analysis** (`reason_end_analysis.html`): How plays end (finished, skipped, logged out, etc.)

#### Skip Behavior Analysis

Charts based on Spotify's `skipped` flag only use months where Spotify actually logged skips (see [Caveats in the data](#caveats-in-the-data)); each chart's subtitle shows what share of plays that covers.

- **Most Skipped Tracks** (`most_skipped_tracks.html`): Top 50 tracks by number of skips
- **Most Likely to Skip** (`most_likely_to_skip.html`): 50 tracks with the highest skip rates (min. 10 plays)
- **Least Likely to Skip** (`least_likely_to_skip.html`): Your 50 never-skip favorites (min. 10 plays)
- **Skip Button Analysis** (`skip_button_analysis.html`): Top 50 tracks ended with the forward button (uses `reason_end`, which is logged throughout, so no month filter is needed)
- **Skip Rate by Context** (`skip_rate_by_context.html`): Skip rate split by shuffle on/off, how the play started, platform, and hour of day

#### Time & Habits
- **Calendar Heatmap** (`calendar_heatmap.html`): GitHub-style grid of minutes listened per day, one row per year
- **Day of Week x Hour Heatmap** (`day_of_week_x_hour_heatmap.html`): Average minutes per week for each weekday/hour (timezone-aware)
- **Top Artists by Hours** (`top_artists_by_hours.html`): Top 20 artists by time listened rather than play count
- **Top Tracks by Hours** (`top_tracks_by_hours.html`): Top 20 tracks by time listened rather than play count
- **Monthly Hours** (`monthly_hours.html`): Hours listened per month
- **Session Length** (`session_length.html`): How long your listening sessions last. Plays are grouped into sessions, and a new session starts after 20+ minutes of silence
- **Session Start Times** (`session_start_times.html`): What hour of the day your sessions start

#### Taste Over Time
- **Artist Rank Bump Chart** (`artist_rank_bump_chart.html`): Each artist's rank per year (or per month for a single-year range), for artists that made a top 10
- **Artist Share Over Time** (`artist_share_over_time.html`): 100% stacked area of the top artists' share of plays, with everything else as "Other"
- **Music Discovery** (`music_discovery.html`): New tracks and artists per month, plus the share of plays going to tracks first heard in the last 90 days
- **Track Lifespans** (`track_lifespans.html`): For your top 25 tracks, every play as a tick from first listen to last. The tracks are your 25 most-played in the analysis range after all filters (the same ranking as Top Tracks). Each track's ticks span your **whole history** up to the end of the range, so a 2024 favorite you first heard in 2019 starts in 2019. The play filters (`SPOTIFY_DEFINED_PLAY`, `MUSIC_ONLY_MODE`) still apply to the ticks, so with the 30-second filter on, quick skips aren't drawn.
- **Heavy Rotation** (`heavy_rotation.html`): The lifecycle of your most-played songs. Every song with 30+ plays (set by `HEAVY_ROTATION_MIN_PLAYS`) is lined up on the week you first heard it. The top panel shows average plays per song for each week after that first listen, and the bottom panel shows the share of those songs you still played at least once that week, on a log time axis from week 1 to 10+ years. A thick line shows all songs together, and thinner lines split them by when you discovered them, so you can see whether you burn out on songs faster or slower than you used to. It always uses your **full history** with the play filters applied, ignoring the date range, because a lifecycle spans years.
- **Listening Concentration** (`listening_concentration.html`): Share of each year's plays going to that year's top 10 artists, and distinct artists per year
- **Top Albums** (`top_albums.html`): Top 20 albums by play count
- **Artist Depth** (`artist_depth.html`): Distinct tracks played vs plays per track for your top 40 artists

#### Behavior & Context
- **Track Completion** (`track_completion.html`): How much of each track you hear, per top artist
- **Play Start/End Flow** (`play_start_end_flow.html`): Sankey diagram from how plays start (`reason_start`) to how they end (`reason_end`)
- **Offline & Private Sessions** (`offline_and_private_sessions.html`): Monthly share of plays offline or in a private session
- **Podcasts vs Music** (`podcasts_vs_music.html`): Hours per month (or quarter, for long ranges) by content type
- **Top Podcasts** (`top_podcasts.html`): Top 15 podcasts by hours listened

#### Wrapped Summary
- **Wrapped Summary** (`wrapped_summary.html`): A year-by-year page with hours, plays, artists, new discoveries, skip rate, peak hour, biggest day, and top 5 artists/tracks for every year in range (supports light and dark mode)

## Setup

### Prerequisites
- Python 3.11+ (required by the pinned pandas 3.x / numpy 2.x)
- Spotify Extended Streaming History data

### Installation

1. Clone the repository:
```bash
git clone https://github.com/masque1137/spotify_snacker.git
cd spotify_snacker
```

2. Install required dependencies:
```bash
pip install -r requirements.txt
```

3. Request your Spotify data:
   - Go to [Spotify Privacy Settings](https://www.spotify.com/account/privacy/)
   - Request "Extended Streaming History"
   - Wait for Spotify to prepare your data (can take several days)
   - Download and extract to the `Data/Spotify Extended Streaming History/` folder

> **Note:** every `*.json` file in that folder is loaded. Spotify's export also includes `Streaming_History_Video_*.json`; remove those files if you only want audio history.

## Configuration

Create a `.env` file in the project root to customize analysis parameters:

```env
# Date Range Options (Option 1: Specify a year)
YEAR=2024

# Date Range Options (Option 2: Specify start and end dates)
START_DATE=2024-01-01
END_DATE=2024-12-31

# Timezone for hourly analysis (default: America/New_York)
TIMEZONE=America/New_York

# Filtering Options
SPOTIFY_DEFINED_PLAY=True    # Only count plays 30+ seconds
MUSIC_ONLY_MODE=True          # Exclude podcasts and Spotify-created content

# Minimum lifetime plays for a song to count in the Heavy Rotation chart (default: 30)
HEAVY_ROTATION_MIN_PLAYS=30
```

NOTE: if YEAR is filled in, START_DATE and END_DATE will be ignored

### Configuration Options

- **YEAR**: Analyze a specific year (takes precedence over START_DATE/END_DATE)
- **START_DATE** / **END_DATE**: Custom date range (format: YYYY-MM-DD)
- **TIMEZONE**: Your timezone for anything based on local time: hourly and weekday x hour patterns, the calendar heatmap, sessions, per-month/per-year buckets in the newer charts, and the summary page (e.g., 'America/Los_Angeles', 'Europe/London'; defaults to America/New_York)
- **SPOTIFY_DEFINED_PLAY**: Filter to plays of 30+ seconds (Spotify's metric for "real" plays). Default: `False`
- **MUSIC_ONLY_MODE**: Exclude podcasts and Spotify-generated content. Default: `False`
- **HEAVY_ROTATION_MIN_PLAYS**: Minimum lifetime plays for a song to be included in the Heavy Rotation chart. Default: `30`

### How filtering works

- Date filtering is applied to the raw UTC timestamps (`ts`), so a play just after local midnight on New Year's Day can land in the previous year's range. `TIMEZONE` is applied after filtering, for charts that use local time.
- `START_DATE` and `END_DATE` are both inclusive; listening on the end date itself is kept.
- If no dates are set, the whole history is analyzed.
- "First heard" dates are computed from your **entire** history, before any date or play filters are applied, so a track first heard in 2019 still shows 2019 even when analyzing 2024 only.

## Usage

Run the analysis:

```bash
python analyze.py
```

Results will be saved to the `Results/` directory as interactive HTML files.

### Caveats in the data

- **Skips aren't always recorded.** Spotify's `skipped` flag is `False` for every play in some stretches of history (e.g. most of 2017-2021 in some exports), which would otherwise show up as a 0% skip rate and drag every skip statistic down. All charts that use `skipped` (most skipped, most/least likely to be skipped, skip rate by context, and the summary page's skip rate) only use months where at least one skip was logged. The summary page shows "n/a" for a year when fewer than half its plays fall in such months. The run prints how many plays the skip charts used, e.g. `Skip charts: using 45204 of 116782 plays from months with skip data`.
- **`SPOTIFY_DEFINED_PLAY` changes skip and session numbers.** Dropping plays under 30 seconds removes most quick skips, so skip rates and session counts will be lower with it on.
- **Track length isn't in the export.** The track completion chart estimates each track's length as its longest single play across your whole history, and only includes tracks played at least 3 times.
- **Tracks are identified by name, not URI.** Charts group plays by `track name - artist name` rather than `spotify_track_uri`. The same song released on an album, a single, and a remaster has a different URI each time, so grouping by URI would split its plays; the name key merges them. The trade-off is that differently titled versions (e.g. "- Live", "- Acoustic Version") are still counted as separate tracks.
- **Heavy Rotation favors fast starters among recent songs.** A song needs 30+ lifetime plays to be included, and a song you found last year has had less time to get there. Recent songs that made the cut usually got there by being played heavily right away, so the most recent discovery group starts higher than older groups partly by construction. Weeks that haven't happened yet for a song are left out of the averages rather than counted as zero plays.
- **Video history is loaded too.** Every `*.json` in the data folder is ingested, including `Streaming_History_Video_*.json`; remove those files if you only want audio.
- **Podcast charts ignore `MUSIC_ONLY_MODE`.** They use the date-filtered data before the music-only filter, so they appear whenever there are podcast plays in range.

## Documentation

- Data flow diagram: `docs/spotify_data_flow.drawio`

## Project Structure

```
spotify_snacker/
├── analyze.py              # Main analysis script
├── ingest_data.py          # Data ingestion functions
├── visualize.py            # Original visualizations (counts, top lists, skips, pies)
├── visualize_habits.py     # Calendar, weekday x hour, minutes-based, sessions
├── visualize_taste.py      # Bump chart, artist share, discovery, lifespans, concentration, depth
├── visualize_behavior.py   # Skip rate by context, track completion, start/end flow
├── visualize_context.py    # Offline/private sessions, podcasts vs music
├── visualize_summary.py    # Year-by-year "Wrapped" summary page
├── chart_common.py         # Shared chart theme, palette, and data-prep helpers
├── utility_methods.py      # Helper functions (filtering, saving)
├── docs/
│   └── spotify_data_flow.drawio
├── Data/
│   └── Spotify Extended Streaming History/
│       └── Streaming_History_Audio_*.json
└── Results/                # Generated visualizations (HTML files)
```

## Output Files

Everything is written to the `Results/` directory:

- `combined_streaming_data.csv` - Raw combined data
- `filtered_streaming_data.csv` - Data after applying filters
- One HTML file per chart, named as listed under [Visualizations](#visualizations). Charts with nothing to show (e.g. podcast charts when there are no podcast plays in range) are skipped.

Files are overwritten on each run. Files from older versions with different names (e.g. `listening_histogram.html`, `Listening by Platform from ..._pie_chart.html`) are not removed automatically.

## Chart styling

The newer charts share a Plotly template defined in `chart_common.py`: a colorblind-checked categorical palette (applied in a fixed order so each series keeps its color), a single-hue blue ramp for heatmaps, and muted gridlines. Charts with many series show the top 8 in color and the rest in gray or as "Other".

## Contributing

Contributions are welcome! Feel free to:
- Report bugs
- Suggest new features
- Submit pull requests

## License

See [LICENSE](LICENSE) file for details.

## Acknowledgments

Built with:
- [Pandas](https://pandas.pydata.org/) - Data manipulation
- [Plotly](https://plotly.com/python/) - Interactive visualizations
- [python-dotenv](https://github.com/theskumar/python-dotenv) - Configuration management

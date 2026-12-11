# hook-check

Measure the first 6 seconds of a vertical short video before you post it.
Runs on your Mac. The video never leaves it.

[中文说明](README.zh.md)

[![Top of the report for the demo clip: verdict, measured checks, timeline](examples/preview_en.jpg)](examples/demo_bottom/report_en.png)

The top of one report. [Full report](examples/demo_bottom/report_en.png) (the drop-off table and three re-cut recipes follow).

hook-check is a skill for AI agents (Claude Code, Codex and others that read
`SKILL.md`) plus the command-line tool it drives. The tool measures; your agent
looks at one contact sheet and writes the judgment; a lint rejects vague
writing; then the tool draws a one-page report in English and Chinese.

## What it measures

Every half second from 0 to 6 s, plus the last 6 s:

| Check | How |
|---|---|
| **Platform UI overlap** | Where on-screen text and faces fall under the TikTok, Reels, Shorts and Douyin interface (caption, username, right rail, top bar), drawn on phone mockups. Also checks the official safe zones that TikTok, Meta and Google publish. Each zone is marked measured or estimated. |
| **Phone legibility** | Text height converted to points on a 390 pt wide phone: 18 pt and up reads at a glance, under 13 pt does not. Contrast per WCAG. Counts unreadable lines in frame 1. |
| **Motion and cuts** | Share of pixels that change per half second (OpenCV), cuts, frozen stretches. |
| **Sound** | EBU R128 loudness (ffmpeg), silent gaps, keyboard-like clicks; speech transcription with mlx-whisper when you turn it on. |
| **Ending** | How long the video drags after the last change, and whether the last 6 s tell people where to go. |
| **Your reference videos** | First action frame, first caption length, first cut and changes in 3 s, compared with videos you add as references. |
| **Real retention** | After posting, log the retention curve; `calib report` shows which rules matched the seconds where people actually left. |

Then your agent writes, and the lint checks:

- a verdict: **Ready**, **Fix first** or **Re-cut**, with one line an editor can act on
- each medium or high risk second: what was measured, why it costs viewers, the exact edit
- three re-cut recipes of different types, built from footage already in the video
- what to leave alone, who the opening speaks to, and whether it fits the account

It also checks a script before anything is filmed (`script`) and compares two cuts (`compare`).

## Install

macOS only. Needs ffmpeg, the Xcode command line tools (for `swiftc`) and Python 3.10+.

```bash
brew install ffmpeg
xcode-select --install            # if swiftc is missing
git clone https://github.com/allenwu-blip/hook-check
cd hook-check
bash install.sh                   # .venv + builds bin/visionbatch from src/visionbatch.swift
bash install.sh --asr             # optional speech transcription, Apple Silicon only
```

For Claude Code, clone it into `~/.claude/skills/hook-check` instead and run
`install.sh` there. Then ask your agent: "Check the first 6 seconds of ./video.mp4 before I post it to TikTok."

Tested on macOS 27 on Apple Silicon with Python 3.15, OpenCV 5.1, NumPy 2.5, Pillow 13 and ffmpeg 9.
Older macOS versions and Intel Macs are untested. Speech (`--asr`) needs Apple Silicon.
Not available on Windows or Linux: text and face detection uses Apple Vision.

## Run it yourself

```bash
bash hookcheck.sh scan video.mp4 --platforms tiktok,reels,shorts   # or a public YouTube/TikTok link
# read hookcheck/video/judge.md and sheet_phone.jpg, write judgment.json
bash hookcheck.sh render hookcheck/video                            # LINT_OK -> report_en.png, report_zh.png, report.md
```

| Command | What it does |
|---|---|
| `scan <file or link>` | Measure. Public links are downloaded with yt-dlp first; private links need the file. |
| `render <dir>` | Lint judgment.json and draw the reports. |
| `script script.txt` | Check an unfilmed script. |
| `compare <old> <new>` | Compare two cuts, write compare.md. |
| `calib add-run / add-real / report` | Log posted videos and their real retention, then see which rules hold up. |
| `bench-add video.mp4 --id ...` | Add a reference video for the first-3-seconds comparison. |

Your accounts go in `accounts.json` (see `accounts.example.json`).

## For AI agents

`SKILL.md` is the full instruction set. In short:

- **When to use:** a 9:16 video about to be posted, a re-cut to compare, a script before filming, real retention to log.
- **When not to:** the middle of a long horizontal video; predicting views or retention percentages; links behind a login; Windows or Linux.
- **Steps:** `scan` → read judge.md once and the contact sheet once → write judgment.json from the draft → `render` until `LINT_OK` → reply with the verdict line, the top one or two edits with seconds, and the report path.
- **Good looks like:** "The caption 'Step 1: turn off 14 startup apps' sits at y 1725 to 1778, under the bottom username and caption UI on TikTok, Reels and Shorts (estimated zone), and outside all three official safe zones. Edit: move it above y 1248." Weak looks like: "The opening is not engaging enough."
- **Likely failures:** empty phrases, copying OCR typos, stating estimated zones as fact, inventing numbers, asking for footage that does not exist, opening too many frames.
- **Self-check:** `LINT_OK`; every number appears in judge.md; every medium or high second has an edit; the verdict matches the seconds; captions are 10 English words or fewer.

## Examples

`examples/` has two runs on a synthetic demo clip we made (no people, no real account):

- `demo_normal.mp4` → `demo_normal/`: captions in the middle of the frame. We made the first caption too wide by mistake; it runs off both edges and reads "ly laptop took 9 minutes to boo". The agent caught it from the measurements and the contact sheet.
- `demo_bottom.mp4` → `demo_bottom/`: the same clip with captions near the bottom, where the platform UI covers them.
- `script.txt` → `script/script_check.md`: a script checked before filming.

Each video folder has the report images, `report.md`, `judge.md`, the contact sheet and the `judgment.json` a fresh agent session wrote.

## Limits

- It reads the screen and the sound. It does not predict views or retention.
- The rule score is uncalibrated until you log real retention for about 10 videos. It only ranks problems.
- Organic UI zones: Douyin is measured; TikTok top bar and right rail are measured, the bottom is estimated; Reels and Shorts are estimated. Platforms only publish safe zones for ads.
- It looks at the first 6 and the last 6 seconds only.
- `judge.md`, the notes the agent reads, is written in Chinese. The reports come in both languages.

## Related open-source projects

| Project | What it does | How hook-check differs |
|---|---|---|
| [lytoos7/shortform-preflight](https://github.com/lytoos7/shortform-preflight) | Pre-upload linter suite: safe zones by edge contrast, caption files (SRT) readability, silence and loudness, loop seams; 100-point score | Reads burned-in text with OCR and converts it to phone points; per-half-second timeline; an agent-written judgment with re-cut recipes; real retention calibration |
| [hongfamonvAI/hook-lab](https://github.com/hongfamonvAI/hook-lab) | Claude skill that breaks down the hooks and scripts of other people's viral videos | Measures your own cut, frame by frame |
| [guimatheus92/mcp-video-analyzer](https://github.com/guimatheus92/mcp-video-analyzer) | MCP server that turns a video into frames and a transcript for an AI | General video reading; no hook rules or platform zones |
| [eiaimulyo-pixel/shorts-safe-zone](https://github.com/eiaimulyo-pixel/shorts-safe-zone) | OCR check for text inside the Shorts UI | Shorts only; hook-check uses its Shorts zone numbers (credited in NOTICE) |

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

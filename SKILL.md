---
name: hook-check
description: Audit the first 6 seconds of a vertical short video (TikTok, Instagram Reels, YouTube Shorts, Douyin) before it is posted. On the user's own Mac it measures, every half second, which on-screen text the platform UI will cover, whether that text is readable at phone size, motion, cuts, loudness and speech. The agent then writes a judgment that a lint checks, and the tool renders a one-page report in English and Chinese with the drop-off points, three re-cut recipes and what to leave alone. Also checks a script before filming, compares two cuts, and calibrates its rules against real retention after posting. macOS only; the video never leaves the machine. Use for "check my hook", "will people swipe away", "are my captions covered", "first 3 seconds", "safe zone", "retention", "before I post this".
---

# hook-check: measure the opening of a short video before you post it

The script does the measuring and the rule-based risk, so the numbers are
reproducible. You look at one contact sheet and write the judgment: what is on
screen, why a second costs viewers, how to re-cut it. A lint rejects vague or
unsupported writing before the report is drawn.

Paths below are relative to this skill's folder.

## Setup (once)

macOS with ffmpeg (`brew install ffmpeg`), the Xcode command line tools
(`xcode-select --install`) and Python 3.10 or newer. Tested on macOS 27 on Apple
Silicon; older versions and Intel Macs are untested.

```bash
bash install.sh          # makes .venv, builds bin/visionbatch (Apple Vision text and face detection)
bash install.sh --asr    # optional: speech transcription with mlx-whisper, Apple Silicon only
```

If `hookcheck.sh` prints `NOT_INSTALLED` or `NOT_BUILT`, run `install.sh` first.

## When to use it

- A vertical video (9:16) is about to be posted and the user wants to know if the opening holds.
- The user re-cut a video and wants to compare it with the previous cut.
- There is only a script, nothing filmed yet.
- The video has been up for a day and the user has real retention numbers to log.

## When not to use it

- The middle of a long horizontal video. The tool reads the first 6 and last 6 seconds.
- Someone wants a predicted view count or retention percentage. The tool does not predict them and neither should you.
- A link that needs a login (most Instagram links). Ask the user to save the file first.
- Windows or Linux. The text and face detection uses Apple Vision.

## Step by step

### 1. Measure

```bash
bash hookcheck.sh scan <video file or public link> --platforms tiktok,reels,shorts [--account <id>] [--asr off|auto]
```

- `--platforms`: where it will be posted, comma separated: tiktok, reels, shorts, douyin. The first one is the main platform. Default: tiktok,reels,shorts.
- `--account`: an entry in `accounts.json` (copied from `accounts.example.json` by install). Leave it out if the user has not described the account.
- `--asr auto` transcribes speech with mlx-whisper (Apple Silicon only, about 1.6 GB model on first run). Default `off`.
- The last lines print `OUT <dir>`, `VERDICT` with the rule levels per second, and `NEXT`. A 30 second video takes 20 to 40 seconds.
- Output goes to `hookcheck/<video name>/` next to the video unless you pass `--out`.

### 2. Look

- Read `<dir>/judge.md` once, all of it. It lists every measured number, the rule risks per half second, UI overlap, phone text size, ending, specialist words, and the account's audience. It is written in Chinese; read it as data and write your judgment in both languages.
- Open `<dir>/sheet_phone.jpg` once. It shows 0 to 7.5 s at phone size, one frame per half second. Green boxes are text at 18 pt or larger, yellow 13 to 18 pt, blue are faces. Each cell is tagged cut, big change, small change or still.
- Only if one moment is unclear, open that frame from `<dir>/frames/`. Do not open every frame.

### 3. Write judgment.json

Copy `judgment.draft.json` to `judgment.json` and rewrite it. Every text field has a `_zh` and an `_en` version.

| Field | What to write |
|---|---|
| `verdict.level` | `recut` if any second from 0 to 3 is high risk or three or more seconds are high; `fix` if any second is high or two or more are medium; otherwise `post`. |
| `verdict.line_zh/en` | One sentence an editor can act on: what works and the most urgent problem with its second. |
| `seconds` | Exactly 6 entries, `t` from 0 to 5. |
| `seconds[].level` | low, medium or high. Start from the rule level in judge.md. You may move it one step; moving it two steps needs `override_zh/en` saying why. |
| `seconds[].screen_zh/en` | What is visible: quoted on-screen text, its size, what moves, the change percentage from judge.md. |
| `seconds[].heard_zh/en` | What is heard: words if transcribed, music, effects, loudness. |
| `seconds[].reason_zh/en` | One sentence tied to a thing in that second, with a number from judge.md. |
| `seconds[].fix_zh/en` | Required for medium and high: the edit, down to time, position or which shot. |
| `openings` | Exactly 3 re-cut recipes, each a different type from: Payoff first, Cut into the action, Number up front, Before and after, Question on screen, Counter-intuitive claim. Put the type in `type_en` and the Chinese name (结果先放, 动作切入, 数字开场, 前后对照, 屏幕提问, 反常识) in `type_zh`. |
| `openings[].first_shot_zh/en` | The first second of the new cut. Prefer footage already in the video and say which second it comes from. |
| `openings[].on_screen_zh/en` | The caption card. English: 10 words or fewer (the lint stops at 12). |
| `openings[].say_zh/en` | Optional voice line. |
| `openings[].why_zh/en` | Why this keeps people watching. |
| `keep` | 1 to 3 things to leave alone, so the editor does not cut what works. |
| `audience` | `level` wide, medium or narrow, plus one sentence on who the opening speaks to. |
| `fit` | With `--account`: good, partial or poor plus why. Without it: `unknown`. |

Chinese text uses only commas and full stops (no semicolons, dashes or slashes). The lint checks this.

### 4. Render

```bash
bash hookcheck.sh render <dir>
```

`LINT_OK` means it passed and wrote `report_en.png`, `report_zh.png` and `report.md`.
`LINT_FAIL` lists what to fix in judgment.json. Fix it and run render again until `LINT_OK`.

### 5. Reply

Say three things: the verdict line, the one or two most important edits with their seconds, and the report path. Do not paste the whole report into the chat.

## What good looks like

From the demo clip in `examples/` (captions placed low on purpose):

- Weak reason: "The opening is not engaging enough." The lint rejects this.
- Good reason: "The caption 'Step 1: turn off 14 startup apps' sits at y 1725 to 1778, under the bottom username and caption UI on TikTok, Reels and Shorts (estimated zone), and outside all three official safe zones."
- Weak edit: "Improve the opening."
- Good edit: "Move the caption above y 1248, the lower edge of all three official safe zones, and keep it at 18 pt or more on a phone."
- Good recipe: type Number up front, opening frame "the 4.5 s card 'Boot time: 9:12 to 0:48' moved to 0 s", caption "9 minutes to 48 seconds", why "the result is the reason to stay, so show it first".

## Most likely ways this goes wrong

1. **Empty phrases.** Every reason needs a second, a thing on screen and a number from judge.md.
2. **Copying OCR mistakes.** OCR can merge words or misread a letter. Quote text the way it looks on the contact sheet.
3. **Stating estimated zones as fact.** Douyin is fully measured; the TikTok top bar and right rail are measured, its bottom is estimated; Reels and Shorts are estimated. Write "estimated zone" where judge.md says so. Being outside the official safe zone (the dashed green line) is certain; being under organic UI may be an estimate. Keep the two apart.
4. **Inventing numbers.** No predicted views, no retention percentages, no "30% better". Quote only what the tool measured.
5. **Asking for footage that is not there.** Build recipes from existing shots. If a new shot is needed, say "needs a reshoot".
6. **Opening too many images.** Read the contact sheet once.

## Check your own work

- `render` printed `LINT_OK`.
- Every number you wrote (seconds, pt, percent, y, LUFS) appears in judge.md.
- Every medium or high second has an edit that names the second and the thing to change.
- The verdict matches the seconds: a high second between 0 and 3 with `post` is wrong.
- Read the three captions aloud: each is 10 English words or fewer.

## Other commands

```bash
bash hookcheck.sh script script.txt               # before filming: one line per beat; may start with 0s or 2-4s and "caption:", "say:", "shot:"
bash hookcheck.sh compare <old dir> <new dir>     # compare two cuts, writes compare.md
bash hookcheck.sh calib add-run <dir> <platform> <link> "<posted time>"
bash hookcheck.sh calib add-real <run_id> retention_curve=100,82,74,... biggest_drop_s=1 views=...
bash hookcheck.sh calib report                    # which rules matched real drops; under 10 videos it only lists numbers
bash hookcheck.sh bench-add <video> --id <id> --label-zh .. --label-en ..   # add a reference video to compare the first 3 s against
```

## Privacy

Everything runs locally: Apple Vision for text and faces, ffmpeg for loudness, OpenCV for motion, mlx-whisper for speech when you turn it on. The video, frames and transcript stay on the machine. Network is used only to install packages, to download a public link you give it, and to download the whisper model once.

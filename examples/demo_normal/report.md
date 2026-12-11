# 开头 6 秒实测：demo_normal.mp4

结论：**先改再发**（规则分 100/100，未校准）

顺序是对的，0 秒讲问题，2.0 秒给步骤，4.5 秒给结果，但 0 到 2.0 秒的开头字幕左右两头都被裁掉，看到的是「ly laptop took 9 minutes to boo」，发之前先把它改成两行放进画面里。

## 实测检查

- 平台界面遮挡：0 处

## 可能划走的点

| 时间 | 风险 | 量到的 | 为什么会划走 | 怎么剪 |
|---|---|---|---|---|
| 0-1s | 中 | 深蓝底，白字黑边的开头字幕，33.6pt，看到的是「ly laptop took 9 minutes to boo」，字框从 x 0 一直到 x 1077（画面宽 1080），「My」的 M 和「boot」的 t 都出了画面。一个米色圆点往右滑（平移 124px，变化 2.57%），左下角一条白色进度条开始变长。 声音：0.0 秒就有声，是一段有规律起伏的声音，整条 -22.2 LUFS，没转写，听不出有没有人声。 | 这一秒画面里只有一个圆点，开头字幕是唯一的留人理由，可它首尾被裁在 x 0 和 x 1077，在 TikTok 和 Shorts 上还有 22% 落在官方安全区外。 | 0.0 到 2.0 秒把字幕拆成两行，「My laptop took」和「9 minutes to boot」，居中，字号保持 33.6pt 左右，两行都收在 x 134 到 952 之内，也就是 4.5 秒「Boot time」那张卡已经用的宽度。 |
| 1-2s | 中 | 还是那条被裁的字幕「ly laptop took 9 minutes to boo」，33.6pt。圆点继续往右滑（1.0 秒平移 93px，1.5 秒平移 89px），1.5 秒那半秒变化 99.48%，接 2.0 秒切到橙色。 声音：同样的起伏声音，整条 -22.2 LUFS，没转写。 | 看的人还在读这句开头，画面里没有电脑，只有一个平移 93px 的圆点，被裁掉的「ly」和「boo」就是这 2.0 秒里全部的信息。 | 跟第 0 秒同一处改法，两行字幕一直放到 2.0 秒。可以把「9 minutes」单独放大一点，切走之前先被看到。 |
| 2-3s | 中 | 2.0 秒切到橙色底，字幕「Step 1: turn off 14 startup apps」，31.4pt，字框也是从 x 0 到 x 1077，S 和最后的 s 被削掉一半，识别出来是「step 1: turn off 14 startup app：」。圆点和进度条继续动（变化 2.55%，平移 111px）。 声音：同样的起伏声音，没有断，整条 -22.2 LUFS，没转写。 | 步骤字幕 2.0 秒一出来就首尾被裁，在 TikTok 和 Shorts 上有 22% 落在官方安全区外，和开头是同一个宽度问题。 | 2.0 到 4.5 秒拆成两行居中，「Step 1:」和「turn off 14 startup apps」，收在 x 134 到 952 之内。 |
| 3-4s | 低 | 还是「Step 1: turn off 14 startup apps」，3.0 秒量到 32.1pt，两头依然被裁。圆点往右滑（3.0 秒平移 123px，3.5 秒平移 98px），进度条变长。 声音：同样的起伏声音，整条 -22.2 LUFS，没转写。 | 2.0 秒已经读过这句步骤，它一共停 2.5 秒，每半秒还有 2.54% 的画面变化，这一秒不需要再加新东西。 |  |
| 4-5s | 低 | 4.0 秒还是步骤字幕，这半秒变化 97.14%，接 4.5 秒切到绿色底和结果卡「Boot time: 9:12 to 0:48」，24.2pt，字框 x 134 到 952，没有碰到任何安全区边线。 声音：同样的起伏声音，整条 -22.2 LUFS，没转写。 | 4.5 秒这一刀把整条片子最有力的一句「Boot time: 9:12 to 0:48」及时送上来，正好回答开头的 9 分钟。 |  |
| 5-6s | 低 | 绿色底，结果卡「Boot time: 9:12 to 0:48」，24.2pt，居中，没有被裁。圆点往右滑（5.0 秒平移 114px，5.5 秒平移 120px）。 声音：同样的起伏声音，整条 -22.2 LUFS，没转写。 | 结果「9:12 to 0:48」从 4.5 秒放到 7.0 秒，一共 2.5 秒，24.2pt 的 7 个词足够读完。 |  |

## 三种重剪法

A. **结果先放**　开场镜头：把 4.5 秒的绿色结果卡「Boot time: 9:12 to 0:48」挪到 0 秒，放 1.5 秒左右，再接 2.0 秒的橙色步骤镜头。　字卡：开机 9 分钟变 48 秒　依据：结果就是留下来的理由，先给结果，后面的步骤就成了大家在等的答案。
B. **屏幕提问**　开场镜头：保留 0 秒的深蓝镜头和移动的圆点，只把字幕换成一句问题，两行居中，收在 x 134 到 952 之内。　字卡：电脑开机要 9 分钟？　依据：电脑开机慢的人会对号入座，答案 2.0 秒就出来，等得起。
C. **数字开场**　开场镜头：用 2.0 秒的橙色步骤镜头开场，字幕分两行居中，把「14」放大。　字卡：14 个开机自启拖慢了我的电脑　依据：第一帧就给一个具体数字，看的人马上知道这是一个具体的办法，不是一堆泛泛的技巧。

## 别动这些

- 4.5 秒的结果卡「Boot time: 9:12 to 0:48」，24.2pt，居中，x 134 到 952，完整在画面里，别动它，其他字幕照它的宽度排。
- 节奏，2.0 秒、4.5 秒、7.0 秒各一刀，第一帧就在动，0.0 秒就有声。
- 问题、步骤、结果的顺序（0 秒、2.0 秒、4.5 秒），和片尾去向「Follow for step 2」（28pt）。

---

# Opening audit, 0 to 6 s: demo_normal.mp4

Result: **Fix first** (rule score 100/100, uncalibrated)

The order works (problem at 0 s, step at 2.0 s, result at 4.5 s), but the 0 to 2.0 s hook caption is cut off at both edges and reads "ly laptop took 9 minutes to boo", so fit it on two lines before posting.

## Measured checks

- UI overlap: none

## Where viewers may swipe

| When | Risk | Measured | Why it costs viewers | Edit |
|---|---|---|---|---|
| 0-1s | Medium | Navy background, white outlined hook caption at 33.6 pt that reads "ly laptop took 9 minutes to boo". The text box runs from x 0 to x 1077 in a 1080 px frame, so the M of "My" and the t of "boot" fall off the edges. A cream circle slides right (pan 124 px, 2.57% change) and a thin white progress bar starts at bottom left. Audio: Sound from 0.0 s, a steady pulsing sound, -22.2 LUFS for the whole clip. Not transcribed, so speech is unknown. | With only a circle on screen, the hook caption is the one reason to stay, and its first and last letters are cut off at x 0 and x 1077, with 22% of it outside the TikTok and Shorts official safe zone. | From 0.0 to 2.0 s, split the caption into two centered lines, "My laptop took" and "9 minutes to boot", at about 33.6 pt, kept inside x 134 to 952, the width the 4.5 s "Boot time" card already uses. |
| 1-2s | Medium | Same clipped caption "ly laptop took 9 minutes to boo" at 33.6 pt. The circle keeps sliding right (pan 93 px at 1.0 s, 89 px at 1.5 s), and the 1.5 s half second measures a 99.48% change leading into the 2.0 s cut to orange. Audio: Same pulsing sound, -22.2 LUFS for the whole clip, not transcribed. | Viewers are still reading the hook here, and with no laptop on screen, only a circle moving 93 px, the clipped "ly" and "boo" are the whole message for 2.0 s. | Same edit as second 0, keep the two-line caption up until 2.0 s. Optionally set "9 minutes" a little larger so it lands before the cut. |
| 2-3s | Medium | Cut at 2.0 s to orange. Caption "Step 1: turn off 14 startup apps" at 31.4 pt, also spanning x 0 to x 1077, so the S and the final s are shaved at the edges (OCR reads "step 1: turn off 14 startup app："). Circle and progress bar keep moving (2.55% change, pan 111 px). Audio: Same pulsing sound with no gap, -22.2 LUFS for the whole clip, not transcribed. | The step caption arrives at 2.0 s with its first and last letters clipped and 22% of it outside the TikTok and Shorts official safe zone, the same width problem as the hook. | From 2.0 to 4.5 s, split into two centered lines, "Step 1:" and "turn off 14 startup apps", kept inside x 134 to 952. |
| 3-4s | Low | Still "Step 1: turn off 14 startup apps", 32.1 pt at 3.0 s, edges still clipped. The circle slides right (pan 123 px at 3.0 s, 98 px at 3.5 s) and the progress bar grows. Audio: Same pulsing sound, -22.2 LUFS for the whole clip, not transcribed. | The step line was already read at 2.0 s, it stays up for 2.5 s in total, and the picture still changes 2.54% every half second, so this second needs nothing new. |  |
| 4-5s | Low | At 4.0 s the step caption is still up, and the half second measures a 97.14% change into the 4.5 s cut to green with the result card "Boot time: 9:12 to 0:48" at 24.2 pt, text box x 134 to 952, with no safe-zone hits. Audio: Same pulsing sound, -22.2 LUFS for the whole clip, not transcribed. | The 4.5 s cut delivers the strongest line in the clip, "Boot time: 9:12 to 0:48", right on time as the answer to the 9 minutes in the hook. |  |
| 5-6s | Low | Green background, result card "Boot time: 9:12 to 0:48" at 24.2 pt, centered and fully on screen. The circle slides right (pan 114 px at 5.0 s, 120 px at 5.5 s). Audio: Same pulsing sound, -22.2 LUFS for the whole clip, not transcribed. | The result "9:12 to 0:48" stays up from 4.5 to 7.0 s, 2.5 s in total, enough to read 7 words at 24.2 pt. |  |

## Three re-cut recipes

A. **Payoff first**  Opening frame: Move the 4.5 s green result card "Boot time: 9:12 to 0:48" to 0 s for about 1.5 s, then cut to the 2.0 s orange step shot.  Caption card: 9 minutes to 48 seconds  Why it holds: The result is the reason to stay, so showing it first turns the step into the answer viewers are waiting for.
B. **Question on screen**  Opening frame: Keep the 0 s navy shot with the moving circle and only swap the caption for a question, two centered lines inside x 134 to 952.  Caption card: Laptop takes 9 minutes to boot?  Why it holds: Anyone with a slow laptop sees themselves in it, and the answer arrives at 2.0 s, a short wait.
C. **Number up front**  Opening frame: Open on the 2.0 s orange step shot with a two-line centered caption and a larger "14".  Caption card: 14 startup apps were slowing my boot  Why it holds: A concrete count in the first frame tells viewers this is one specific fix, not a vague list of tips.

## Leave as is

- The 4.5 s result card "Boot time: 9:12 to 0:48" (24.2 pt, centered, x 134 to 952) is fully on screen. Leave it as is and size the other captions to its width.
- The pacing, cuts at 2.0, 4.5 and 7.0 s, motion from the first frame and sound from 0.0 s.
- The problem, step, result order (0 s, 2.0 s, 4.5 s) and the end card "Follow for step 2" (28 pt).
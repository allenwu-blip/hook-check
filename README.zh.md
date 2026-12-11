# hook-check 竖屏短视频开头 6 秒实测

发片之前，量一下前 6 秒。全在你自己的 Mac 上跑，视频不出这台电脑。

[English](README.md)

[![演示片报告的上半页：结论、实测检查、时间轴](examples/preview_zh.jpg)](examples/demo_bottom/report_zh.png)

这是报告的上半页。[看整页](examples/demo_bottom/report_zh.png)，下面还有可能划走的点和三种重剪法。

hook-check 是给 AI 用的 skill（Claude Code、Codex 这类读 `SKILL.md` 的 AI），加上它调用的命令行工具。工具负责量，你的 AI 看一张拼图写判断，lint 拦住空话，最后工具画出中英两份一页报告。

## 量什么

0 到 6 秒每半秒量一次，片尾 6 秒也看：

| 检查 | 怎么量 |
|---|---|
| 平台界面遮挡 | 屏幕上的字和人脸会不会被 TikTok、Reels、Shorts、抖音的界面盖住（描述、用户名、右侧按钮、顶栏），画在手机样机上。也对照 TikTok、Meta、Google 官方公布的安全区。每块区都标明是实测还是估的。 |
| 手机上读不读得清 | 字高换算成 390 宽手机上的 pt：18 pt 以上一眼能读，13 pt 以下读不出。对比度照 WCAG 算。数第 1 帧有几行读不出的小字。 |
| 画面变化和剪切 | 每半秒有多大比例的像素变了（OpenCV），哪里剪切，哪里定住。 |
| 声音 | EBU R128 响度（ffmpeg）、静音段、像按键的短促声。打开转写时用 mlx-whisper 转人声。 |
| 片尾 | 最后一次变化以后又拖了几秒，最后 6 秒有没有告诉人去哪。 |
| 和你的对照片比 | 第一个动作在第几帧、第一句字幕几个词、第一次剪切、前 3 秒变了几次，和你加进来的对照片比。 |
| 真实留存 | 发出去以后记下留存曲线，`calib report` 看哪条规则踩中了真掉人的那几秒。 |

然后你的 AI 写判断，lint 逐条查：

- 结论：可以发、先改再发、重剪开头，加一句剪辑能照着改的话
- 每个中、高风险的秒：量到了什么，为什么会划走，具体怎么剪
- 三种不同类型的重剪法，尽量用片子里已有的镜头
- 别动哪些，开头招的是谁，和要发的号对不对得上

还能在开拍前查脚本（`script`），改完一版和上一版比（`compare`）。

## 安装

只支持 macOS。要 ffmpeg、Xcode 命令行工具（编译 `swiftc` 用）和 Python 3.10 以上。

```bash
brew install ffmpeg
xcode-select --install            # 没有 swiftc 时装
git clone https://github.com/allenwu-blip/hook-check
cd hook-check
bash install.sh                   # 建 .venv，从 src/visionbatch.swift 编出 bin/visionbatch
bash install.sh --asr             # 可选：人声转写，只支持 Apple 芯片
```

用 Claude Code 的话，克隆到 `~/.claude/skills/hook-check`，在那里跑 `install.sh`。然后跟 AI 说：「发 TikTok 之前帮我查一下 ./video.mp4 的前 6 秒。」

在 macOS 27、Apple 芯片上测过（Python 3.15、OpenCV 5.1、NumPy 2.5、Pillow 13、ffmpeg 9）。更老的 macOS 和 Intel Mac 没测。转写（`--asr`）要 Apple 芯片。Windows 和 Linux 用不了，认字和人脸靠的是 Apple Vision。

## 自己跑

```bash
bash hookcheck.sh scan video.mp4 --platforms tiktok,reels,shorts   # 也可以给 YouTube、TikTok 公开链接
# 读 hookcheck/video/judge.md，看 sheet_phone.jpg，写 judgment.json
bash hookcheck.sh render hookcheck/video                            # 打 LINT_OK 才出 report_zh.png、report_en.png、report.md
```

| 命令 | 干什么 |
|---|---|
| `scan <文件或链接>` | 测量。公开链接先用 yt-dlp 下到本机，要登录的链接请先存成文件。 |
| `render <目录>` | 查 judgment.json，出报告图。 |
| `script 脚本.txt` | 还没拍，只查脚本。 |
| `compare <旧目录> <新目录>` | 两版对比，出 compare.md。 |
| `calib add-run / add-real / report` | 记下发出去的片子和真实留存，看哪条规则准。 |
| `bench-add 视频.mp4 --id ...` | 加一条对照片，用来比前 3 秒。 |

你的号写在 `accounts.json`（格式看 `accounts.example.json`）。

## 给 AI 看

完整规矩在 `SKILL.md`。简单说：

- 什么时候用：9:16 的片子要发了；剪了新一版要比；只有脚本还没拍；发完要记真实留存。
- 什么时候别用：横屏长视频的中段；有人要你预测播放量或留存百分比；要登录才能看的链接；Windows 或 Linux。
- 怎么做：`scan`，读一遍 judge.md、看一次拼图，照草稿写 judgment.json，`render` 到 `LINT_OK`，回话只说结论那句、最要紧的一两处改法（带秒数）、报告路径。
- 好的样子：「字幕『Step 1: turn off 14 startup apps』在 y 1725 到 1778，TikTok、Reels、Shorts 底部的用户名和描述会盖住（估的区），也在三家官方安全区外。改法：挪到 y 1248 以上。」不合格的：「开头不够吸引人。」
- 最可能怎么失败：说空话，照抄 OCR 错字，把估的区说成确定，编数字，要片子里没有的镜头，拼图看太多次。
- 做完怎么验：打 `LINT_OK`；写的每个数在 judge.md 里找得到；每个中、高风险的秒都有改法；结论和逐秒等级对得上；英文字卡 10 个词以内。

## 示例

`examples/` 里是我们自己做的一条演示片（没有人，不是真实账号）跑的两份结果：

- `demo_normal.mp4` 对应 `demo_normal/`：字幕在画面中间。第一句字幕我们做宽了，两边出了画，读出来是「ly laptop took 9 minutes to boo」。AI 从测量数和拼图里发现了。
- `demo_bottom.mp4` 对应 `demo_bottom/`：同一条片，字幕放在下面，会被平台界面盖住。
- `script.txt` 对应 `script/script_check.md`：还没拍，只查脚本。

每个视频目录里有报告图、`report.md`、`judge.md`、拼图，还有新开的 AI 会话写的 `judgment.json`。

## 不做什么

- 只读画面和声音，不预测播放量和留存。
- 规则分没校准，只用来排先后。记满 10 条左右的真实留存才有意义。
- 自然帖的界面区：抖音实测；TikTok 顶栏和右列实测，底部估的；Reels、Shorts 估的。平台只公布了广告的安全区。
- 只看前 6 秒和最后 6 秒。
- AI 读的 `judge.md` 是中文写的，报告图有中英两份。

## 相关开源项目

| 项目 | 做什么 | 和 hook-check 的区别 |
|---|---|---|
| [lytoos7/shortform-preflight](https://github.com/lytoos7/shortform-preflight) | 上传前的检查套件：按边缘对比度查安全区，查 SRT 字幕文件，查静音和响度，查循环接缝，打 100 分制总分 | 我们用 OCR 读烧进画面的字，换算成手机上的 pt；每半秒一格的时间轴；AI 写判断和重剪法；用真实留存校准 |
| [hongfamonvAI/hook-lab](https://github.com/hongfamonvAI/hook-lab) | Claude skill，拆别人爆款的开头和脚本 | 我们量的是你自己这一版，逐帧量 |
| [guimatheus92/mcp-video-analyzer](https://github.com/guimatheus92/mcp-video-analyzer) | MCP，把视频拆成帧和转写给 AI 看 | 通用的看视频工具，没有开头规则和平台区 |
| [eiaimulyo-pixel/shorts-safe-zone](https://github.com/eiaimulyo-pixel/shorts-safe-zone) | 用 OCR 查字有没有压进 Shorts 界面 | 只管 Shorts。我们用了它的 Shorts 界面区数值，在 NOTICE 里署名 |

## 许可

MIT，见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。

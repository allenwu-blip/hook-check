# 看图稿：demo_normal.mp4

看 `sheet_phone.jpg` 一次（0 到 7.5 秒每 0.5 秒一帧，信息流里一格的大小，绿框是 18pt 以上的字，黄框 13 到 18pt，蓝框人脸），再对着下面的数，把 `judgment.draft.json` 另存成 `judgment.json` 改好，然后跑 `hookcheck.sh render <这个目录>`。

## 量到的

- 时长 12.0s，1080x1920，30.0fps；画面占屏 100%；首帧亮度 45.2
- 剪切：2.00s, 4.50s, 7.00s；第一次新东西 0.5s
- 声音：第一次出声 0.0s，断声 []，整条 -22.2 LUFS，真峰值 -14.5 dBFS
- 转写：没跑（--asr off，或者不是 Apple 芯片 Mac）。听到什么只能靠响度，别编台词。
- 每 0.5 秒：
  - 0.0s 大变化 变化 2.57% 平移 124px｜大字「y laptop took 9 minutes to bo」
  - 0.5s 大变化 变化 2.57% 平移 91px｜大字「y laptop took 9 minutes to bo」
  - 1.0s 大变化 变化 2.57% 平移 93px｜大字「y laptop took 9 minutes to bo」
  - 1.5s 大变化 变化 99.48% 平移 89px｜大字「y laptop took 9 minutes to bo」
  - 2.0s 剪切 变化 2.55% 平移 111px｜大字「step 1: turn off 14 startup app：」
  - 2.5s 大变化 变化 2.54% 平移 116px｜大字「step 1: turn off 14 startup app：」
  - 3.0s 大变化 变化 2.54% 平移 123px｜大字「step 1: turn off 14 startup apps」
  - 3.5s 大变化 变化 2.54% 平移 98px｜大字「step 1: turn off 14 startup app：」
  - 4.0s 大变化 变化 97.14% 平移 112px｜大字「step 1: turn off 14 startup apps」
  - 4.5s 剪切 变化 2.56% 平移 126px｜大字「Boot time: 9:12 to 0:48」
  - 5.0s 大变化 变化 2.55% 平移 114px｜大字「Boot time: 9:12 to 0:48」
  - 5.5s 大变化 变化 2.55% 平移 120px｜大字「Boot time: 9:12 to 0:48」
  - 6.0s 大变化 变化 2.56% 平移 107px｜大字「Boot time: 9:12 to 0:48」
  - 6.5s 大变化 变化 97.83% 平移 122px｜大字「Boot time: 9:12 to 0:48」
  - 7.0s 剪切 变化 2.57% 平移 124px｜大字「Follow for Step 2」
  - 7.5s 大变化 变化 2.55% 平移 107px｜大字「Follow for Step 2」
- 大字段：0.0-2.0s「y laptop took 9 minutes to bo」；2.0-4.5s「step 1: turn off 14 startup app：」；4.5-7.0s「Boot time: 9:12 to 0:48」；7.0-8.0s「Follow for Step 2」
- 片尾：全长 12.0s，最后一次大变化 11.0s，最后一次换字 7.0s，拖 1.0s；去向字：11.0s「Follow for Step 2」；11.5s「Follow for Step 2」；11.9s「Follow for step 2」
- 6 秒以后最长一段没有大变化：9.0 到 11.0 秒，2.0 秒
  - 片尾大字：6.0s「Boot time: 9:12 to 0:48」 / 7.5s「Follow for Step 2」 / 9.0s「Follow for Step 2」 / 10.5s「Follow for step 2」 / 11.9s「Follow for step 2」
- 前 3 秒的专业词（粗筛）：没有
- 没给 --account：fit 写「没判」，level 用 unknown。

## 规则判的风险（逐秒）

- 0s low：无
- 1s low：无
- 2s low：无
- 3s low：无
- 4s low：无
- 5s low：无

## 检查清单（不进逐秒风险）


## 写的时候照这几条

- 每秒的原因要落到第几秒、哪个元素、量到的数或画面里看得到的东西。不准写「不够吸引人」这类空话，lint 会拦。
- 画面描述照拼图写：主体是什么、在干什么、字说了什么。看不清的别猜，写「看不清」。
- 规则等级可以改，改了写 override_zh 说为什么（比如字幕跟着唱，读字速度不算）。
- 三种重剪法用不同类型（结果先放、动作切入、数字开场、前后对照、屏幕提问、反常识），每个写第 1 秒画面、第一句屏幕字，有人声再写说什么。只用这条片子里已有的素材和事实，不编数字。
- 中英两份都写（en 字段给英文平台），屏幕字英文 10 个词以内。
- audience：这个开头招的是谁，level 用 wide（大多数刷到的人）、medium、narrow（只有一小群人），写一句为什么。
- fit：开头和要发的号、平台对不对得上，level 用 good、partial、poor（没给号就 unknown），写一句为什么。
- keep：该保留的 1 到 3 条，改的人别把好的一起改掉。
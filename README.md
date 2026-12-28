# Lecture Atlas · 课堂地图

**把英文录播和课件做成一份可以离线学、对着原文查、遮住答案练的双语讲义。**

[English](README.en.md)　·　[下载交互示例](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html)　·　[安装技能](#安装技能)　·　[使用指南](docs/usage.md)　·　[反馈建议](https://github.com/CC0602-nb/lecture-atlas/issues/new/choose)

[![加权平均示例。依次查看课堂原图、英中对照与可折叠的自测题](docs/preview.png)](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html)

Lecture Atlas 是一个 Codex 技能，调用名为 `$course-review`。它面向第一次学这门课的人。你可以从老师的例子开始，卡住时找到需要的基础知识，做错题时直接跳回讲义里讲这一步的地方。

## 用一道题试试

甲组平均用时 10 秒，乙组平均用时 20 秒。合在一起，平均用时是 15 秒吗？

<details>
<summary>先想想还缺什么信息，再展开推导</summary>

如果要算每次测量的平均用时，就得先问两组各测了几次。甲组测了 2 次，乙组测了 6 次。两组总共用时 2 × 10 + 6 × 20 = 140 秒，平均每次 140 ÷ 8 = **17.5 秒**。乙组提供了四分之三的记录，所以结果更接近 20 秒。

15 秒也有意义。把两组各当成一票，算出来的就是 15 秒。现在只改一个条件，让乙组也测两次。两种算法的结果还会有差别吗？

</details>

[下载单文件示例](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html)，用浏览器打开即可。点「只看原图」重做推导，再点「隐藏重点」检查普通行是否还在。到练习处用「查看讲义」找依据，最后点「核对答案」。这份虚构示例无需账号、模型或 Python，不包含真实录音。

## 一讲课如何变成讲义

| 你可能遇到的困难 | 讲义怎么处理 |
| --- | --- |
| 第一次听就卡在老师省略的一步 | 以问题组织章节，在概念第一次出现时补上必要基础，沿着同一个例子走到结论。 |
| 老师画了图，课件里找不到 | 把投屏、板书、录像时间和本地文件页码放在一起，单独标明课堂独有内容。 |
| 想核对老师的原话 | 课堂转述、原声和译文互相对应。没有证据的地方标出缺口，辅助分析单独写。 |
| 需要用英文考试 | 逐项保留课件原文和中文，包括图表、条件和普通行。红色标课堂重点，金色标有往年题依据的内容，紫色下划线提示原词练习。 |
| 看懂了，换道题又不会 | 题面先展示，答案逐题折叠。在原题、相关知识点和出处之间双向跳转。 |
| 全科材料太多 | 逐讲核对完再写全科总纲，打开就能看到考试说明、建议顺序和重点对应的讲次。 |

## 安装技能

**已有 Codex**　下载 [course-review.zip](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/course-review.zip)，将其中的 `course-review` 文件夹放入 `~/.codex/skills/`。如果你设置了 `CODEX_HOME`，使用它下面的 `skills` 目录。确认最终路径为 `skills/course-review/SKILL.md`。已有同名技能时先备份并比较两个版本。

**从源码安装**　需要 Git 和 Python 3.11+。也可以[下载源码 ZIP](https://github.com/CC0602-nb/lecture-atlas/archive/refs/heads/main.zip)，解压后从第三行开始。

```sh
git clone https://github.com/CC0602-nb/lecture-atlas.git
cd lecture-atlas
python tools/install.py --dry-run
python tools/install.py
```

预览命令显示安装位置。安装器只复制技能文件，遇到同名目录会停止。若命令行找不到 `python`，可根据环境改用 `python3` 或 `py -3`。

打开新的 Codex 会话。把下面的课程名和路径换成自己的，就可以试第一讲。

> $course-review 我第一次学统计学。请用“我的课程/第一讲”里的 PDF 和录播，做一份离线双语讲义，放到“我的课程/复习”。先用老师的例子讲清为什么这样算，再放原图和逐项英中对照。保留课堂原题，答案默认收起。告诉我哪些地方缺少依据。

只有 PDF 时，可以补充一句「没有录播，请标明哪些内容只来自讲义」。有往年题时，可以要求「把原题和译文放到相关知识点旁边，并标明来源」。

## 只想自己生成网页

在源码目录里运行下面的命令，用浏览器打开 `out/demo.html`。本例只用 Python 标准库。可以复制[示例笔记](examples/weighted-mean/notes.json)和同目录的两张图，按[字段说明](docs/usage.md)换成自己的内容。

```sh
python skills/course-review/scripts/build_review.py examples/weighted-mean/notes.json --output out/demo.html
```

## 先了解几个边界

- **录播处理**　技能指导助手核对材料、讲解和编排。网页构建器读取已核对的结构化笔记。录音转写、OCR 与浏览器验证需要各自的[可选工具](skills/course-review/references/local-environment.md)。请使用有权处理的资料。
- **考试信息**　老师的明确说明、往年题和自拟练习分别注明。颜色用于提示依据，无法预测今年的考题。
- **离线和隐私**　内嵌图片、短音频和自测可离线使用。链接到本地 PDF 仍需保留原文件。只把获准使用的材料交给助手。真实课件、录播、凭据和生成的讲义请放在仓库外。

## 参与改进

如果一段讲解帮你理解了课堂上跳过的那一步，欢迎给项目点个 Star。碰到「原文漏了一行」或「答案没收起」时，请用虚构材料[报告问题](https://github.com/CC0602-nb/lecture-atlas/issues/new/choose)。

[贡献指南](CONTRIBUTING.md) · [教学标准](skills/course-review/references/teaching-standard.md) · [完整工作流](skills/course-review/references/execution-workflow.md) · [MIT 许可证](LICENSE)

在仓库根目录运行 `python -m unittest discover -s tests -v` 即可验证。许可覆盖本仓库代码、文档和原创示例，课程材料、模型和其他依赖各自遵循原有条款。

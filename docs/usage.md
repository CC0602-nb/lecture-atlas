# 从材料到可验证的讲义

将运行记录和学习资料保存在仓库外的个人目录。下面用仓库里的原创练习演示单讲构建。完整的多讲工作流程见[执行说明](../skills/course-review/references/execution-workflow.md)。

## 1. 在没有录像时试运行

在项目根目录打开终端。

```sh
python skills/course-review/scripts/build_review.py examples/weighted-mean/notes.json --output out/demo.html
```

使用浏览器打开 `out/demo.html`。构建器会读取相对笔记文件定位的示例图，把图片、样式和页面交互写入一个 HTML 文件。外部原件链接仍需要原文件。调整位置或跨盘符输出前检查相对链接。镜像与主文件没有共同相对路径时，生成的外部链接可能带有本机绝对路径。

## 2. 阅读示例数据

[notes.json](../examples/weighted-mean/notes.json) 里有一个主题和两个教学页。可先将示例目录复制到个人工作目录，再修改内容。

| 字段 | 用法 |
| --- | --- |
| `sections[].heading` 和 `body` | 用一个学生关心的问题串起相邻页。 |
| `teaching_pages[].bridge` | 解释马上要用到的前置知识，能从原讲解理解时省略。 |
| `teacher` | 转述课堂推理。用 `{"text": "讲解", "rows": [2]}` 指向本页第二条对照。 |
| `source_note`、`time`、`source_path`、`source_page` | 标明材料来源和原录像时间。可选的本地 PDF 路径与文件顺序页用于跳转。 |
| `figures` 和 `clips` | 图片包含路径和说明，音频包含标题、路径、原录像起止秒数和中文译文。请提供已经剪出的短片段。 |
| `lines` | 每项是原文与中文组成的数组，完整保留未标色内容和逐次变化的表格。 |
| `focus`、`past_focus` 和 `blank_focus` | 只标注已写入的短语，分别代表课堂重点、往年依据和原词练习。两种语言分别填写。 |
| `clarification` | 用具体问题和推理段落讲清难点。 |
| `questions` | 题面、翻译、选项、出处、答案、依据和双向回链。页级题目的 `rows` 从 1 开始。 |

## 3. 做离线检查

Python 测试仅使用标准库。

```sh
python -m unittest discover -s tests -v
```

浏览器测试需要 Node.js、Playwright 与可用的浏览器。以下示例在项目根目录运行，假设已在根目录安装 Playwright 且系统装有 Edge。只使用自己维护的可信配置文件。

```sh
node -e "require('fs').writeFileSync('out/check.json', JSON.stringify({browser_channel:'msedge'}))"
node skills/course-review/scripts/validate_review.cjs out/check.json out/demo.html mean out/validation
```

查看 `out/validation/validation.json` 和三张截图。检查标题和英文术语有没有被挤出屏幕，逐条查看未标色内容、回链位置和答案折叠状态。音频元数据可以核对时长，播放测试可以核对可用性，内容和翻译还需回听。测试结果和截图可能包含本机路径或课程内容，不要把它们提交到公共仓库。

## 4. 处理真实课程

按[教学标准](../skills/course-review/references/teaching-standard.md)和[证据与交付说明](../skills/course-review/references/evidence-and-delivery.md)核对讲次、时间轴和画面。完整读取课堂材料后再确定重点。若只有讲义，保留讲义依据并标明没有录播，不能将推测写成教师原话或确定考题。全科总纲在各讲核对完成后编写，保留最近的考试说明与不确定项。

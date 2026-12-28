# 参与课堂地图 · Contributing to Lecture Atlas

[报告问题 · Report a bug](https://github.com/CC0602-nb/lecture-atlas/issues/new?template=bug_report.yml) · [建议功能 · Suggest a feature](https://github.com/CC0602-nb/lecture-atlas/issues/new?template=feature_request.yml)

欢迎用中文或英文反馈。即使不会编程，指出「哪一步看不懂」也很有用。比如，读完例题后，你能否说出为什么要除以 8？

Chinese and English are both welcome. A useful contribution can be as small as pointing out where the explanation lost you. In the demo, could you explain why we divide by eight?

## 先保护隐私 · Protect your privacy

公开反馈请用[虚构示例](examples/weighted-mean/notes.json)复现。真实讲义的 HTML 可能内嵌图片、声音和本机路径。请勿上传真实课件、录音、讲义、个人信息、登录凭据、带签名的链接或完整日志。

Use the [fictional example](examples/weighted-mean/notes.json) for public reports. Generated HTML can embed media and local paths. Keep real slides, recordings, study guides, personal information, credentials, signed links and full logs private.

## 复现问题 · Reproduce the issue

在仓库根目录使用 Python 3.11 或更新版本运行示例。如果系统使用 `python3`，请替换下方的 `python`。

From the repository root, use Python 3.11 or newer. Substitute `python3` if needed.

```sh
python skills/course-review/scripts/build_review.py examples/weighted-mean/notes.json --output out/demo.html
```

打开 `out/demo.html`，试着关闭标色、查看原图并从练习跳回讲解。记录操作、预期结果和实际结果。如果示例没有这个问题，可以用几行虚构数据说明触发条件。

Open `out/demo.html`. Try turning off highlights, viewing the source images and following a question back to its explanation. Share the steps, expected result and actual result. If the demo works, describe the smallest fictional input that triggers the issue.

## 提交修改 · Open a pull request

1. 从自己的分支提交一项改进，说明它解决了什么学习问题。涉及讲解时，请对照[教学标准](skills/course-review/references/teaching-standard.md)。

   Focus each change on one learning problem. Check the [teaching standard](skills/course-review/references/teaching-standard.md) for changes to explanations.
2. 修复程序问题时，尽量加一个使用虚构输入的回归测试。界面改动请在窄屏和断网环境下试读示例。

   Add a regression test with fictional input when practical. For UI changes, check the demo offline and at a narrow screen width.
3. 运行以下检查。提交前查看暂存的文件，在合并请求中写明哪些检查已通过、哪些尚未验证。

   Run these checks. Review the staged files and include both the results and any untested steps in your pull request.

```sh
python -m unittest discover -s tests -v
git diff --cached --stat
git diff --cached --check
```

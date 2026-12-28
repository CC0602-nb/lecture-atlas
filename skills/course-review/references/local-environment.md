# 环境与可选依赖

先选当前任务需要的能力。使用已安装的运行环境和用户允许的本地路径。将所有任务数据放在仓库以外的私有工作目录。

| 工作 | 需要什么 |
| --- | --- |
| 阅读和执行教学规则 | 支持 SKILL.md 的助手。按实际可用工具核对原件。 |
| 将已核对的 JSON 构建成单页讲义 | Python 3.11 或更新版本，只用标准库。 |
| 索引课件 | PPTX、DOCX 可直接用 Python。PDF 安装 pypdf 或 PyMuPDF 之一。图表、公式和动画仍要看原图。 |
| 提取授权的本地 MP4 样本、音轨和候选帧 | Python 包 av 和 numpy。要求所选媒体有视频和音频。 |
| 本地转写 | av、numpy、sherpa-onnx 和本地 SenseVoice 模型。重点窗口使用 faster-whisper 时还需相应依赖及本地模型。 |
| Windows 文字识别 | Windows PowerShell、系统 OCR 和对应语言包。其他平台可用当地环境支持的 OCR。 |
| 浏览器与离线验证 | Node.js、Playwright 和已安装的 Edge。可用本机配置更换浏览器通道。浏览器自动化必须受用户授权及工具规则允许。 |

## 最小检查

在技能目录内运行。将下方变量指向本机的任务目录，路径不需要写进技能。

```powershell
$taskRoot = Join-Path $HOME 'course-work'
python -X utf8 scripts/probe_environment.py --work-dir "$taskRoot"
```

脚本列出当前解释器、可见模块、磁盘余量及工具位置。模型目录用 `--models-dir` 指定，转写时通过 `--sense-model` 和 `--whisper-model` 显式传入。模型、浏览器、运行库及音视频解析工具各自遵循其发行条款。仓库不分发模型或自动安装依赖。

## 浏览器与任务隔离

可将 Playwright 安装在独立的本机目录，在可信的私有 `task.json` 中指定 `playwright_module` 的绝对路径与 `browser_channel`。仅使用自己确认过的模块与配置。配置文件、工作目录、浏览器凭据和输出文件全部留在本地。只需阅读文档或处理已提供的离线材料时无需登录平台。

需要课程平台时，每个任务使用单独的窗口及配置目录，由用户自行输入账号信息。仅处理平台允许使用的材料，不复制已有浏览器的登录数据，不改变系统网络设置。课程链接过期时使用正常授权入口重新定位。若平台不允许读取录播，继续使用已有的课件、字幕和笔记，并标明未核实的部分。

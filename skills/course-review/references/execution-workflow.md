# 可接续的完整执行流程

第一次处理一门新课、另一个对话接手、或遇到“窗口最小化”时先读本文件。根据输入材料和权限选用需要的步骤。配套脚本就在当前技能内，不必复制旧聊天代码。

## 1. 输入与工作目录

按 SKILL.md 先询问缺失的网站／应用入口、课程名、讲次范围、资料路径、保存目录及已登录窗口。已有答案直接沿用。不要沿用上一门课的名称、课程 ID、媒体索引或代理端口。

每科独立工作目录，建议结构：

```text
course-work/
  task.json                    课程范围、路径、窗口归属、工具位置
  progress.json                逐讲状态，不含带令牌媒体地址
  private/                     本机私有：浏览器配置、媒体清单
    browser-profile/           保持登录；不打包、不作为清理对象
  lecture-<id>/
    extract/                   audio.wav、时间轴报告、变化帧
    vad/                       初筛与未选中分段
    continuous/                全音轨增强复核，不用 VAD 再筛掉空隙
    key-windows/               双模型重点复核、必要原声
    ocr/                       帧文字
    reviewed-notes.json         AI 真正通读核对后的笔记
    validation/                渲染、链接、图片／音频检查
    reviewed-audit.json         内容复核完成证明
```

`task.json` 的最小配置示意，值须从当前用户与本机探测取得：

```json
{
  "entry_url": "https://school.example/",
  "course_name": "用户指定课程",
  "scope": "用户指定日期或全部已发布录像",
  "source_dirs": [],
  "output_dir": "C:/Example/Study",
  "work_dir": "C:/Example/course-work",
  "browser_channel": "msedge",
  "playwright_module": "已安装的playwright绝对路径",
  "owner_chat": "当前对话标识或唯一任务名"
}
```

`proxy` 仅在已经核实当前任务需要且可用时填写；省略时沿系统网络设置。不能为本技能重写系统代理。`headless` 默认不填写（实际登录用可见浏览器）；只在本地自测或站点确实支持时使用。共享模型路径可放在本机配置，签名媒体地址只在 `private` 中，不能放进交付文档、技能包或公开日志。

## 2. 先探测能力，选择读取路线

先看已有任务状态、当前窗口归属、进程／会话和已提取材料，避免重复开浏览器。用 `probe_environment.py` 检查当前 Python、已有库、可用内存和磁盘。主 Python 缺库不等于本机没有可用环境；查看 `local-environment.md` 并复用已安装音频环境，不先要求用户安装或重下模型。

| 路线 | 适用条件 | 窗口要求 |
| --- | --- | --- |
| 已授权的浏览器结构／媒体读取 | 当前工具允许浏览器自动化，能读取已登录页面和实际媒体交付 | 不依赖桌面截图；最小化本身不是失败证据 |
| 已有本地原录像／提取音轨 | 用户已提供，或本任务已经提取并校验 | 无需浏览器窗口、无需播放声音 |
| 原生窗口截图＋播放声音采集 | 前两种不可用，且当前工具支持并已获相应采集授权 | 可能要恢复可见窗口；音轨还需独立验证 |

优先当前已验证可用的路线。不要在可复用浏览器接口已经存在时，仅因原生桌面工具说“最小化”便要求用户最大化。也不要为了避免一个真实的权限限制改用另一条未获允许的通路；当前工具的浏览器／网络使用边界仍须遵守。

### “最小化”排障的具体顺序

1. 分清是哪个工具报错：原生桌面截图失败，不能推出网页会话、已提取媒体或浏览器接口也失败。
2. 若允许浏览器结构读取，先检查 `state`、`tabs`、`frames`、`media`。画面截图不是提取音轨的前置条件。播放器 paused 也不等于已授权媒体无法提取。
3. 登录仍有效且媒体可读时继续后台提取，不让用户反复展开／最大化。用 20–30 秒真实音轨与清晰教学帧验证结果。
4. 若确实只能读取原生窗口，按当前工具文档尝试恢复本任务窗口（普通还原即可，除非尺寸确实不足），不抢占其他对话窗口。工具不能恢复时只请求一次最小必要协助，说明“当前是桌面截图方式，需要这个窗口可见”。
5. 一两次有目的的尝试仍失败就换已允许的路线，或准确报告缺少的能力；不能循环要求用户最大化。最小化、遮挡、电脑锁屏、电脑休眠、会话退出是不同状态，不能保证它们都不影响运行。

## 3. 浏览器会话：只登录一次，保持所属窗口

若当前有可复用且属于本任务的接口，就继续使用它。只有没有可用接口时，才启动配套 `browser_session.cjs` 或本环境更适合的浏览器工具。它不是附加到任意普通 Edge 的万能连接器，不复制／读取个人浏览器登录数据库；新配置首次使用可能仍需用户自行登录。

```powershell
& $courseNode "$skillRoot/scripts/browser_session.cjs" "$taskRoot/task.json" --check
& $courseNode "$skillRoot/scripts/browser_session.cjs" "$taskRoot/task.json"
```

通过能保持标准输入打开的长运行会话启动；使用 exec_command 时设置 `tty: true`，普通一次性命令的 stdin 可能立即结束、连带关闭浏览器。保留返回的 session ID，用 write_stdin 向它写入逐行 JSON（每条末尾加真实换行）。不要把示例或旧聊天 session ID 原样复用。记录当前会话归属，后续不要结束 worker、关闭窗口或重复启动同一 profile；该 worker 退出会关闭自己创建的浏览器。`private/browser-owner.json` 用来阻止同目录重复启动；有锁先核查 PID 和已知会话，不能删除活锁。确认进程已结束后才清理陈旧锁并重开。

常用命令：

```json
{"action":"state"}
{"action":"tabs"}
{"action":"selectTab","index":0}
{"action":"frames"}
{"action":"links"}
{"action":"scroll","pixels":800}
{"action":"openObservedLink","index":0}
{"action":"click","text":"从当前页面实际读取的完整课程或录像标题"}
{"action":"saveCatalog"}
{"action":"media"}
{"action":"observeMedia","lesson_id":"本讲唯一ID","name":"实际标题"}
```

`navigateObserved` 只接受本会话实际见过的 URL。跨站认证让网站正常跳转，用户名、密码、验证码由用户在学校页自行输入。发生认证内部错误，先回正式入口并检查当前状态，不反复重开 profile，不加 `--no-sandbox`。

课程列表保存后，AI 阅读并建立本次授权范围内的队列：标题、日期、起止时段、课堂类型、实际页面与唯一 ID。列表分页或懒加载时按实际控件／滚动继续读取，并合并每页到队列，不能只取首屏。一天多节、补课和实验课要分开。如果直接跳转录播会回到列表，先回本任务观察过的课程目录，再按真实标题点击，核对当前讲次。

## 4. 获取已登录页面真正交付的媒体

`observeMedia` 暂时监听本页实际成功交付的音视频响应，并记录重定向后的地址及 Content-Range。清单只存本机私有目录，终端仅输出索引、状态、时长和类型。它默认重新加载当前讲次一次；若页面需要开始播放才能交付，按已观察到的播放控件操作后重新观测，不让用户逐节手动开始。

先按小样本比较媒体索引：哪个是清晰屏幕、哪个有老师声音。**每次以实际内容选择索引。** 单个流同时具有清晰 PPT 和老师声音时只读这一流。多流需分别记录音画时间原点，不能混用进度。

受限范围的普通媒体读取以浏览器已经交付的可访问流为准，不推测隐藏地址、不绕过认证／付费／DRM。配套提取器目前适用于 HTTP Range 的 MP4 或本地 MP4，且所选流须同时含音视频。`blob:`、HLS、DRM、纯音轨等不直接适用：先查本次工具允许且已有的相应处理方式，不能把 MP4 脚本硬套进去或宣称任何网站都已支持。

短样本命令：

```powershell
& $coursePy -X utf8 "$skillRoot/scripts/extract_media.py" "$manifest" --media $selectedMedia --start 300 --seconds 30 --frame-interval 5 --output "$lessonRoot/sample" --max-mib 64
```

时间点根据实际课堂选择，不默认开头在讲课。检查 `report.json` 的完整性、音轨 RMS／缺口、实际帧；试听或识别确认老师声音及语言，阅读帧确认课程身份。声学有信号不等于有人讲话。

完整提取使用 `--start 0`、不填 `--seconds`、`--frame-interval 20`，输出独立 `extract` 目录。下载预算按 Content-Range 总字节数／MiB 向上取整再留少量余量；不要照抄 64 MiB 处理两小时课。采用 4 MiB Range 缓冲、有限缓存和顺序解码，只把音轨与变化帧落盘，不保存整部视频。**减少磁盘占用不意味着减少到只读音轨的网络流量**：混合 MP4 的实际传输量可能仍接近全文件。

`--local-source` 可以指向用户原 MP4，配合一个不带网络地址的本地 manifest：`{"name":"实际讲次","activity":"本讲ID","media":[{"index":0,"duration":真实秒数}]}`。原文件放在提取临时目录之外，后续不可清理。

403／过期时在当前已登录讲次重新观测实际交付，再试小范围读取；不要反复使用旧清单，也不要把 `source_url` 当成重定向后的 `url`。身份不一致、403 持续、范围不被支持、时间轴缺口等问题必须处理或明确列为阻塞。刷新清单后不要覆盖其他已完成提取目录；旧失败目录保留报告或另用新的本讲尝试目录。

## 5. 转写、全音轨复核和重点片段

安装好所需依赖和模型后，SenseVoice 和 faster-whisper 可离线使用，默认不上传课堂声音。完整音轨为 16 kHz、单声道、PCM16，并保留原录像时间轴。

```powershell
# 初筛，为“未选中片段在哪”提供确切位置；不是有效知识筛选。
& $coursePy -X utf8 "$skillRoot/scripts/transcribe_audio.py" "$lessonRoot/extract/audio.wav" --output-dir "$lessonRoot/vad" --sense-model "$senseModel" --mode vad --language zh
# 本流程的完整复核：每段 20 秒限幅增强、不用 VAD，十分钟分组并在组边界重叠。
& $coursePy -X utf8 "$skillRoot/scripts/transcribe_audio.py" "$lessonRoot/extract/audio.wav" --output-dir "$lessonRoot/continuous" --sense-model "$senseModel" --mode full --language zh
```

先通读全部连续转写，不只搜关键词。英文术语、数字、作业要求结合图片核对。实验课、低声和长段操作尤其不能把漏检空隙等同静音。中文讲解带英文术语可先用 `zh`；若整讲英语，则按实际语言选择 `en` 或 `auto`，不要沿用旧课程语言。

重点 jobs 为 JSON 数组：

```json
[{"id":"assignment-notice","title":"作业要求原声","start":120,"end":160,"dual":true,"retain":true}]
```

```powershell
& $coursePy -X utf8 "$skillRoot/scripts/transcribe_audio.py" "$lessonRoot/extract/audio.wav" --output-dir "$lessonRoot/key-windows" --sense-model "$senseModel" --whisper-model "$whisperModel" --mode windows --jobs "$lessonRoot/key-jobs.json" --language zh
```

窗口应有上下文，重点句落在 20 秒边界时再平移起点补一遍完整句。两种识别都可能错，不能凭一致就说百分之百确认。增强最多 24 dB 并防削波；保留的 MP3 仍是原音量。生成的 JSON/TXT 是机器识别，只有 AI 逐段核对、写入 reviewed notes 才算内容复核完成。

每个输出目录与原音频哈希、模型和设置绑定；相同输入可接续，改变任务需另用目录。原音轨只需每讲约 220 MB，不并发堆积所有课程；内存紧张时串行跑重模型，一个阶段完成后再运行下一阶段。

## 6. 画面、原课件、课堂边界

Windows OCR：

```powershell
powershell.exe -NoProfile -File "$skillRoot/scripts/ocr_batch.ps1" -InputDirectory "$lessonRoot/extract" -OutputDirectory "$lessonRoot/ocr"
```

OCR 用于索引，逐项查看不同教学页；重要框图箭头、表格、数字、代码和页码须看原 PNG。候选帧减少是画面去重，不是只选择那几分钟教学。课件快速切换或声音提到没捕获的页时，在对应时间小窗口提高采样频率，或按原 PPT/PDF 补页并标明出处。平台源本来黑屏时不能生成假截图，使用之后完整图和声音补证并说明限制。

检索用户提供的 PPT/PDF/作业文件，可用 `index_sources.py --source-dir "原件目录" --output "本任务/source-index.json"`（多个目录重复 --source-dir）。PPTX 按实际演示顺序编号，DOCX 按文本定位；PDF 使用当前环境已有的 pypdf 或 PyMuPDF。音频 Python 缺 PDF 库时改用已安装文档环境，不自动安装。索引不等于视觉复核：用当前可用 PPT／PDF 渲染工具生成必要原页，核对图表和动画，不修改原件。文件顺序页码、老师编辑器中的页码、截图序号分开记录。没有本地原件也继续，保留录像独有页；不要反复催问已说明“老师未上传”的文件。

先从老师上下文确定真实休息、恢复与下课时刻。需要定位疑似漏检时，可在工作目录运行 `gap_manifest.py` 保存内部 JSON。仅在用户明确索要整份清单时加 `--export-locator` 并将生成的 HTML 和 TXT 复制到交付目录。补课和实验课按实际课堂边界处理；课后作业问答仍检查。

## 7. 复习文档与检查

AI 编写 reviewed-notes.json，保留知识、术语、原件位置、录像画面、原声、考试／作业栏、疑点、自测。政治和个人闲谈略去，不靠凑分钟数补内容。通用构建器不会替你理解课，也不会把机器转写自动变成经过核实的结论。

`build_review.py` 接受：`course/date/title/subtitle/summary/priority`，`source_rows` 三列内容位置时间，`sources` 中的 `path/label/scope`，`sections`，`self_check` 与 `limitations`。每节至少含 `id/heading/body`，可加 `terms`、`tables[{headers,rows}]`、`source_note`、`uncertain`、`figures[{path,caption}]`、`clips[{title,start,end,path,processing_note}]`。图片和片段可用相对于笔记 JSON 所在目录的路径，或本机绝对路径。也可提供 `report` 和 `clip_index` 路径，节内用 `frames[{number,caption}]` 与 `clips:[id]` 引用提取索引；`number` 只是帧序号，标题仍必须标真实来源。`coverage` 可含 `body/headers/rows/findings/locator_path`。`related_reviews` 用 `path/label`；`lecture_url` 是无令牌的普通课程页。

将已回听确认的教师考试提示填入对应章节的 `exam_tips` 数组，每条用 `statement` 写提示内容，`seconds` 写老师说这句话时的原录像秒数，`scope` 写画面和上下文能确认的具体所指。生成器在该节用红色和文字标签展示。若所指不清，省略或留空 `scope`，成品会标“所指位置待核”。

主题和授课页内都可使用 `clips`。片段对象除了路径和时间，对外语原声填写 `translation`（该片段的中文译文），可加 `quote`（核准的原语节录），它们显示在同一播放器下。用片段 ID 时把这些字段放在 `clip_index` 对应条目。延续已有课程版式时也检查最终网页是否真的呈现了译文。

给需要解析的那一段 `teacher` 对象加 `clarification`，用 `question` 写读者的具体疑问，用 `body` 段落数组把中间的推理讲清，生成器会在该页课件对照后排出。需要读过表格或公式才能理解时，将同样的内容放在页级 `clarification`，紧跟双语对照。只选合适的一处。已有的字符串格式仍可读取。如何选择难点和讲解方式见[讲义的写法](evidence-and-delivery.md)。

每个主题的 `body` 用课堂例子组织中文讲解。有教学页时逐页填写 `teaching_pages`：每页写 `heading`、`teacher`（讲解段落数组）、`source_note`（原文件名和页码，或录像独有说明）、`time`（录像位置）。有原件时填写 `source_path`。课堂独有页也要保留 `figures[{path,caption}]`、`lines[[英文原文,中文译文]]` 和有课堂依据的双语重点短语 `focus`。把需要对应具体原句的讲解段写成 `{"text":"讲解正文","rows":[2]}`；`rows` 从 1 起数，点击“对照本页课件英文”可跳到指定英中行。lines 覆盖每项可辨原文，包含普通行和重复出现的表格。focus 只负责标注，隐藏标注不改变正文。主题引言与页内讲解各有分工，同一个例子只展开一次。

在 `figures`、`extra_frames` 中可用 `kind: "recording"` 标出录像截图，`kind: "source"` 标出单独从原课件导出的图。按讲解顺序放图，在 `caption` 写明原录像时间和已核实的页码。检查讲义刚打开时，直接滚动即可看到普通投屏和现场演示的每张保留截图。

在对应章节或页内的 `assignment_tips` 中，用 `rule` 写应采取的行动或已确认的扣分条件，`label` 写“作业要求”或“作业扣分提醒”，可用 `detail` 说明适用范围。附可查的 `time` 或 `source`（两者都有就都写）。构建器以醒目的砖红提示呈现，以不同文字标签区分教师考试提示。页内也可填写 `exam_tips`。

```powershell
& $coursePy -X utf8 "$skillRoot/scripts/build_review.py" "$lessonRoot/reviewed-notes.json" --output "$reviewFile" --mirror "$mirrorFile"
& $courseNode "$skillRoot/scripts/validate_review.cjs" "$taskRoot/task.json" "$reviewFile" "实际的章节id" "$lessonRoot/validation" "$mirrorFile"
```

构建后要检查 `validation.json`，并**看 top.png、evidence.png、mobile.png**。检查图片解码、短原声音轨长度及静音播放、链接、目录锚点、窄屏溢出、镜像一致；这些通过仍不代替内容判断。作业未给截止日就写未确认，普通强调不升级为必考。源文件缺失不能造链接。

### 单讲的教学与自测字段

- 用 `teaching_pages[].id` 设置跨版本稳定的锚点。原件顺序页填写 `source_page`，配合 `source_path` 定位。第一次使用前的必要知识放进 `bridge`。独立的难点解析优先放在课件对照后的 `clarification`。
- 先写全 `teacher` 与 `lines`，再分别用 `focus`（课堂重点）、`past_focus`（有往年题依据）、`blank_focus`（适合原词填空的练习）标短语。把对应的原文和译文都列入。对应标色有冲突时检查显示结果并保留文字依据，不能只填重点行。
- 页或主题可用 `questions`。每题含 `source`、`q` 和 `a`，另可给 `id`、`label`、`zh`、`a_zh`、`basis`、`options`（原选项与中文的配对数组）、`figures` 和 `clips`。页内题用从 1 开始的 `rows` 指向相关英中行。外语真题写全双语题面、选项和参考答案。有来源的题目必须交代出处。只把不会直接透露答案的线索放在折叠框外，讲答案的录音和带作答痕迹的图也要按这个原则处理。
- 检查关闭重点后两种语言仍然完整。翻看原图后退出应能继续阅读。检查播放器的时长、译文和实际位置，`controls.untranslatedAudio` 非零时逐条回听补齐或说明缺口。检查单讲脚本提供的功能和整科另外制作的总纲与跳转。

基础构建器的 `self_check` 栏专放整理者补充练习。整理有来源的题单时，沿用该课程已有的题册版式，或按[原题、讲义对应与自测](exam-questions.md)生成题目与讲义两侧的标注。验证成品时，先在答案收起的初态点题号旁的链接，再核对落点的英中内容、题号与回程；基础验证会展开折叠框检查媒体，仅验证文件存在也无法发现跨文件链接落错题或错行。

## 8. 保存进度，验证后清理

进度区分：已列队、样本已核实、已提取、初筛完成、连续复核完成、原件对应完成、文档完成、验证完成、临时音轨已清理。只写实际完成的状态；没有人／AI 通读不能填 content_reviewed。清理后不因 audio.wav 不存在而重新下载已交付课程。

`reviewed-audit.json` 记录具体讲次、课堂时间、读过的连续块／重点窗口、核对的画面／页码、限制、`document_sha256`、提取报告的 `report_sha256`，以及实际完成的五个布尔值：`content_reviewed/gaps_reviewed/key_clips_saved/frames_sources_checked/rendered_pages_inspected`。

```powershell
# 先列出且核对唯一目标；已有用户授权时无须重复询问。
& $coursePy -X utf8 "$skillRoot/scripts/cleanup_review.py" --work-dir "$taskRoot" --report "$lessonRoot/extract/report.json" --audit "$lessonRoot/reviewed-audit.json" --validation "$lessonRoot/validation/validation.json"
# 同样参数再加 --execute，只清理该报告对应、哈希一致的生成音轨。
```

清理器只处理提取目录的 audio.wav，不删除用户原录像、PPT、PDF、模型、浏览器 profile、必要帧／短原声或其他未完成讲次。其他本次样本也要逐个核对明确路径后按已有授权清理，不能递归删除整个工作目录。完成整批后给一个总目录和逐讲链接、遗漏／缺件说明。

## 9. 多对话与无人值守的边界

各科工作目录、profile、队列、输出独立；共享只读模型可以复用。不要关闭、重启、导航另一个对话的窗口。机器内存少时减少同时转写的数量，不让两科互相挤爆内存。新聊天不能自动继承旧聊天的 session ID 或所有上下文，但可以阅读本技能和用户指定的进度／本机环境。

经过样本验证且范围已授权后可连续逐讲处理，无须用户手动点每节。保持实际运行的任务与浏览器，避免休眠中断；不要未经需要修改永久电源配置。聊天已结束、工具进程不存在或登录过期时，不承诺仍会在后台自动观看。明确需要用户操作的情况主要是学校登录／验证码、确实无法恢复的原生窗口、缺少必须的来源或范围。

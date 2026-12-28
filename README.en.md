# Lecture Atlas

**Turn lectures and slides into a bilingual study guide you can read offline, check against the source and practise from.**

[中文](README.md) · [Download the interactive demo](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html) · [Install](#install) · [Report an issue](https://github.com/CC0602-nb/lecture-atlas/issues/new/choose)

[![Preview of the weighted mean lesson with a source diagram, bilingual rows and a self-test](docs/preview.png)](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html)

Lecture Atlas is a Codex skill for students learning a subject for the first time. The explanations default to Chinese, with each line of the original slides alongside its translation. The skill is invoked as `$course-review`.

## Try one question

Group A averages 10 seconds. Group B averages 20 seconds. Does that make the overall average 15 seconds?

<details>
<summary>What information is missing?</summary>

Count the observations. Group A measured twice, group B six times. The total time was 2 × 10 + 6 × 20 = 140 seconds. Dividing by eight gives **17.5 seconds** per observation. Group B contributes three quarters of the observations, which explains why the result is closer to 20.

Giving each group equal weight yields 15 seconds. What happens if both groups measure twice?

</details>

[Save the HTML demo](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/lecture-atlas-demo.html) and open it in a browser. Try the source slide viewer (只看原图), toggle the highlights (隐藏重点), follow a question back to its source row (查看讲义), then reveal the answer (核对答案). This example is fictional. It needs no sign-in, Python packages or model downloads.

## What goes into a guide?

- **A path through the lecture.** Follow the lecturer’s example from the problem to the conclusion. Introduce prerequisites when a step needs them.
- **Sources you can check.** Keep the original slides, board notes, file page numbers and timestamps close to each explanation. Label missing evidence, paraphrases and extra reasoning separately.
- **Complete bilingual rows.** Highlighting is independent of coverage. Classroom emphasis, past exam evidence and vocabulary practice have distinct styles.
- **Retrieval practice.** Try questions with answers collapsed. Follow links in both directions between problems and the relevant explanation. Course-wide reviews open with a study route and verified assessment information.

## Install

Download [course-review.zip](https://github.com/CC0602-nb/lecture-atlas/releases/latest/download/course-review.zip) and put the enclosed `course-review` folder in `~/.codex/skills/` or the `skills` folder under your custom `CODEX_HOME`. Check that the path ends in `skills/course-review/SKILL.md`. Back up any existing version before making changes.

Alternatively, install from source using Python 3.11+ and Git. If you [downloaded the source ZIP](https://github.com/CC0602-nb/lecture-atlas/archive/refs/heads/main.zip), extract it and run the last two commands from the project directory.

```sh
git clone https://github.com/CC0602-nb/lecture-atlas.git
cd lecture-atlas
python tools/install.py --dry-run
python tools/install.py
```

The installer previews the destination with `--dry-run` and refuses to overwrite an existing skill. Use `python3` or `py -3` if appropriate. Start a new Codex session and adapt this request.

> $course-review I am new to statistics. Use the recording and PDF in my Lecture 1 folder to make an offline guide in my Review folder. Explain the lecturer’s example in Chinese, keep the English slides with line-by-line translations, hide solutions until I ask to see them and flag any missing evidence.

If you only have slides, ask for a slide-based guide and clearly labelled gaps. When sharing past questions that you have permission to use, ask for links to the corresponding concepts.

## Build a page without Codex

The renderer takes [reviewed notes](examples/weighted-mean/notes.json) and their assets. Run the following from the source checkout, then open `out/demo.html`. This example and the tests use only the Python standard library.

```sh
python skills/course-review/scripts/build_review.py examples/weighted-mean/notes.json --output out/demo.html
python -m unittest discover -s tests -v
```

The skill guides the assistant through source review and teaching. Transcription, OCR and browser validation have [optional dependencies](skills/course-review/references/local-environment.md). Embedded images, short clips and controls work offline. Links to external files and course platforms still depend on those sources.

Use only materials you have permission to process. Keep real recordings, personal details, generated guides and credentials outside this repository. Use fictional inputs in [contributions and issue reports](CONTRIBUTING.md). If Lecture Atlas helps you study, a star helps other students find it.

The [MIT license](LICENSE) covers this repository’s code, documentation and original examples. Third-party course materials, tools and models retain their own terms.

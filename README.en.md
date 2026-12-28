# Lecture Atlas

[简体中文](README.md) · [Example notes](examples/weighted-mean/notes.json) · [Skill](skills/course-review/SKILL.md)

Lecture Atlas is a Codex skill for turning authorised lecture recordings, slides and exercises into offline bilingual study guides. It is designed for someone learning a course for the first time. The instructions and teaching text default to Chinese, with the original language preserved beside each translation.

## Try the example

With Python 3.11 or newer, run these commands from a checkout.

```sh
python skills/course-review/scripts/build_review.py examples/weighted-mean/notes.json --output out/demo.html
python -m unittest discover -s tests -v
```

Open `out/demo.html` in a browser. The fictional lesson asks why the mean of two group averages can differ from the average of all observations. Switch off the highlights, step through the two source images, and try the question before opening its answer. No account, model weights or extra Python packages are needed for this example.

## Use the skill

Copy the complete `skills/course-review` directory into your personal Codex skills directory, such as `~/.codex/skills/course-review`. Back up any existing version first. Here is a sample request for a new session.

> $course-review Turn my first lecture and its slides into a beginner-friendly offline guide. Keep all slide text and Chinese translations. Walk me through the lecturer’s example, flag missing sources, and let me try each practice question before seeing the solution.

Give the assistant a course name, scope, authorised source files and an output directory. It can work with slides alone when a recording is missing. The HTML builder consumes reviewed notes. Transcription, evidence checks and course-wide navigation are separate steps. External links to original files need those files to remain available.

Keep credentials, course recordings, generated study guides and real coursework outside this repository. Use synthetic inputs in reports and contributions. The included MIT licence covers this repository's code, documentation and original examples. Third-party materials, tools and models retain their respective terms.

# Keystroke

A typing trainer that uses real code from your own projects instead of random words. It pulls short functions out of everything in Programming Stuff, times you as you type them and builds a keyboard heatmap of the keys you miss most, which for code is usually brackets, underscores and `=`.

```
python keystroke.py                  # snippets from Programming Stuff, opens http://127.0.0.1:8704
python keystroke.py "C:\some\repo"   # or any other folder of code
python keystroke.py --selfcheck
```

- **Typing:** <kbd>Enter</kbd> at line ends skips the next line's indentation automatically, as an editor would. A wrong key doesn't advance, so you fix it on the spot, and each character counts at most one miss. <kbd>Tab</kbd> skips spaces, <kbd>Esc</kbd> deals a new snippet and <kbd>Enter</kbd> after a finish deals the next one.
- **Languages:** filter to Python, TypeScript, JavaScript, Rust, GDScript and others, depending on what the folder holds.
- **Missed keys:** shifted symbols count against their key, so `(` counts as <kbd>9</kbd>. Keys need 5 presses before they get a color. The five weakest keys are listed under the keyboard.
- **Recent runs:** your speed and accuracy, plus how each run compares with your last 20.

**Snippets** are blocks that start at a `def`, `class`, `function`, `fn` or similar line and end where the indentation returns. They are 4 to 14 lines, 100 to 620 characters, ASCII only, at most 88 characters wide, with nothing that looks like a key or base64 blob. `node_modules`, `.git`, build folders and the third-party `rea` folder are skipped. Programming Stuff yields about 1,070 snippets in roughly 10 seconds.

Stats are saved in `stats.json`. Delete it to start over.

Uses only the Python standard library.

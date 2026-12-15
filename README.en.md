# CodeSnap 0.5.1

Local code OCR for **GNOME Shell 50 on Wayland**. Select code in a video, screenshot or slide and paste the result into your editor. Experimental. [Русская документация](README.md)

## Install on Ubuntu 26.04

```bash
sudo apt install git python3-pil tesseract-ocr tesseract-ocr-eng tesseract-ocr-rus fonts-dejavu-core libglib2.0-bin libnotify-bin gnome-shell-common
git clone https://github.com/mirnyGraf/CodeSnap.git
cd CodeSnap
bash install.sh
```

Run the script as your regular user. Save your work, log out and back in, then run `gnome-extensions enable codesnap@local`. Check with `gnome-extensions info codesnap@local`.

## Capture

Press **Super + Shift + K**, drag across a block on one monitor and paste with **Ctrl + V**. Press **Esc** to cancel. Use clear monospace text and exclude line numbers. Empty results leave the clipboard unchanged.

GNOME Shell passes a PNG to Python through memory. Pillow and Tesseract run locally on CPU. The engine estimates indentation and line spacing from bounding boxes. Python syntax checks use AST parsing without running the captured code. A partial selection can trigger a warning. Clipboard managers may retain the text.

Always verify the output before running it. Quotes, numbers, whitespace and operators can be wrong. Russian prose can trigger an additional bilingual OCR pass. Short strings and mixed-language code may still be misread. Large captures can take several seconds. Captures over 10 megapixels are rejected. Mixed monitor scaling is not fully tested.

## Development and removal

Run `/usr/bin/python3 -m unittest -v` from the project directory. To try OCR without GNOME, run `/usr/bin/python3 engine.py example.png` with your own image. Report issues with a sanitized example, GNOME version and display scale.

To upgrade from 0.5 to 0.5.1, run `bash update.sh` from the updated checkout. Roll back with `bash update.sh rollback` from the same directory.

Run `bash uninstall.sh` to remove the extension. To update, uninstall, run `git pull --ff-only`, then repeat installation and activation.

[GPLv3](LICENSE). The selector is adapted from [Snap Text](https://github.com/cwittenberg/snaptext) by cwittenberg and contributors. See [credits](README.md#лицензия-и-благодарности).

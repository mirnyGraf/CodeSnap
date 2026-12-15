import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';
import Shell from 'gi://Shell';
import {SelectionUI} from './selection.js';

export default class CodeSnap extends Extension {
    enable() {
        this.session = new Gio.Cancellable();
        Main.wm.addKeybinding('codesnap-capture', this.getSettings(),
            Meta.KeyBindingFlags.NONE, Shell.ActionMode.NORMAL, () => this.select());
    }

    select() {
        if (this.ui || this.busy) return;
        this.ui = new SelectionUI((x,y,w,h) => {
            this.ui?.close();
            this.ui = null;
            if (!w || !h) return;
            this.busy = true;
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 90, () => {
                this.timer = 0;
                this.capture(x,y,w,h,this.session);
                return GLib.SOURCE_REMOVE;
            });
        });
        this.ui.open();
    }

    async capture(x,y,w,h,session) {
        try {
            const stream = Gio.MemoryOutputStream.new_resizable();
            const shot = new Shell.Screenshot();
            await new Promise((resolve,reject) => {
                shot.screenshot_area(x,y,w,h,stream,(obj,res) => {
                    try {
                        const ok = obj.screenshot_area_finish(res);
                        if (!(Array.isArray(ok) ? ok[0] : ok))
                            throw new Error('Снимок недоступен');
                        resolve();
                    } catch (e) { reject(e); }
                });
            });
            stream.close(null);
            if (session.is_cancelled()) return;
            const proc = Gio.Subprocess.new(['/usr/bin/python3',this.path+'/engine.py'],
                Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE |
                Gio.SubprocessFlags.STDERR_SILENCE);
            this.proc = proc;
            const bytes = stream.steal_as_bytes();
            const text = await new Promise((resolve,reject) => {
                proc.communicate_async(bytes,session,(p,res) => {
                    try {
                        const [,out] = p.communicate_finish(res);
                        if (!p.get_successful()) throw new Error('Ошибка OCR');
                        resolve(new TextDecoder().decode(out.get_data()));
                    } catch (e) { reject(e); }
                });
            });
            if (session.is_cancelled()) return;
            if (!text.trim()) throw new Error('Текст не найден');
            St.Clipboard.get_default().set_text(St.ClipboardType.CLIPBOARD,text);
            Main.notify('CodeSnap','Скопировано. Проверьте символы и отступы.');
        } catch(e) {
            if (!session.is_cancelled()) Main.notifyError('CodeSnap',e.message);
        } finally {
            if (session === this.session) {
                this.busy = false;
                this.proc = null;
            }
        }
    }

    disable() {
        Main.wm.removeKeybinding('codesnap-capture');
        this.session.cancel();
        if (this.timer) GLib.Source.remove(this.timer);
        this.timer = 0;
        this.ui?.close();
        this.ui = null;
        this.proc?.force_exit();
        this.proc = null;
        this.busy = false;
    }
}

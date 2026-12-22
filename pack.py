"""マクロの書き出しと読みこみ(.zip)。読みこむファイルは、人からもらったものかもしれないので、うたがって読む。"""
import io
import json
import os
import zipfile

FORMAT = "ahk-launcher-macros"
MAX_ITEMS = 200
MAX_AHK = 2_000_000
MAX_ICON = 4_000_000
ICON_EXT = (".png", ".jpg", ".jpeg", ".ico", ".bmp", ".gif")


class PackError(Exception):
    pass


def write(dest, macros, safe_name):
    """macros: [{name, version, group, path, icon}] → 書き出した数と、読めなかった名前"""
    out, missing = [], []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, m in enumerate(macros, 1):
            try:
                with open(m["path"], "rb") as f:
                    raw = f.read()
            except OSError:
                missing.append(m["name"])
                continue
            base = f"{n:02d}_{safe_name(m['name']) or 'macro'}"
            item = {"file": f"macros/{base}.ahk", "name": m["name"], "version": m.get("version", "auto"),
                    "group": m.get("group", ""), "icon": ""}
            z.writestr(item["file"], raw)
            ic = m.get("icon", "")
            ext = os.path.splitext(ic)[1].lower()
            if ext in ICON_EXT and os.path.isfile(ic) and os.path.getsize(ic) <= MAX_ICON:
                item["icon"] = f"icons/{base}{ext}"
                z.write(ic, item["icon"])
            out.append(item)
        z.writestr("manifest.json", json.dumps({"format": FORMAT, "version": 1, "macros": out}, ensure_ascii=False, indent=2))
    if out:
        with open(dest, "wb") as f:
            f.write(buf.getvalue())
    return len(out), missing


def _member(z, name, limit):
    """zip の中の1つを、大きさをたしかめながら読む"""
    with z.open(name) as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise PackError("大きすぎるファイルが入っているので、読みこめません。")
    return raw


def read(path):
    """→ [{name, version, group, raw, icon_raw, icon_ext}]。ファイルを zip の外に広げることはしない"""
    if str(path).lower().endswith(".ahk"):
        if os.path.getsize(path) > MAX_AHK:
            raise PackError("ファイルが大きすぎます。")
        with open(path, "rb") as f:
            return [_item({"name": os.path.splitext(os.path.basename(path))[0]}, f.read())]
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            items = []
            if "manifest.json" in names:
                man = json.loads(_member(z, "manifest.json", MAX_AHK).decode("utf-8"))
                if not isinstance(man, dict) or man.get("format") != FORMAT or not isinstance(man.get("macros"), list):
                    raise PackError("AHK Launcher で書き出したファイルではないようです。")
                entries = [e for e in man["macros"] if isinstance(e, dict) and str(e.get("file", "")).lower().endswith(".ahk")
                           and e["file"] in names]
            else:                                # ふつうの zip でも、.ahk が入っていれば読む
                entries = [{"file": n, "name": os.path.splitext(n.replace("\\", "/").rsplit("/", 1)[-1])[0]}
                           for n in z.namelist() if n.lower().endswith(".ahk")]
            if len(entries) > MAX_ITEMS:
                raise PackError(f"マクロが多すぎます。({MAX_ITEMS}個まで)")
            for e in entries:
                ic = e.get("icon")
                ext = os.path.splitext(str(ic or ""))[1].lower()
                icon_raw = _member(z, ic, MAX_ICON) if isinstance(ic, str) and ic in names and ext in ICON_EXT else b""
                items.append(_item(e, _member(z, e["file"], MAX_AHK), icon_raw, ext))
    except PackError:
        raise
    except Exception:
        raise PackError("ファイルを読めませんでした。こわれているか、ちがう種類のファイルです。")
    if not items:
        raise PackError("このファイルには、マクロ(.ahk)が入っていません。")
    return items


def _item(e, raw, icon_raw=b"", icon_ext=""):
    ver = e.get("version")
    return {"name": " ".join(str(e.get("name") or "").split())[:80] or "マクロ",
            "version": ver if ver in ("auto", "v1", "v2") else "auto",
            "group": " ".join(str(e.get("group") or "").split())[:60],
            "raw": raw, "icon_raw": icon_raw, "icon_ext": icon_ext if icon_raw else ""}

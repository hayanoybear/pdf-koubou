#!/usr/bin/env python3
"""PDF工房のビルド。src/ から次の3つを作る。
  dist/gas/        GASに載せるファイル（clasp push でそのまま送れる形）
  dist/offline/    イントラ用のHTML1ファイル（部品をすべて中に入れ、ネットなしで動く）
  build/preview.html  claude.ai の確認用ページ（1ファイル版と同じ中身＋保存のしくみ）
  dist/pages/      GitHub Pages に置くファイル（1ファイル版＋ドライブとつなぐしくみ）
使い方: python3 tools/build.py [--version v0.1.0] [--client-id xxx.apps.googleusercontent.com]
"""
import argparse, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
NM = os.environ.get('PDF_NODE_MODULES', os.path.join(ROOT, 'node_modules'))
LIBS = {
    'pdfjs-dist@3.11.174/build/pdf.min.js': 'pdfjs-dist/build/pdf.min.js',
    'pdf-lib@1.17.1/dist/pdf-lib.min.js': 'pdf-lib/dist/pdf-lib.min.js',
    'jszip@3.10.1/dist/jszip.min.js': 'jszip/dist/jszip.min.js',
}
WORKER = 'pdfjs-dist/build/pdf.worker.min.js'


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)


def safe_script(code):
    # HTMLの中に入れても script が途中で切れないようにする
    return code.replace('</script', '<\\/script').replace('<!--', '<\\!--').replace('\ufffd', '\\uFFFD')


# 日本語の字の対応表（CMap）。字体の入っていない日本語のPDFを描くのに要る
CMAP_JA = re.compile(r'^(UniJIS|UniJISX|UniJISPro|Adobe-Japan1|90ms-RKSJ|90msp-RKSJ|90pv-RKSJ|83pv-RKSJ|78ms-RKSJ|78-RKSJ|78-EUC|78-|Add-RKSJ|Add-|Ext-RKSJ|Ext-|EUC-|RKSJ-|H$|V$|Hankaku|Hiragana|Katakana|Roman|NWP-|WP-Symbol)')


def cmaps_json():
    import base64, json
    d = os.path.join(NM, 'pdfjs-dist', 'cmaps')
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith('.bcmap') and CMAP_JA.match(f[:-6]):
            with open(os.path.join(d, f), 'rb') as fh:
                out[f[:-6]] = base64.b64encode(fh.read()).decode('ascii')
    return json.dumps(out, separators=(',', ':'))


def single_file(version, preview, pages=False, client_id=''):
    html = read(os.path.join(SRC, 'index.html'))
    html = html.replace("<?!= include_('css'); ?>", read(os.path.join(SRC, 'css.html')))
    html = html.replace("<?!= include_('js'); ?>", read(os.path.join(SRC, 'js.html')))
    # Googleの字体は読まない（端末の日本語字体を使う）
    html = re.sub(r'\s*<link[^>]+fonts\.(googleapis|gstatic)\.com[^>]*>', '', html)
    # 外の部品を中に入れる
    for url, local in LIBS.items():
        pat = re.compile(r'<script src="https://cdn\.jsdelivr\.net/npm/' + re.escape(url) + r'"[^>]*></script>')
        code = read(os.path.join(NM, local))
        html, n = pat.subn(lambda m: '<script>/* ' + url + ' */\n' + safe_script(code) + '\n</script>', html)
        if n != 1:
            sys.exit('部品の場所が見つかりません: ' + url)
    worker = '<script type="text/plain" id="pdfWorkerSrc">' + safe_script(read(os.path.join(NM, WORKER))) + '</script>\n'
    worker += '<script type="application/json" id="pdfCMaps">' + cmaps_json() + '</script>\n'
    flags = '<script>window.PDF_OFFLINE=true;window.PDF_VERSION=' + repr(version) + ';' + ('window.PDF_PREVIEW=true;' if preview else '') + ('window.PDF_PAGES=true;window.PDF_CLIENT_ID=' + repr(client_id) + ';' if pages else '') + '</script>\n'
    html = html.replace('<script>/* pdfjs-dist', flags + worker + '<script>/* pdfjs-dist', 1)
    html = html.replace('<base target="_top">\n', '')
    if pages:
        html = html.replace('</body>', read(os.path.join(SRC, 'drive.html')) + '\n</body>', 1)
    title = '<title>PDF工房 ' + version + '</title>\n'
    if preview:
        title += '  <meta name="claude:search" content="PDFを開いて、結合・分割・回転・並べ替えをし、番号ピンや矢印、スタンプ、黒塗りなどの注記を入れて書き出す編集アプリの試作。左にページの一覧、中央に大きなページ、右に道具の設定が並ぶ。PDFエディタ、注釈ツール。">\n'
    html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n  ' + title.strip(), 1)
    if not pages and 'https://' in re.sub(r'<script[\s\S]*?</script>', '', html):
        print('注意: script の外に https:// が残っています', file=sys.stderr)
    return html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', default='dev')
    ap.add_argument('--client-id', default='')
    a = ap.parse_args()
    gas = os.path.join(ROOT, 'dist', 'gas')
    if os.path.isdir(gas):
        shutil.rmtree(gas)
    os.makedirs(gas)
    for name in ('Code.gs', 'appsscript.json', 'index.html', 'css.html', 'js.html'):
        s = read(os.path.join(SRC, name))
        if name == 'js.html':
            s = s.replace("var PREVIEW = !!window.PDF_PREVIEW;", "var PREVIEW = !!window.PDF_PREVIEW;\n  window.PDF_VERSION = window.PDF_VERSION || " + repr(a.version) + ";", 1)
        write(os.path.join(gas, name), s)
    off = single_file(a.version, False)
    write(os.path.join(ROOT, 'dist', 'offline', 'PDF工房.html'), off)
    write(os.path.join(ROOT, 'build', 'preview.html'), single_file(a.version, True))
    pg = os.path.join(ROOT, 'dist', 'pages')
    os.makedirs(pg, exist_ok=True)
    write(os.path.join(pg, 'index.html'), single_file(a.version, False, True, a.client_id))
    for name in ('privacy.html', 'README.md'):
        sp = os.path.join(SRC, 'pages', name)
        if os.path.exists(sp):
            write(os.path.join(pg, name), read(sp))
    print('GitHub Pages版:', pg, '（クライアントID ' + ('あり' if a.client_id else 'なし') + '）')
    print('GAS版:', gas)
    print('1ファイル版:', os.path.join(ROOT, 'dist', 'offline', 'PDF工房.html'), round(len(off.encode('utf-8')) / 1024 / 1024, 2), 'MB')


if __name__ == '__main__':
    main()

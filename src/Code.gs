/**
 * PDF工房（PDFの編集・まとめ・分割・注記）
 *
 * PDFの中身はサーバーへ送らない。開く・直す・書き出すはすべて、使う人の端末のブラウザの中で行う。
 * サーバー側はページを返すだけ。
 * 個人情報を含むPDFを扱うので、公開は「実行：自分」「アクセス：自分のみ」にしている。
 *
 * 画面から呼べる関数は名前が「_」で終わらないもの（ここでは doGet のみ）。
 */

/** ウェブアプリの入口 */
function doGet() {
  return HtmlService.createTemplateFromFile('index')
    .evaluate()
    .setTitle('PDF工房')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

/** 別ファイル（css.html / js.html）の中身を組み込む。内部用なので名前を「_」で終える */
function include_(name) {
  return HtmlService.createHtmlOutputFromFile(name).getContent();
}

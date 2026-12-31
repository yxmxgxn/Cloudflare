<?php
  $title = "ハロ！ステ 思い出ディクショナリーまとめ";
  $description = "ハロ！ステの「思い出ディクショナリー」は、20年にわたるモーニング娘。の歴史をまとめた辞書を、モーニング娘。OGとモーニング娘。'18のリレーで作るコーナーです。選ばれたキーワードを50音表と一覧表でまとめました。マスを押すと、選んだメンバーとコーナー頭からの動画リンクが開きます。";
  $jsonld_type = "Dataset";
  $about = [
    ["name" => "ハロー！プロジェクト", "type" => "Organization"],
  ];
  include $_SERVER['DOCUMENT_ROOT'] . '/common/header.php';
?>

<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=BIZ+UDPGothic:wght@700&display=swap">
<main>
  <h1>ハロ！ステ 思い出ディクショナリーまとめ</h1>
  <p>「思い出ディクショナリー」は、20年にわたるモーニング娘。の歴史をまとめた辞書を、モーニング娘。OGとモーニング娘。'18のリレーで作るコーナーです。<br>
  選ばれたキーワードを、番組の50音表と同じ並びでまとめました。<br>
  マスを押すと、頭文字・キーワード・選んだメンバーと、コーナーの頭から再生できる動画へのリンクが出ます。スマホでは表を横にスクロールできます。</p>

  <div class="omoide-scroll" id="omoide-scroll">
    <table class="omoide-table">
      <tbody>
        <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/omoide_dictionary_grid.php'; ?>
      </tbody>
    </table>
  </div>

  <h2>一覧</h2>
  <p>公開日の古い順です。動画のリンクはコーナーの頭から再生できます。</p>
  <div class="omoide-list-wrap">
    <table class="omoide-list">
      <thead>
        <tr><th>頭文字</th><th>キーワード</th><th>メンバー</th><th>動画</th></tr>
      </thead>
      <tbody>
        <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/omoide_dictionary_list.php'; ?>
      </tbody>
    </table>
  </div>

  <dialog id="omoide-dialog" class="omoide-dialog">
    <p class="omoide-dialog-word" id="omoide-dialog-word"></p>
    <p class="omoide-dialog-member" id="omoide-dialog-member"></p>
    <p class="omoide-dialog-link"><a id="omoide-dialog-url" href="#" target="_blank">YouTubeで見る</a></p>
    <button type="button" class="omoide-dialog-close" id="omoide-dialog-close">閉じる</button>
  </dialog>
</main>
<script>
(function () {
  // 初期表示は あ行(右端)。PCなど表が収まる幅ならスクロールは起きない
  var scroller = document.getElementById('omoide-scroll');
  scroller.scrollLeft = scroller.scrollWidth;

  var dialog = document.getElementById('omoide-dialog');
  var word = document.getElementById('omoide-dialog-word');
  var member = document.getElementById('omoide-dialog-member');
  var link = document.getElementById('omoide-dialog-url');

  scroller.addEventListener('click', function (e) {
    var cell = e.target.closest('button.omoide-cell');
    if (!cell) return;
    word.textContent = '「' + cell.dataset.kana + '」' + cell.dataset.keyword;
    member.textContent = cell.dataset.member;
    if (cell.dataset.url) {
      link.href = cell.dataset.url;
      link.hidden = false;
    } else {
      link.hidden = true;
    }
    dialog.showModal();
  });

  document.getElementById('omoide-dialog-close').addEventListener('click', function () {
    dialog.close();
  });
  // ダイアログの外側(backdrop)を押したら閉じる
  dialog.addEventListener('click', function (e) {
    if (e.target === dialog) dialog.close();
  });
})();
</script>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

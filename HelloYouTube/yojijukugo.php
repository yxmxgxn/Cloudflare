<?php
  $title = "ハロ！ステ 四字熟語コーナーまとめ";
  $description = "ハロ！ステの「四字熟語」コーナー（先生・生徒形式）で出題された四字熟語を、回ごとにまとめました。出演した先生と生徒、動画のコーナー頭へのリンク、四字熟語のWeblio辞書リンクを載せています。";
  $jsonld_type = "Dataset";
  $about = [
    ["name" => "ハロー！プロジェクト", "type" => "Organization"],
  ];
  include $_SERVER['DOCUMENT_ROOT'] . '/common/header.php';
?>

<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif+JP:wght@700&display=swap">
<main>
  <h1>ハロ！ステ 四字熟語コーナーまとめ</h1>
  <p>ハロ！ステの「四字熟語」コーナーで取り上げられた四字熟語を、放送回ごとにまとめました。<br>
  回の番号（ハロステ#xxx）はコーナーの頭から再生できる動画へのリンク、四字熟語はWeblioの解説へのリンクです。<br>
  1回に2つ出題された回は並べて載せています。</p>

  <div class="card-grid" id="yoji-cards">
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/yojijukugo_cards.php'; ?>
  </div>
</main>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

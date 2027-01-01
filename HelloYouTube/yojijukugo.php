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
  <p>2014年から2016年にかけてハロ！ステで行われた「四字熟語」のコーナーの四字熟語をまとめました。<br>
  回の番号はコーナーの頭へ、四字熟語はWeblioの解説にリンクしています。</p>

  <div class="card-grid" id="yoji-cards">
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/yojijukugo_cards.php'; ?>
  </div>

  <p class="yoji-book">このコーナーは、2016年3月19日に書籍「<a href="https://helloproject.com/release/4754/" target="_blank">ハロプロまるわかり四字熟語</a>」（オデッセー出版）として1冊の本にもなっています。</p>
</main>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

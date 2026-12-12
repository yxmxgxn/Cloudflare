<?php
  $title = "ハロー！SNSチェックまとめ";
  $description = "ハロ！ステの「ハロー！SNSチェック」のコーナーで取り上げられたハロー！プロジェクトのメンバーのSNS投稿を回ごとにまとめました。Instagram・アメブロ・X・TikTok・YouTubeの投稿へのリンクと、動画でその投稿について話している時刻へのリンクをまとめ、グループ・メンバー・サービスで絞り込めます。";
  $jsonld_type = "Dataset";
  $about = [
    ["name" => "ハロー！プロジェクト", "type" => "Organization"],
  ];
  include $_SERVER['DOCUMENT_ROOT'] . '/common/header.php';
?>

<main>
  <h1>ハロー！SNSチェックまとめ</h1>
  ハロ！ステの「ハロー！SNSチェック」のコーナーで取り上げられたメンバーのSNS投稿を回ごとにまとめました。<br>
  動画の説明文には投稿へのリンクがないので、MC・取り上げられた投稿へのリンクと、動画でその投稿について話している時刻へのリンクをまとめています。<br>
  グループ・メンバー・サービス（Instagram・アメブロ・X・TikTok・YouTube）で絞り込みできます。<br>
  メンバー名をクリックすると、そのメンバーで絞り込めます。
<div id="snscheck-controls">
  <input type="text" id="snc-search" placeholder="メンバー・投稿で絞り込み…" oninput="sncFilter()">
  <select id="snc-group" onchange="sncGroupChange()">
    <option value="">グループ</option>
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_groups.php'; ?>
  </select>
  <select id="snc-name" onchange="sncFilter()">
    <option value="">メンバー</option>
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_names.php'; ?>
  </select>
  <select id="snc-service" onchange="sncFilter()">
    <option value="">サービス</option>
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_services.php'; ?>
  </select>
  <span id="snscheck-count"></span>
</div>
<div id="snscheck-cards" class="card-grid">
  <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_cards.php'; ?>
</div>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/Generated/snscheck_generated.php'; ?>

</main>
<script>
(function() {
  var container = document.getElementById('snscheck-cards');
  var allCards = Array.from(container.querySelectorAll('.snc-card')).map(function(el) {
    return {
      el: el,
      groups: (el.getAttribute('data-groups') || '').split('|').filter(Boolean),
      names: (el.getAttribute('data-names') || '').split('|').filter(Boolean),
      services: (el.getAttribute('data-services') || '').split('|').filter(Boolean),
      posts: Array.from(el.querySelectorAll('.snc-posts li')),
      search: (el.getAttribute('data-search') || '').toLowerCase(),
    };
  });

  function sncFilter() {
    var q = document.getElementById('snc-search').value.toLowerCase();
    var gr = document.getElementById('snc-group').value;
    var nm = document.getElementById('snc-name').value;
    var sv = document.getElementById('snc-service').value;

    var shown = 0;
    allCards.forEach(function(card) {
      var ok =
        (!q || card.search.indexOf(q) !== -1) &&
        (!gr || card.groups.indexOf(gr) !== -1) &&
        (!nm || card.names.indexOf(nm) !== -1) &&
        (!sv || card.services.indexOf(sv) !== -1);
      card.el.style.display = ok ? '' : 'none';
      if (ok) shown++;
      // サービスで絞ったときは、カードの中もそのサービスの投稿だけにする
      card.posts.forEach(function(li) {
        li.style.display = (!sv || li.getAttribute('data-service') === sv) ? '' : 'none';
      });
    });

    document.getElementById('snscheck-count').textContent = shown + ' 回 / 全' + allCards.length + ' 回';

    // 選択中(先頭の既定以外を選んだ)プルダウンだけ太字にする
    Array.prototype.forEach.call(
      document.querySelectorAll('#snscheck-controls select'),
      function(s) { s.classList.toggle('is-active', s.selectedIndex > 0); }
    );
  }

  // グループを選ぶと、メンバー選択肢をそのグループの人だけに絞る。
  // 選んでいたメンバーがそのグループに居なければ解除する。
  function sncSyncNames() {
    var gr = document.getElementById('snc-group').value;
    var nameSel = document.getElementById('snc-name');
    var stillValid = false;
    Array.prototype.forEach.call(nameSel.options, function(o) {
      if (!o.value) return; // 「メンバー」(プレースホルダ)
      var show = !gr || (o.getAttribute('data-group') || '') === gr;
      o.hidden = !show;
      o.disabled = !show;
      if (o.value === nameSel.value && show) stillValid = true;
    });
    if (!stillValid) nameSel.value = ''; // 隠れた選択は解除
  }

  function sncGroupChange() {
    sncSyncNames();
    sncFilter();
  }

  // メンバー名クリックでそのメンバーに絞り込む
  container.addEventListener('click', function(e) {
    var target = e.target.closest('.snc-name');
    if (!target) return;
    var name = target.getAttribute('data-name') || '';
    var nameSel = document.getElementById('snc-name');
    var exists = false;
    for (var i = 0; i < nameSel.options.length; i++) {
      if (nameSel.options[i].value === name) { exists = true; break; }
    }
    if (!exists) return;
    document.getElementById('snc-group').value = ''; // グループ絞り込みは解除
    sncSyncNames();                                  // 隠れていた候補を戻す
    nameSel.value = name;
    sncFilter();
    nameSel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });

  sncSyncNames();
  sncFilter();
  window.sncFilter = sncFilter;
  window.sncGroupChange = sncGroupChange;
})();
</script>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

<?php
  $title = "ハロー！SNSチェックまとめ";
  $description = "ハロ！ステの「ハロー！SNSチェック」のコーナーで話題になったメンバーのSNS投稿（Instagram・アメブロ・X・TikTok・YouTube）を回ごとにまとめました。投稿へのリンクと、動画でその投稿について話している時刻へのリンクを掲載しています。";
  $jsonld_type = "Dataset";
  $about = [
    ["name" => "ハロー！プロジェクト", "type" => "Organization"],
  ];
  include $_SERVER['DOCUMENT_ROOT'] . '/common/header.php';
?>

<main>
  <h1>ハロー！SNSチェックまとめ</h1>
  <p>ハロ！ステの「ハロー！SNSチェック」のコーナーでは、メンバーのSNSの投稿について話しますが、その投稿へのリンクは動画の説明文にはありません。<br>
  そこで、コーナーで取り上げられた投稿を回ごとにまとめました。</p>
  <p>各カードは、回（動画へのリンク）とMC、取り上げられた投稿で構成されています。投稿の下の<?= icon('youtube-brand', 'ic') ?>時刻のリンクから、動画でその投稿について話しているところを見られます。<br>
  メンバー・サービスでの絞り込み、回の並び替え、フリーワード検索ができます。メンバー名をクリックすると、そのメンバーで絞り込めます。</p>

<div id="snscheck-controls">
  <input type="text" id="snc-search" placeholder="メンバー・グループ・投稿で絞り込み…" oninput="sncFilter()">
  <select id="snc-name" onchange="sncFilter()">
    <option value="">メンバー</option>
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_names.php'; ?>
  </select>
  <select id="snc-service" onchange="sncFilter()">
    <option value="">サービス</option>
    <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/snscheck_services.php'; ?>
  </select>
  <select id="snc-sort" onchange="sncFilter()">
    <option value="desc">新しい回から</option>
    <option value="asc">古い回から</option>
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
      ep: parseInt(el.getAttribute('data-ep'), 10) || 0,
      names: (el.getAttribute('data-names') || '').split('|'),
      search: (el.getAttribute('data-search') || '').toLowerCase(),
      posts: Array.from(el.querySelectorAll('.snc-post')),
    };
  });

  function sncFilter() {
    var q = document.getElementById('snc-search').value.toLowerCase();
    var name = document.getElementById('snc-name').value;
    var service = document.getElementById('snc-service').value;
    var sort = document.getElementById('snc-sort').value;

    var filtered = allCards.filter(function(c) {
      // サービスで絞ったときは、カードの中の投稿もそのサービスのものだけ出す
      var shown = 0;
      c.posts.forEach(function(p) {
        var ok = !service || p.getAttribute('data-service') === service;
        p.style.display = ok ? '' : 'none';
        if (ok) shown++;
      });
      return shown > 0
        && (!q || c.search.indexOf(q) !== -1)
        && (!name || c.names.indexOf(name) !== -1);
    });

    filtered.sort(function(a, b) { return sort === 'asc' ? a.ep - b.ep : b.ep - a.ep; });

    allCards.forEach(function(c) { c.el.style.display = 'none'; });
    filtered.forEach(function(c) {
      c.el.style.display = '';
      container.appendChild(c.el);
    });

    document.getElementById('snscheck-count').textContent =
      filtered.length + ' 回 / 全' + allCards.length + ' 回';

    Array.prototype.forEach.call(
      document.querySelectorAll('#snscheck-controls select'),
      function(s) { s.classList.toggle('is-active', s.selectedIndex > 0 && s.id !== 'snc-sort'); }
    );
  }

  // メンバー名クリックでそのメンバーに絞り込む
  container.addEventListener('click', function(e) {
    var target = e.target.closest('.snc-name');
    if (!target) return;
    var sel = document.getElementById('snc-name');
    var name = target.getAttribute('data-name') || '';
    if (!Array.prototype.some.call(sel.options, function(o) { return o.value === name; })) return;
    sel.value = name;
    sncFilter();
    sel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });

  sncFilter();
  window.sncFilter = sncFilter;
})();
</script>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

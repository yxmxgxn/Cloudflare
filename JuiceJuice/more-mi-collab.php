<?php
  $title = "盛れ！ミ・アモーレ コラボ踊ってみたまとめ（Juice=Juice）";
  $description = "Juice=Juiceと他のグループ・アーティスト・芸能人・番組出演者が一緒に「盛れ！ミ・アモーレ」を踊った投稿を、TikTok・Instagram・YouTube Shortsからまとめました。メンバー・コラボ相手・プラットフォームで絞り込めて、アイコンを押すとその場で再生できます。";
  $jsonld_type = "Dataset";
  $about = ["name" => "Juice=Juice", "type" => "MusicGroup"];
  include $_SERVER['DOCUMENT_ROOT'] . '/common/header.php';

  $icon_tt = icon('tiktok', 'ic sns-icon', 'TikTok');
  $icon_ig = icon('instagram', 'ic sns-icon', 'Instagram');
  $icon_yt = icon('youtube', 'ic sns-icon', 'YouTube');
?>

<main>
  <h1>盛れ！ミ・アモーレ コラボ踊ってみたまとめ</h1>
  <p>Juice=Juiceが他のグループ・アーティスト・芸能人・番組出演者などと一緒に、「盛れ！ミ・アモーレ」を踊った投稿をまとめました。<br>
  Juice=Juice側・相手側のどちらの投稿も載せています。</p>
  <p><?php echo $icon_tt; ?>・<?php echo $icon_ig; ?>・<?php echo $icon_yt; ?>を押すと、その場で投稿を見られます。Ctrl（Macはcmd）かShiftを押しながらだと、そのまま元のサービスで開きます。<br>
  アカウント名は、そのプラットフォームのプロフィールへのリンクです。</p>
  <p>メンバー欄が「Juice=Juice全員」の投稿は11人全員で踊っています。メンバー名で絞り込むと、全員の投稿も11人それぞれに出ます。<br>
  投稿の本文や各サービスから探しているため、抜けがある場合があります。</p>

  <div id="mc-controls">
    <input type="text" id="mc-search" placeholder="メンバー・コラボ相手・アカウントで絞り込み…">
    <select id="mc-member">
      <option value="">すべてのメンバー</option>
      <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/moremicollab_members.php'; ?>
    </select>
    <select id="mc-group">
      <option value="">すべてのコラボ相手グループ</option>
      <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/moremicollab_groups.php'; ?>
    </select>
    <select id="mc-platform">
      <option value="">すべてのプラットフォーム</option>
      <option value="TikTok">TikTok</option>
      <option value="Instagram">Instagram</option>
      <option value="YouTube">YouTube</option>
    </select>
    <select id="mc-sort">
      <option value="date-desc">日付が新しい順</option>
      <option value="date-asc">日付が古い順</option>
    </select>
    <span id="mc-count"></span>
  </div>

  <div class="hanakin-wrap">
    <table class="hanakin-table mc-table">
      <thead>
        <tr>
          <th>日付</th>
          <th>投稿</th>
          <th>アカウント</th>
          <th>メンバー</th>
          <th>コラボ相手</th>
        </tr>
      </thead>
      <tbody id="mc-tbody">
        <?php include $_SERVER['DOCUMENT_ROOT'] . '/Spreadsheet/moremicollab_table.php'; ?>
      </tbody>
    </table>
  </div>
</main>
<?php include $_SERVER['DOCUMENT_ROOT'] . '/Generated/moremicollab_generated.php'; ?>

<script>
// 絞り込み・並べ替え。メンバーは data-members に11人全員の回も11人分の名前が入っているので、
// 表では「Juice=Juice全員」と短く出していても、メンバー名で絞ると全員の回も出る。
(function () {
  var tbody = document.getElementById('mc-tbody');
  var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr')).map(function (el) {
    return {
      el: el,
      date: el.getAttribute('data-date') || '',
      platform: el.getAttribute('data-platform') || '',
      members: (el.getAttribute('data-members') || '').split('|'),
      groups: (el.getAttribute('data-groups') || '').split('|'),
      search: (el.getAttribute('data-search') || '').toLowerCase()
    };
  });

  function apply() {
    var q = document.getElementById('mc-search').value.toLowerCase();
    var member = document.getElementById('mc-member').value;
    var group = document.getElementById('mc-group').value;
    var platform = document.getElementById('mc-platform').value;
    var sort = document.getElementById('mc-sort').value;

    var shown = rows.filter(function (r) {
      return (!q || r.search.indexOf(q) !== -1) &&
        (!member || r.members.indexOf(member) !== -1) &&
        (!group || r.groups.indexOf(group) !== -1) &&
        (!platform || r.platform === platform);
    });

    // 同じ日は元の並び(新しい順)のまま。古い順のときは日付だけ逆にする
    var idx = new Map(rows.map(function (r, i) { return [r, i]; }));
    shown.sort(function (a, b) {
      var d = sort === 'date-asc' ? a.date.localeCompare(b.date) : b.date.localeCompare(a.date);
      return d || (sort === 'date-asc' ? idx.get(b) - idx.get(a) : idx.get(a) - idx.get(b));
    });

    rows.forEach(function (r) { r.el.style.display = 'none'; });
    shown.forEach(function (r, i) {
      r.el.style.display = '';
      r.el.classList.toggle('row-even', i % 2 === 1);
      tbody.appendChild(r.el);
    });
    document.getElementById('mc-count').textContent = shown.length + ' 件 / 全' + rows.length + ' 件';
  }

  ['mc-search', 'mc-member', 'mc-group', 'mc-platform', 'mc-sort'].forEach(function (id) {
    document.getElementById(id).addEventListener(id === 'mc-search' ? 'input' : 'change', apply);
  });
  apply();
})();

// アイコンを押したら、その場に埋め込みをポップアップで出す。
// 全部を最初から埋め込むと重いので、押された1件だけiframeを作る。
// 下に元の投稿へのリンクを置く。Ctrl/Shift/中クリックは今までどおりそのまま飛ぶ。
// 埋め込みを持たないリンク(短縮URLなど)はそのまま元のサービスで開く。
(function () {
  var LINK_SEL = '#mc-tbody a.pf-link[data-embed]';
  var pop = null;
  var openLink = null;

  function close() {
    if (pop) { pop.remove(); pop = null; }
    openLink = null;
  }

  function place(a) {
    var r = a.getBoundingClientRect();
    var w = Math.min(400, window.innerWidth - 24);
    var left = Math.max(12, Math.min(r.left, window.innerWidth - w - 12));
    pop.style.width = w + 'px';
    pop.style.left = (left + window.scrollX) + 'px';
    pop.style.top = (r.bottom + window.scrollY + 6) + 'px';
  }

  function keepInView() {
    var r = pop.getBoundingClientRect();
    if (r.bottom > window.innerHeight - 8) {
      window.scrollBy({ top: Math.min(r.bottom - window.innerHeight + 16, r.top - 8), behavior: 'smooth' });
    }
  }

  function open(a) {
    close();
    openLink = a;

    pop = document.createElement('div');
    pop.className = 'pf-embed';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', '投稿の埋め込み');

    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'pf-embed-close';
    x.setAttribute('aria-label', '閉じる');
    x.textContent = '×';
    x.addEventListener('click', close);

    // 高さは画面に収まる範囲まで。はみ出す分はiframeの中でスクロールする
    var f = document.createElement('iframe');
    f.className = 'pf-embed-frame';
    f.src = a.dataset.embed;
    f.title = '投稿の埋め込み';
    f.style.height = Math.min(parseInt(a.dataset.h, 10) || 420, window.innerHeight - 130) + 'px';
    f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    f.loading = 'lazy';
    f.referrerPolicy = 'strict-origin-when-cross-origin';

    var link = document.createElement('p');
    link.className = 'pf-embed-link';
    var go = document.createElement('a');
    go.href = a.href;
    go.target = '_blank';
    go.textContent = (a.dataset.label || '元の投稿で見る') + ' →';
    link.appendChild(go);

    pop.appendChild(x);
    pop.appendChild(f);
    pop.appendChild(link);
    document.body.appendChild(pop);
    place(a);
    keepInView();
  }

  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest(LINK_SEL) : null;
    if (a) {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
      e.preventDefault();
      if (openLink === a) close(); else open(a);
      return;
    }
    if (pop && !pop.contains(e.target)) close();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
})();
</script>

<?php include $_SERVER['DOCUMENT_ROOT'] . '/common/footer.php'; ?>

/* 臺灣閱讀、自查與離線輸出共用資料；禁止退回未查核原作。 */
(function () {
  'use strict';
  function taipeiToday(now = new Date()) {
    return new Intl.DateTimeFormat('sv-SE', {timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit'}).format(now);
  }
  // 原生JSON.parse會留下重複欄位的最後值；先解析語法，再逐層拒絕重複鍵。
  function parseRuntimeJson(raw) {
    if (typeof raw !== 'string') throw Error('閱讀資料必須為JSON文字');
    const data = JSON.parse(raw, (_key, value) => {
      if (typeof value === 'number' && !Number.isFinite(value)) throw Error('JSON不接受非有限數值');
      return value;
    });
    const stack = [];
    for (let i = 0; i < raw.length;) {
      const char = raw[i];
      if (char === '"') {
        const start = i++;
        while (i < raw.length) {
          if (raw[i] === '\\') { i += 2; continue; }
          if (raw[i++] === '"') break;
        }
        let next = i;
        while (next < raw.length && /[ \t\r\n]/.test(raw[next])) next++;
        if (raw[next] === ':') {
          const key = JSON.parse(raw.slice(start, i));
          const keys = stack[stack.length - 1];
          if (!(keys instanceof Set) || keys.has(key)) throw Error('JSON欄位重複或物件結構錯誤');
          keys.add(key);
        }
      } else {
        if (char === '{') stack.push(new Set());
        else if (char === '[') stack.push(null);
        else if (char === '}' || char === ']') stack.pop();
        i++;
      }
    }
    return data;
  }
  function validate(data, today = taipeiToday()) {
    const fail = message => { throw Error(message); };
    const obj = (v, label) => v !== null && typeof v === 'object' && !Array.isArray(v) ? v : fail(label + '須為物件');
    const text = (v, label) => typeof v === 'string' && v.trim() ? v : fail(label + '須為非空白文字');
    const array = (v, label) => Array.isArray(v) && v.length ? v : fail(label + '須為非空陣列');
    const iso = (v, label) => {
      if (typeof v !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v) || Number(v.slice(0, 4)) < 1) fail(label + '日期格式錯誤');
      const parsed = new Date(v + 'T00:00:00Z');
      if (!Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== v) fail(label + '日期不存在');
      return v;
    };
    const checked = (v, label) => iso(v, label) <= today ? v : fail(label + '不得在未來');
    const window = (first, last, label) => {
      checked(first, label); iso(last, label);
      if (last < first || last < today) fail(label + '複查日期早於查核日或已逾期');
    };
    iso(today, '目前'); obj(data, '臺灣資料');
    if (data.schema_version !== 1 || data.locale !== 'zh-TW' || data.jurisdiction !== 'TW') fail('臺灣資料版本或地區錯誤');
    text(data.title, '標題'); text(data.scope, '適用範圍');
    window(data.updated_at, data.review_due_at, '資料集');
    const sources = new Map();
    for (const s of array(data.sources, '來源')) {
      obj(s, '來源'); text(s.id, '來源ID');
      if (!/^[a-z][a-z0-9_]*$/.test(s.id) || sources.has(s.id)) fail('來源ID格式錯誤或重複');
      text(s.title, '來源標題'); text(s.supports, '來源可佐證內容'); text(s.url, '來源網址');
      if (!s.url.startsWith('https://') || /[\s\\\x00-\x1f\x7f]/.test(s.url) || /%(?![a-fA-F0-9]{2})/.test(s.url)) fail('來源網址格式錯誤');
      // 先檢查原始authority，避免URL解析器自動修補缺少主機的字串。
      const authority = s.url.slice(8).split(/[/?#]/, 1)[0];
      if (!/^[a-zA-Z0-9.-]+(?::\d{1,5})?$/.test(authority)) fail('來源須有完整網域且不能含帳號密碼');
      const u = new URL(s.url);
      if (u.protocol !== 'https:' || u.username || u.password || u.hostname.split('.').length < 2 || !u.hostname.split('.').every(label => /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$/.test(label)) || (u.port && (Number(u.port) < 1 || Number(u.port) > 65535))) fail('來源網址結構錯誤');
      checked(s.accessed_at, '來源查閱');
      if (s.accessed_at > data.updated_at || (s.published_at !== null && s.published_at !== undefined && iso(s.published_at, '來源發布') > s.accessed_at)) fail('來源日期順序錯誤');
      sources.set(s.id, s);
    }
    const readerSourceTitles = obj(data.reader_source_titles || {}, '讀者來源標題');
    for (const [id, title] of Object.entries(readerSourceTitles)) {
      if (!sources.has(id)) fail('讀者來源標題引用未登錄的來源ID');
      text(title, '讀者來源標題');
    }
    const ids = new Set();
    for (const e of array(data.items, '閱讀條目')) {
      obj(e, '條目'); text(e.id, '條目ID');
      if (!/^TW-(?:NAV-\d{3}|\d{2}-\d{3})$/.test(e.id) || ids.has(e.id) || e.review_status !== 'source_checked') fail('條目ID錯誤、重複或尚未核對');
      ids.add(e.id);
      for (const key of ['title', 'body', 'limits', 'question']) text(e[key], key);
      window(e.reviewed_at, e.review_due_at, e.id);
      if (e.reviewed_at > data.updated_at) fail('條目查核日晚於資料更新日');
      const refs = array(e.source_ids, '條目來源ID');
      if (refs.some(id => typeof id !== 'string' || !sources.has(id)) || new Set(refs).size !== refs.length) fail('條目來源未登錄或重複');
      if (refs.some(id => sources.get(id).accessed_at > e.reviewed_at)) fail('條目查核早於來源查閱');
      const rule = obj(e.eligibility, '適用條件');
      if (Object.keys(rule).some(key => !['sex', 'min_age', 'max_age', 'ages', 'family_history'].includes(key))) fail('不認識的適用條件');
      if (Object.hasOwn(rule, 'sex') && !['f', 'm'].includes(rule.sex)) fail('方案對象分類錯誤');
      if (Object.hasOwn(rule, 'family_history') && typeof rule.family_history !== 'boolean') fail('家族史必須為布林值');
      for (const key of ['min_age', 'max_age']) if (Object.hasOwn(rule, key) && (!Number.isInteger(rule[key]) || rule[key] < 0 || rule[key] > 120)) fail('年齡須為0至120的整數');
      const low = rule.min_age ?? 0, high = rule.max_age ?? 120;
      if (low > high) fail('年齡區間倒置');
      if (Object.hasOwn(rule, 'ages')) {
        const ages = array(rule.ages, '指定年齡');
        if (ages.some(age => !Number.isInteger(age) || age < low || age > high) || new Set(ages).size !== ages.length) fail('指定年齡錯誤或重複');
      }
    }
    return data;
  }
  function decodeTarget(hash) {
    try {
      const id = decodeURIComponent(hash.slice(1));
      return /^TW-(?:NAV-\d{3}|\d{2}-\d{3})$/.test(id) ? id : null;
    } catch (_) { return null; }
  }
  // 本專案正文格式只接受段落、二級標題與HTTPS來源連結清單，不執行原始HTML。
  function markdownSegments(raw, stripBullet = false) {
    let line = raw.trim();
    if (stripBullet) line = line.replace(/^[-*]\s+/, '');
    const segments = [];
    let outputCursor = 0;
    let searchCursor = 0;
    let links = 0;
    while (searchCursor < line.length) {
      const start = line.indexOf('[', searchCursor);
      if (start < 0) break;
      const labelEnd = line.indexOf('](', start + 1);
      if (labelEnd < 0) { searchCursor = start + 1; continue; }
      const label = line.slice(start + 1, labelEnd);
      const urlStart = labelEnd + 2;
      if (!label) { searchCursor = start + 1; continue; }
      let urlEnd = urlStart;
      let parentheses = 0;
      let invalid = false;
      while (urlEnd < line.length) {
        const char = line[urlEnd];
        if (/\s/.test(char) || char === '<' || char === '>') { invalid = true; break; }
        if (char === '(') parentheses++;
        else if (char === ')') {
          if (parentheses === 0) break;
          parentheses--;
        }
        urlEnd++;
      }
      if (invalid || urlEnd >= line.length || line[urlEnd] !== ')' || parentheses) { searchCursor = start + 1; continue; }
      if (start > outputCursor) segments.push({text: line.slice(outputCursor, start)});
      const destination = line.slice(urlStart, urlEnd);
      const segment = {text: label};
      if (destination.startsWith('https://')) segment.url = destination;
      else {
        const target = !destination.startsWith('/') && /^(?:\.\.?\/)*[A-Za-z0-9_./-]+\.md$/.test(destination);
        const targetId = /(TW-(?:NAV-\d{3}|\d{2}-\d{3}))\.md$/.exec(destination);
        if (target && targetId) segment.href = '#' + targetId[1];
      }
      segments.push(segment);
      links++;
      outputCursor = urlEnd + 1;
      searchCursor = urlEnd + 1;
    }
    if (!links) return null;
    if (outputCursor < line.length) segments.push({text: line.slice(outputCursor)});
    return segments;
  }
  function bodyBlocks(entry) {
    if (!entry.target_path) return [{tag: 'p', text: entry.body}];
    const blocks = [];
    for (const chunk of entry.body.trim().replace(/([^\n])\n(?=## )/g, '$1\n\n').split(/\n\s*\n/)) {
      if (chunk === '# ' + entry.title || chunk === '<!-- TW-ID: ' + entry.id + ' -->') continue;
      if (chunk.startsWith('## ') && !chunk.includes('\n')) {
        blocks.push({tag: 'h3', text: chunk.slice(3)}); continue;
      }
      const lines = chunk.split(/\r\n?|\n/);
      const rows = lines.map(line => /^[-*]\s+/.test(line.trim()) ? markdownSegments(line, true) : null);
      const parsedRows = rows.length && rows.every(Boolean) ? rows : [markdownSegments(chunk)];
      if (parsedRows.length && parsedRows.every(Boolean)) {
        for (const segments of parsedRows) {
          const links = segments.filter(segment => segment.url || segment.href);
          if (segments.length === 1 && !links.length) blocks.push({tag: 'p', text: segments[0].text});
          else if (links.length === 1 && segments[0] === links[0]) {
            const block = {tag: 'p', text: links[0].text};
            if (links[0].url) block.url = links[0].url;
            if (links[0].href) block.href = links[0].href;
            const suffix = segments.slice(1).map(segment => segment.text).join('');
            if (suffix) block.suffix = suffix;
            blocks.push(block);
          } else {
            blocks.push({tag: 'p', text: segments.map(segment => segment.text).join(''), segments});
          }
        }
      } else blocks.push({tag: 'p', text: chunk});
    }
    return blocks;
  }
  // Node與瀏覽器測試同一個實際驗證函式；不複製測試專用版本。
  if (typeof module === 'object' && module.exports) {
    module.exports = {validate, taipeiToday, decodeTarget, parseRuntimeJson, bodyBlocks};
    return;
  }
  // 僅相容本repo舊原作書籤；不接受任意外站或查詢參數重定向。
  const legacy = /^#e-([1-9]|[12]\d|3[0-4])-([1-9]\d{0,2})$/.test(location.hash);
  if (legacy && /^https?:$/.test(location.protocol)) {
    location.replace('source.html' + location.hash);
    return;
  }
  const answers = new Map();
  const byId = id => document.getElementById(id);
  let catalog;
  let forcedTarget = null;
  function eligible(rule, profile) {
    if (profile.sex && rule.sex && profile.sex !== rule.sex) return false;
    if (profile.age !== null) {
      if (rule.min_age !== undefined && profile.age < rule.min_age) return false;
      if (rule.max_age !== undefined && profile.age > rule.max_age) return false;
      if (rule.ages && !rule.ages.includes(profile.age)) return false;
    }
    if (rule.family_history && profile.family === 'n') return false;
    return true;
  }
  function node(tag, text, cls) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  function appendInline(parent, text) {
    const value = String(text ?? '');
    const emphasis = /\*\*([^*\n]+)\*\*/g;
    let cursor = 0, match;
    while ((match = emphasis.exec(value)) !== null) {
      if (match.index > cursor) parent.append(document.createTextNode(value.slice(cursor, match.index)));
      parent.append(node('strong', match[1]));
      cursor = emphasis.lastIndex;
    }
    if (cursor < value.length) parent.append(document.createTextNode(value.slice(cursor)));
  }
  function render() {
    if (!catalog) return;
    try { validate(catalog); } catch (error) { showFailure(error); return; }
    const rawAge = byId('age').value;
    const age = rawAge === '' ? null : Number(rawAge);
    if (age !== null && (!Number.isInteger(age) || age < 0 || age > 120)) {
      byId('status').textContent = '請填寫0至120的整數年齡，或留白；不會依無效年齡判定資格。';
      byId('cards').replaceChildren(); return;
    }
    const profile = {age, sex: byId('sex').value, family: byId('family').value};
    const q = byId('q').value.trim().toLocaleLowerCase('zh-TW');
    const today = taipeiToday();
    const matches = catalog.items.filter(e => eligible(e.eligibility, profile) && `${e.title} ${e.body} ${e.limits}`.toLocaleLowerCase('zh-TW').includes(q));
    const forcedEntry = forcedTarget ? catalog.items.find(e => e.id === forcedTarget) : null;
    const rows = [...matches];
    if (forcedEntry && !rows.some(e => e.id === forcedEntry.id)) rows.push(forcedEntry);
    const container = byId('cards'); container.replaceChildren();
    for (const e of rows) {
      const article = node('article', undefined, 'q'); article.id = e.id; article.dataset.id = e.id;
      article.append(node('h2', e.title));
      for (const block of bodyBlocks(e)) {
        const part = node(block.tag);
        if (block.segments) {
          for (const segment of block.segments) {
            if (segment.url || segment.href) {
              const link = node('a'); link.href = segment.url || segment.href;
              if (segment.url) link.rel = 'noopener noreferrer';
              appendInline(link, segment.text); part.append(link);
            } else appendInline(part, segment.text);
          }
        } else if (block.url || block.href) {
          const link = node('a'); link.href = block.url || block.href; if (block.url) link.rel = 'noopener noreferrer'; appendInline(link, block.text); part.append(link);
          if (block.suffix) appendInline(part, block.suffix);
        } else appendInline(part, block.text);
        article.append(part);
      }
      const limits = node('p'); appendInline(limits, e.limits); article.append(limits);
      const due = today >= e.review_due_at;
      article.append(node('p', `內容最後確認日期：${e.reviewed_at}；建議再次確認日期：${e.review_due_at}${due ? '。已到再次確認日期，採取行動前請向主管機關或服務單位確認最新資訊。' : '。'}`, 'meta'));
      const refs = node('p', '依據：');
      for (const id of e.source_ids) {
        const s = catalog.sources.find(x => x.id === id);
        const title = catalog.reader_source_titles?.[id] ?? s.title;
        const a = node('a', title);
        a.href = s.url; a.rel = 'noopener noreferrer'; refs.append(a, document.createTextNode(' '));
      }
      article.append(refs);
      if (document.body.dataset.view === 'selfcheck') {
        article.append(node('p', e.question));
        const controls = node('div', undefined, 'seg'); controls.setAttribute('role', 'group'); controls.setAttribute('aria-label', e.title);
        for (const [value, label] of [['yes', '已瞭解'], ['no', '需要再確認']]) {
          const button = node('button', label, value); button.type = 'button'; button.setAttribute('aria-pressed', String(answers.get(e.id) === value));
          button.addEventListener('click', () => {
            answers.set(e.id, value);
            for (const b of controls.children) b.setAttribute('aria-pressed', String(b === button));
          }); controls.append(button);
        }
        article.append(controls);
      }
      container.append(article);
    }
    const forcedMessage = forcedEntry && !matches.some(e => e.id === forcedEntry.id)
      ? ` 已直接顯示你開啟的站內文章「${forcedEntry.title}」；這不代表該文章符合目前篩選條件或個人資格。`
      : '';
    byId('status').textContent = `找到 ${matches.length} 篇符合條件的文章。未填的條件不代表符合個人資格。${forcedMessage}`;
    if (!rows.length) container.append(node('p', '目前沒有符合條件的文章；可能是搜尋字詞不合，也可能尚無該主題的臺灣指引。請調整搜尋或從章節目錄瀏覽。'));
  }
  function showFailure(error) {
    catalog = null; answers.clear();
    byId('cards').replaceChildren();
    console.error('臺灣版文章載入失敗', error);
    byId('status').textContent = error.message.includes('複查日期早於查核日或已逾期')
      ? '閱讀資料已到再次確認日期，目前無法顯示；請向主管機關或服務單位確認最新資訊。'
      : '文章目前無法載入，請稍後再試。';
    byId('status').className = 'error';
    window.TWRuntime.failed = true; window.TWRuntime.ready = false;
  }
  async function load() {
    try {
      const response = window.__TW_RUNTIME__ ? null : await fetch('localization/tw-edition/runtime.json', {cache: 'no-cache'});
      if (response && !response.ok) throw Error(`HTTP ${response.status}`);
      catalog = validate(window.__TW_RUNTIME__ || parseRuntimeJson(await response.text()));
      byId('scope').textContent = catalog.scope;
      forcedTarget = null;
      for (const id of ['age', 'sex', 'family', 'q']) byId(id).addEventListener('input', () => { forcedTarget = null; render(); });
      byId('cards').addEventListener('click', event => {
        const link = event.target.closest?.('a[href^="#TW-"]');
        if (!link) return;
        const target = decodeTarget(link.hash);
        if (!target || !catalog.items.some(e => e.id === target)) return;
        event.preventDefault();
        forcedTarget = target;
        render();
        if (location.hash === '#' + target) byId(target)?.scrollIntoView();
        else location.hash = target;
      });
      byId('reset').addEventListener('click', () => {
        for (const id of ['age', 'sex', 'family', 'q']) byId(id).value = '';
        answers.clear(); forcedTarget = null; render();
      });
      render(); window.TWRuntime.ready = !!catalog;
      document.addEventListener('visibilitychange', () => { if (!document.hidden && catalog) render(); });
      const target = decodeTarget(location.hash);
      if (target) document.getElementById(target)?.scrollIntoView();
    } catch (error) {
      showFailure(error);
    }
  }
  window.TWRuntime = {eligible, validate, ready: false, failed: false};
  load();
})();

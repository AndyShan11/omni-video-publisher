# 5-Platform Live DOM & Automation Playbook

Verified DOM selectors, React/Vue/ProseMirror/Polymer state-injection snippets, history style-clone readers, cover upload flows, and publish checks for **all 5 platforms** using `chrome-devtools` MCP (`evaluate_script`, `upload_file`, `fill`, `type_text`, `click`, `take_snapshot`, `take_screenshot`).

---

## 0. Account History Style-Clone Readers (Read-Only)

Use these snippets when the user supplies **only a video** (no `copy.md`) or asks to **"match my account's previous titles, episode numbers, descriptions, and tags"**. Always `navigate_page` to the platform's content management page first, wait for the list to render, then run `evaluate_script`:

### 小红书 History Reader (`https://creator.xiaohongshu.com/new/note-manager`)
```js
() => {
  const account = (document.querySelector('[class*="user-name"], [class*="account"], .name')?.innerText || '').trim();
  const titles = Array.from(document.querySelectorAll('.note-item .title, [class*="note"] [class*="title"], a[class*="title"]'))
    .map(el => (el.innerText || '').trim())
    .filter(t => t.length >= 2)
    .slice(0, 6);
  return { platform: 'xhs', account, recent_titles: [...new Set(titles)].slice(0, 5) };
}
```

### 抖音 History Reader (`https://creator.douyin.com/creator-micro/content/manage?tab=works`)
```js
() => {
  const account = (document.querySelector('[class*="user-name"], [class*="nickname"]')?.innerText || '').trim();
  const items = Array.from(document.querySelectorAll('[class*="info-title"], [class*="video-card"] [class*="title"], [class*="card-title"]'))
    .map(el => (el.innerText || '').trim())
    .filter(t => t.length >= 2)
    .slice(0, 8);
  return { platform: 'douyin', account, recent_titles: [...new Set(items)].slice(0, 5) };
}
```

### B站 History Reader (`https://member.bilibili.com/platform/upload-manager/article`)
```js
() => {
  const account = (document.querySelector('.name, .user-name, [class*="uname"]')?.innerText || '').trim();
  const items = Array.from(document.querySelectorAll('.article-list-item, .bcc-card, [class*="article-card"]'))
    .slice(0, 6)
    .map(card => ({
      title: (card.querySelector('.name, a[title], [class*="title"]')?.innerText || '').trim(),
      meta: (card.innerText || '').replace(/\s+/g, ' ').slice(0, 140),
    }))
    .filter(x => x.title);
  return { platform: 'bilibili', account, recent_works: items.slice(0, 5) };
}
```

Use the returned titles & series structure (e.g. `【Series｜Topic 05】` → `【Series｜Topic 06】`, hashtags, tone, collection) to generate a structured `copy.md` before running `scripts/prepare_package.py`.

---

## 1. 小红书 (Xiaohongshu Creator Studio)

- **Upload URL**: `https://creator.xiaohongshu.com/publish/publish`
- **Manage URL**: `https://creator.xiaohongshu.com/new/note-manager`

### Upload & Metadata
1. `upload_file` `_Share.mp4` (or master if ≤ 55 MB) onto `button "选择文件"`.
2. Poll via `evaluate_script` until `document.body.innerText.includes('检测为高清视频')` (or upload progress finishes).
3. Fill Title (`≤ 20` chars) via `input[placeholder*="填写标题"]` (native value setter or MCP `fill`).
4. Focus `.tiptap.ProseMirror` and insert URL-free body via `document.execCommand('selectAll')` + `document.execCommand('insertText', false, body)`.
5. Add clickable `[话题]` chips: for each tag, call `document.execCommand('insertText', false, ' #' + tag)`, sleep `700ms`, and click `#creator-editor-topic-container .item`.

### Safe Switch Helper (Originality `原创声明` — Never Toggle `PK封面`!)
```js
function findSwitchForLabel(labelText) {
  const el = Array.from(document.querySelectorAll('span, div, p'))
    .find(e => e.children.length === 0 && (e.textContent || '').trim() === labelText);
  if (!el) return null;
  let cur = el.parentElement;
  for (let i = 0; i < 5 && cur; i++) {
    const sw = cur.querySelector('.d-switch-simulator');
    if (sw && cur.querySelectorAll('.d-switch-simulator').length === 1) return sw;
    cur = cur.parentElement;
  }
  return null;
}
```
If toggling `原创声明`, wait `600ms`, locate the agreement modal containing `'笔记完成原创声明后'`, click `.d-checkbox-simulator`, wait `300ms`, and click `button` `'声明原创'`.

### Cover (`3:4`) & Publish
1. Click `.cover-edit-entry` → `take_snapshot` → `upload_file` `cover-3x4.jpg` onto `button "上传封面图片"` → click `完成`.
2. Wait until `封面效果评估通过` appears (`~2–3s`).
3. `take_snapshot` and click `发布` (or `暂存离开` for draft) using MCP `click` on its snapshot `uid`.

---

## 2. B站 (Bilibili Creator Center)

- **Upload URL**: `https://member.bilibili.com/platform/upload/video/frame`
- **Edit URL**: `https://member.bilibili.com/platform/upload/video/frame?type=edit&version=new&bvid=<BVID>`
- **Manage URL**: `https://member.bilibili.com/platform/upload-manager/article`

### Upload & Metadata
1. `upload_file` master `.mp4` onto **`"上传视频"`** (never bottom hidden `button "选择文件"`).
2. **Overwrite Title (`≤ 80` chars) via Native Value Setter** (raw `fill` appends to filename!):
   ```js
   (title) => {
     const inp = document.querySelector('input[placeholder="请输入稿件标题"]');
     const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
     setter.call(inp, title);
     inp.dispatchEvent(new Event('input', { bubbles: true }));
     inp.dispatchEvent(new Event('change', { bubbles: true }));
     return inp.value;
   }
   ```
3. **Description (`.ql-editor`, Clean `<p>` Lines)**:
   ```js
   (lines) => {
     const ed = document.querySelector('.ql-editor[contenteditable="true"]');
     ed.innerHTML = lines.map(l => '<p>' + (l || '<br>') + '</p>').join('');
     ed.dispatchEvent(new Event('input', { bubbles: true }));
   }
   ```
4. **Partition (`分区`)**:
   ```js
   async (partitionName) => {
     const sleep = ms => new Promise(r => setTimeout(r, ms));
     document.querySelector('.select-controller')?.click();
     await sleep(350);
     const opt = Array.from(document.querySelectorAll('.drop-list-v2-item'))
       .find(i => (i.textContent || '').trim() === partitionName);
     opt?.click();
     return Boolean(opt);
   }
   ```
5. **Scrub Bogus Auto-Tags & Add Real Tags (Cap 10)**:
   - Remove unwanted auto-generated tags (`REACTION`, `电视剧`, `影视剪辑`, `声优`, `配音`, `自用`, `记录`, `生活记录`, `爱情`) by dispatching `new MouseEvent('click', { bubbles: true })` on `.label-item-v2-close, .close, svg, i, .bcc-iconfont` inside `.label-item-v2-container`.
   - Type custom tags into `input[placeholder*="按回车键Enter创建标签"]` + dispatch `Enter` keydown/keyup, or click recommended chips / campaign topic.

### Cover (`4:3` or `16:9`) & Submit
1. Click leaf `'添加封面'` (or `span.edit-text` in edit mode) → click `'上传封面'` tab → expose image `<input type="file" accept*="image">` with `aria-label="BILI_COVER_INPUT_0"` (visible `60x24` fixed overlay).
2. `take_snapshot` → `upload_file` `cover-4x3.jpg` (or `cover-16x9.jpg`) onto `BILI_COVER_INPUT_0` → click `'完成'` → wait `1.6s`.
3. Scroll `立即投稿` into view (`scrollIntoView({ block: 'center' })`) → click → verify `稿件投递成功`.
4. **Zero-CAPTCHA Video Swap**: To replace a video without triggering Bilibili's delete CAPTCHA, open `?type=edit&version=new&bvid=<BVID>`, click `'更换视频'`, and call `upload_file` directly onto the modal's `button "确定"`.

---

## 3. 抖音 (Douyin Creator Studio)

- **Upload URL**: `https://creator.douyin.com/creator-micro/content/upload`
- **Manage URL**: `https://creator.douyin.com/creator-micro/content/manage?tab=works`

### Upload & Metadata
1. `upload_file` master `.mp4` onto `button "选择文件"`.
2. Fill Title (`≤ 30` chars) via MCP `fill` on `textbox "填写作品标题，为作品获得更多流量"`.
3. Click the DraftJS description editor and call MCP `type_text` with the URL-free body + `#tag1 #tag2 #tag3 ` (**trailing space after each hashtag** converts it into a clickable topic chip).

### Bulletproof `3:4` Cover Upload (Avoids Hidden Input & Blank Cover Bug!)
```js
async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const okTip = Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === '我知道了');
  if (okTip) { okTip.click(); await sleep(200); }
  const cards = Array.from(document.querySelectorAll('div'))
    .filter(d => d.children.length === 0 && (d.textContent || '').trim() === '选择封面');
  if (cards[0]) {
    cards[0].click();
  } else {
    const lbl = Array.from(document.querySelectorAll('div, span'))
      .find(e => e.children.length === 0 && (e.textContent || '').trim() === '竖封面3:4');
    if (lbl) (lbl.parentElement.querySelector('img, [class*="cover"]') || lbl.parentElement).click();
  }
  await sleep(850);
  const upTab = Array.from(document.querySelectorAll('div, span, button'))
    .find(el => el.children.length === 0 && (el.textContent || '').trim() === '上传封面');
  if (upTab) upTab.click();
  await sleep(600);
  let found = false;
  for (const inp of Array.from(document.querySelectorAll('input[type="file"].semi-upload-hidden-input'))) {
    const pText = (inp.parentElement?.innerText || '') + (inp.parentElement?.parentElement?.innerText || '');
    if (pText.includes('点击上传文件') || pText.includes('拖拽文件到这里')) {
      inp.style.display = 'block'; inp.style.visibility = 'visible'; inp.style.opacity = '1';
      inp.style.width = '60px'; inp.style.height = '24px'; inp.style.position = 'fixed';
      inp.style.top = '10px'; inp.style.left = '10px'; inp.style.zIndex = '999999';
      inp.setAttribute('aria-label', 'DY_COVER_REAL');
      found = true;
      break;
    }
  }
  return { found };
}
```
1. `take_snapshot` → `upload_file` `cover-3x4.jpg` onto `DY_COVER_REAL`.
2. `select_page` + `take_screenshot` to verify cover rendered inside the modal preview.
3. Click `完成` → **wait until `[role="dialog"]` disappears PLUS `1.8s`** → scroll & click `发布` (or `存草稿`).
4. Post-publish: screenshot `content/manage?tab=works` to confirm no black cover frame (if black, fix via `编辑作品`).

---

## 4. X / Twitter (`x.com/compose/post`)

- **Compose URL**: `https://x.com/compose/post` (or `https://x.com/home`)
- **Profile Verification URL**: Click `[data-testid="AppTabBar_Profile_Link"]` after posting.

### Step-by-Step DOM Flow
1. **Verify Logged In**: Confirm `[data-testid="tweetTextarea_0"]` is present and no `/i/flow/login` redirect occurred.
2. **Expose & Upload Video (`input[data-testid="fileInput"]`)**:
   - X keeps `<input data-testid="fileInput" type="file" accept="image/*,video/mp4,video/quicktime">` hidden behind the media button. Expose it cleanly so MCP `upload_file` can target it reliably:
     ```js
     () => {
       const inp = document.querySelector('input[data-testid="fileInput"]');
       if (!inp) return { found: false };
       inp.style.display = 'block'; inp.style.visibility = 'visible'; inp.style.opacity = '1';
       inp.style.width = '60px'; inp.style.height = '24px'; inp.style.position = 'fixed';
       inp.style.top = '10px'; inp.style.left = '10px'; inp.style.zIndex = '999999';
       inp.setAttribute('aria-label', 'X_MEDIA_UPLOAD');
       return { found: true, accept: inp.accept };
     }
     ```
   - `take_snapshot` → `upload_file` video `.mp4` onto `X_MEDIA_UPLOAD`.
3. **Wait for Video Processing to Reach 100%**:
   - Poll via `evaluate_script` until `[data-testid="attachments"]` shows the video thumbnail/player AND the upload status text (`Uploaded (100%)` or no `%` progress bar remains) AND `[data-testid="tweetButton"]` has `disabled === false` and `aria-disabled !== "true"`.
   ```js
   () => {
     const att = document.querySelector('[data-testid="attachments"]');
     const btn = document.querySelector('[data-testid="tweetButton"], [data-testid="tweetButtonInline"]');
     const txt = att ? att.innerText : '';
     const uploading = /\d+%/.test(txt) && !txt.includes('100%');
     const err = document.querySelector('[data-testid="toast"]')?.innerText || '';
     return {
       hasAttachment: Boolean(att),
       attachmentText: txt.slice(0, 120),
       uploading,
       postEnabled: Boolean(btn && !btn.disabled && btn.getAttribute('aria-disabled') !== 'true'),
       toast: err
     };
   }
   ```
4. **Enter Post Copy (DraftJS-Safe Input)**:
   - Click `[data-testid="tweetTextarea_0"]` via MCP `click`, then use MCP `type_text` (best reliability with X's DraftJS state; avoids React ignoring raw `innerText` mutations!).
   - Alternative multi-line clipboard-paste injection via `evaluate_script` if text contains complex Unicode/newlines:
     ```js
     (text, idx = 0) => {
       const box = document.querySelector(`[data-testid="tweetTextarea_${idx}"] [contenteditable="true"]`)
         || document.querySelector(`[data-testid="tweetTextarea_${idx}"]`);
       if (!box) return false;
       box.focus();
       const dt = new DataTransfer();
       dt.setData('text/plain', text);
       box.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
       return true;
     }
     ```
   - Verify character counter is NOT red/negative before proceeding!
5. **Optional Thread Replies (`x_thread_replies`)**:
   - For each reply `i = 1..k`: click `[data-testid="addButton"]`, wait `400ms`, paste/type reply text into `[data-testid="tweetTextarea_${i}"]`.
6. **Publish (or Stop at Draft)**:
   - Unless draft mode was requested, click `[data-testid="tweetButton"]` (or `[data-testid="tweetButtonInline"]`).
   - Wait `3s` for the `"Your post was sent"` toast (with optional `"View"` link to capture the exact `https://x.com/<user>/status/<id>` URL!).

---

## 5. YouTube / YouTube Shorts (`studio.youtube.com`)

- **Studio URL**: `https://studio.youtube.com`
- **Upload Trigger**: Direct shortcut `https://studio.youtube.com/channel/UC.../videos/upload?d=ud` OR click **Create** (`#create-icon`) → **Upload videos** (`#text-item-0`).

### Step-by-Step DOM Flow (Polymer / Custom Elements)
> **Note**: YouTube Studio renders forms inside Polymer custom elements (`ytcp-uploads-dialog`, `ytcp-social-suggestion-input`). Standard `document.querySelector` reaches light-DOM `#textbox` nodes cleanly; always check both English and Chinese button labels (`Create`/`创建`, `Upload videos`/`上传视频`, `Next`/`继续`, `Publish`/`发布`, `Save`/`保存`).

1. **Open Upload Modal & Expose File Input**:
   ```js
   async () => {
     const sleep = ms => new Promise(r => setTimeout(r, ms));
     let inp = document.querySelector('input[type="file"][name="Filedata"]');
     if (!inp) {
       const createBtn = document.querySelector('#create-icon')
         || Array.from(document.querySelectorAll('ytcp-button, button'))
              .find(b => /^(create|创建)$/i.test((b.innerText || '').trim()));
       createBtn?.click();
       await sleep(600);
       const upItem = document.querySelector('#text-item-0')
         || Array.from(document.querySelectorAll('tp-yt-paper-item, ytcp-ve'))
              .find(el => /upload videos|上传视频/i.test(el.innerText || ''));
       upItem?.click();
       await sleep(900);
       inp = document.querySelector('input[type="file"][name="Filedata"]');
     }
     if (!inp) return { found: false };
     inp.style.display = 'block'; inp.style.visibility = 'visible'; inp.style.opacity = '1';
     inp.style.width = '60px'; inp.style.height = '24px'; inp.style.position = 'fixed';
     inp.style.top = '10px'; inp.style.left = '10px'; inp.style.zIndex = '999999';
     inp.setAttribute('aria-label', 'YT_VIDEO_UPLOAD');
     return { found: true };
   }
   ```
   - `take_snapshot` → `upload_file` master `.mp4` onto `YT_VIDEO_UPLOAD`.
2. **Wait for Details Form & Set Title (`≤ 100`) + Description (`≤ 5000`) + Audience (`NOT_MFK`)**:
   ```js
   async ({ title, description, tags, madeForKids = false }) => {
     const sleep = ms => new Promise(r => setTimeout(r, ms));
     const setEditable = (el, val) => {
       el.focus();
       document.execCommand('selectAll', false, null);
       document.execCommand('delete', false, null);
       document.execCommand('insertText', false, val);
       el.dispatchEvent(new Event('input', { bubbles: true }));
     };
     const titleBox = document.querySelector('#title-textarea #textbox');
     const descBox = document.querySelector('#description-textarea #textbox');
     if (!titleBox || !descBox) return { ready: false };
     setEditable(titleBox, title);
     await sleep(250);
     setEditable(descBox, description);
     await sleep(250);
     // Mandatory Audience selection
     const radioName = madeForKids ? 'VIDEO_MADE_FOR_KIDS_MFK' : 'VIDEO_MADE_FOR_KIDS_NOT_MFK';
     const radio = document.querySelector(`tp-yt-paper-radio-button[name="${radioName}"]`);
     radio?.click();
     await sleep(250);
     // Optional Tags under Show more
     if (tags && tags.length) {
       const moreBtn = document.querySelector('#toggle-button');
       if (moreBtn && /show more|展开/i.test(moreBtn.innerText || '')) {
         moreBtn.click();
         await sleep(500);
       }
       const tagInp = document.querySelector('#tags-container input#text-input, input[aria-label="Tags"], input[aria-label="标签"]');
       if (tagInp) {
         tagInp.focus();
         const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
         setter.call(tagInp, tags.join(', ') + ',');
         tagInp.dispatchEvent(new Event('input', { bubbles: true }));
         tagInp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true }));
       }
     }
     const link = document.querySelector('a.style-scope.ytcp-video-info')?.href || '';
     return { ready: true, videoUrl: link, hasCustomThumbInput: Boolean(document.querySelector('input#file-loader')) };
   }
   ```
3. **Custom `16:9` Thumbnail (Non-Shorts / Enabled Accounts Only)**:
   - Check if `input#file-loader` inside `ytcp-video-thumbnail-editor` exists and is not disabled (YouTube Studio web disables custom thumbnail upload on Shorts — skip gracefully when disabled).
   - If enabled, expose `input#file-loader` with `aria-label="YT_THUMB_UPLOAD"`, `take_snapshot`, and call `upload_file` with `cover-16x9.jpg` (`≤ 2 MB`).
4. **Advance Steps → Visibility → Publish / Save**:
   - Click `#next-button` three times (Details → Video elements → Checks → Visibility), sleeping `600ms` between clicks.
   - Wait until upload percentage completes (check `.progress-label` in footer — must say `Checks complete` / `Finished processing` / `上传完成` / `检查已完成`, never mid-upload!).
   - Select visibility radio:
     - Public: `tp-yt-paper-radio-button[name="PUBLIC"]`
     - Unlisted: `tp-yt-paper-radio-button[name="UNLISTED"]`
     - Private: `tp-yt-paper-radio-button[name="PRIVATE"]`
     - Schedule: click `#second-container-expand-button` / `tp-yt-paper-radio-button[name="SCHEDULE"]` and fill date/time inputs.
   - Click `#done-button` (`Publish` / `Save` / `发布` / `保存`).
   - Capture final URL (`https://youtu.be/<ID>` or `https://youtube.com/shorts/<ID>`) from the confirmation dialog and take a verification screenshot!

/* School use-case videos on /schools/: one long video per app, newest first within an app, in the page's app order.
   Reads videos.json (the channel's uploads matched to apps; social-publisher's src/site/sync.py on ame4, hourly and
   after each YouTube post), so a new school video shows up here once it is posted, with no site change. A video is
   picked when its title matches the app's pattern (a general tour never stands in for a school one). The page's own
   cards stay if the list can't be loaded. A tap loads YouTube's privacy-enhanced player; nothing loads from YouTube
   before that except the thumbnail. */
(function () {
  const grid = document.querySelector('[data-school-videos]');
  if (!grid) return;
  const apps = [
    { app: '826575958', name: 'Visual Talker', icon: '/images/icon-826575958.jpg', match: /school|classroom/i },
    { app: '440280028', name: 'Visual Cue', icon: '/images/icon-440280028.jpg', match: /school|classroom/i },
    { app: '384838619', name: 'MagLetters', icon: '/images/icon-384838619.jpg', match: /literacy|school|classroom/i },
    { app: '429988765', name: 'Big or Small', icon: '/images/icon-429988765.jpg', match: /school|classroom/i },
    { app: '6851183713', name: 'ReasonSeed', icon: '/images/reasonseed/icon.jpg', match: /lesson|classroom|school|teach/i },
  ];

  function play(event) {
    const a = event.currentTarget;
    event.preventDefault();
    const frame = document.createElement('iframe');
    frame.src = `https://www.youtube-nocookie.com/embed/${a.dataset.id}?autoplay=1&rel=0&playsinline=1`;
    frame.title = a.getAttribute('aria-label').replace(/^Play video: /, '');
    frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    frame.allowFullscreen = true;
    const box = document.createElement('div');
    box.className = 'vplayer';
    box.append(frame);
    a.replaceWith(box);
  }

  function card(entry, video) {
    const fig = document.createElement('figure');
    fig.className = 'vcard';
    const head = document.createElement('figcaption');
    const icon = document.createElement('img');
    icon.src = entry.icon; icon.alt = ''; icon.width = 40; icon.height = 40;
    const text = document.createElement('div');
    const name = document.createElement('strong');
    name.textContent = entry.name;
    const use = document.createElement('span');
    use.textContent = video.title.split(' | ')[0];
    text.append(name, use);
    head.append(icon, text);
    const a = document.createElement('a');
    a.className = 'vplayer';
    a.href = `https://www.youtube.com/watch?v=${video.id}`;
    a.dataset.id = video.id;
    a.setAttribute('aria-label', `Play video: ${video.title}`);
    const img = document.createElement('img');
    img.src = `https://i.ytimg.com/vi/${video.id}/hqdefault.jpg`;
    img.alt = ''; img.loading = 'lazy';
    const btn = document.createElement('span');
    btn.className = 'vplay';
    a.append(img, btn);
    a.addEventListener('click', play);
    fig.append(a, head);
    return fig;
  }

  grid.querySelectorAll('a.vplayer').forEach((a) => a.addEventListener('click', play));

  const sources = ['https://publisher.amemobile.ca/media/site/videos.json', 'https://amemobile.ca/videos.json'];
  (async () => {
    for (const url of sources) {
      try {
        const r = await fetch(url, { cache: 'no-cache', signal: AbortSignal.timeout(5000) });
        if (r.ok) return await r.json();
      } catch { /* try the next */ }
    }
    return null;
  })().then((data) => {
    const videos = (data?.videos || []).filter((v) => !v.short);
    const cards = [];
    for (const entry of apps) {
      const mine = videos.filter((v) => v.app === entry.app && entry.match.test(v.title))
        .sort((a, b) => b.published.localeCompare(a.published));
      if (mine.length) cards.push(card(entry, mine[0]));
    }
    if (cards.length >= grid.querySelectorAll('.vcard').length) grid.replaceChildren(...cards);
  }).catch(() => {});
})();

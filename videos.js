/* The app's videos on its page: <section id="videos" data-app="<App Store id or page slug>" hidden></section>.
   Reads videos.json (the YouTube channel's uploads, matched to apps) live from ame4
   (https://publisher.amemobile.ca/media/site/, social-publisher's src/site/sync.py, hourly and after each YouTube
   post), falling back to amemobile.ca's copy, and shows a
   thumbnail for each; a tap loads YouTube's privacy-enhanced player in its place, so nothing loads from YouTube
   until someone presses play. Full tours come first, then Shorts. Stays hidden while an app has no videos.
   Another site (haptic-mind.amemobile.ca) loads this script from amemobile.ca; a [data-videos-body] element inside the
   section, such as its own container, receives the content. data-source overrides where the list comes from. */
(function () {
  const section = document.getElementById('videos');
  if (!section) return;
  const app = section.dataset.app;
  const body = section.querySelector('[data-videos-body]') || section;

  const css = `
#videos .vids{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start}
#videos .long{flex:1 1 520px;min-width:0}
#videos .short{flex:0 1 230px;min-width:180px}
#videos figure{margin:0}
#videos .player{position:relative;display:block;width:100%;padding:0;border:1px solid var(--border,rgba(0,0,0,.12));border-radius:18px;overflow:hidden;background:#000;cursor:pointer;aspect-ratio:16/9}
#videos .short .player{aspect-ratio:9/16}
#videos .player img{width:100%;height:100%;object-fit:cover;display:block;opacity:.92;transition:opacity .2s}
#videos .player:hover img,#videos .player:focus-visible img{opacity:1}
#videos .player:focus-visible{outline:3px solid var(--accent,#3f6fd8);outline-offset:3px}
#videos .play{position:absolute;inset:0;margin:auto;width:68px;height:68px;border-radius:50%;background:rgba(0,0,0,.62);display:grid;place-items:center}
#videos .play::after{content:'';margin-left:6px;border-style:solid;border-width:13px 0 13px 22px;border-color:transparent transparent transparent #fff}
#videos iframe{width:100%;height:100%;border:0;display:block}
#videos figcaption{color:var(--muted,#666);font-size:.9rem;padding-top:8px}
#videos figcaption a{color:inherit;text-decoration:underline}
@media(max-width:560px){#videos .short{flex:1 1 40%;min-width:0}}
@media(prefers-reduced-motion:reduce){#videos .player img{transition:none}}`;

  function card(v) {
    const fig = document.createElement('figure');
    fig.className = v.short ? 'short' : 'long';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'player';
    button.setAttribute('aria-label', `Play video: ${v.title}`);
    const img = document.createElement('img');
    img.src = `https://i.ytimg.com/vi/${v.id}/${v.short ? 'hqdefault' : 'maxresdefault'}.jpg`;
    img.alt = '';
    img.loading = 'lazy';
    img.onerror = () => { img.onerror = null; img.src = `https://i.ytimg.com/vi/${v.id}/hqdefault.jpg`; };
    const play = document.createElement('span');
    play.className = 'play';
    button.append(img, play);
    button.addEventListener('click', () => {
      const frame = document.createElement('iframe');
      frame.src = `https://www.youtube-nocookie.com/embed/${v.id}?autoplay=1&rel=0&playsinline=1`;
      frame.title = v.title;
      frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      frame.allowFullscreen = true;
      button.replaceChildren(frame);
      button.style.cursor = 'auto';
    }, { once: true });
    const caption = document.createElement('figcaption');
    const link = document.createElement('a');
    link.href = `https://www.youtube.com/${v.short ? 'shorts/' : 'watch?v='}${v.id}`;
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = v.short ? 'Short · watch on YouTube ↗' : 'Full tour · watch on YouTube ↗';
    caption.append(link);
    fig.append(button, caption);
    return fig;
  }

  const sources = [section.dataset.source || 'https://publisher.amemobile.ca/media/site/videos.json', 'https://amemobile.ca/videos.json'];
  const load = async () => {
    for (const url of sources) {
      try {
        const r = await fetch(url, { cache: 'no-cache', signal: AbortSignal.timeout(5000) });
        if (r.ok) return await r.json();
      } catch { /* try the next */ }
    }
    return null;
  };
  load()
    .then((data) => {
      const videos = (data?.videos || []).filter((v) => v.app === app);
      if (!videos.length) return;
      videos.sort((a, b) => (a.short - b.short) || b.published.localeCompare(a.published));
      const style = document.createElement('style');
      style.textContent = css;
      document.head.append(style);
      const h2 = document.createElement('h2');
      h2.id = 'watch-title';
      h2.textContent = 'Watch it in action';
      const sub = document.createElement('p');
      sub.className = 'sub';
      sub.textContent = 'A narrated tour of the app and a short clip. Videos play from YouTube when you press play.';
      const grid = document.createElement('div');
      grid.className = 'vids';
      // The main video and one Short; guides, school cuts and the rest are on the channel. The main video is the
      // newest one called a tour, else the first long one (the launch video, which shows the features). The Short is
      // the newest that isn't seasonal.
      const longs = videos.filter((v) => !v.short);
      const main = longs.find((v) => /\btour\b/i.test(v.title)) || longs[longs.length - 1];
      const shorts = videos.filter((v) => v.short);
      const short = shorts.find((v) => !/holiday|christmas|❄️|🎄/i.test(v.title)) || shorts[0];
      [main, short].filter(Boolean).forEach((v) => grid.append(card(v)));
      section.setAttribute('aria-labelledby', 'watch-title');
      body.replaceChildren(h2, sub, grid);
      section.hidden = false;
    })
    .catch(() => {});
})();

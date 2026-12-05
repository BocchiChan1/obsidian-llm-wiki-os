'use strict';

const obsidian = require('obsidian');


const VIEW_TYPE_MEDIA_STUDIO = 'media-studio-player-view';
const SPEED_PRESETS = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.5, 4, 4.5, 5];
const DEFAULT_SCREENSHOT_FOLDER = 'attachments/media-studio';
const PAGE_SIZE = 48;
const SMART_FEED_VAULT_PATH = '.obsidian/plugins/media-studio/smart-feed.json';
const WATCH_EVENTS_VAULT_PATH = '.obsidian/plugins/media-studio/watch-events.jsonl';
const GHOST_RECOMMENDER_PY_REL = '';

function normalizeGhostSmartItem(raw, dismissedSet) {
  if (!raw || typeof raw !== 'object') return null;
  const vid = String(raw.videoId || '').trim();
  if (!/^[A-Za-z0-9_-]{11}$/.test(vid)) return null;
  if (dismissedSet) {
    if (dismissedSet instanceof Set && dismissedSet.has(vid)) return null;
    if (!(dismissedSet instanceof Set) && dismissedSet[vid]) return null;
  }
  const title = String(raw.title || '').trim();
  if (!title) return null;
  const chTitle = String(raw.channelTitle || 'YouTube').trim();
  const dur = Math.max(0, Number(raw.durationSec) || 0);
  const url = String(raw.url || `https://www.youtube.com/watch?v=${vid}`).trim();
  const embedUrl =
    String(raw.embedUrl || '').includes('youtube-nocookie.com/embed/')
      ? String(raw.embedUrl)
      : `https://www.youtube-nocookie.com/embed/${vid}?rel=0&modestbranding=1&enablejsapi=1`;
  const isShort = Boolean(raw.isShort) || (dur > 0 && dur <= 62);
  const rawThumb = String(raw.thumbnail || `https://i.ytimg.com/vi/${vid}/mqdefault.jpg`);
  const cleanThumb =
    typeof fixThumbnailUrl === 'function' ? fixThumbnailUrl(rawThumb, 'youtube', vid, isShort) : rawThumb;
  return {
    id: `ghost:${vid}`,
    guid: url,
    platform: 'youtube',
    subkind: 'youtube',
    videoId: vid,
    videoNo: '',
    clipUid: '',
    channelId: String(raw.channelId || '').trim(),
    channelKey: '',
    channelTitle: chTitle,
    folder: String(raw.categoryLabel || 'AI 추천'),
    feedUrl: '',
    title,
    url,
    embedUrl,
    thumbnail: cleanThumb,
    pubMs: Number(raw.pubMs) || 0,
    durationSec: dur,
    viewCount: Math.max(0, Number(raw.viewCount) || 0),
    viewerCount: 0,
    isLive: false,
    isShort,
    read: false,
    starred: false,
    aiCategoryId: String(raw.categoryId || 'general'),
    aiCategoryLabel: String(raw.categoryLabel || '추천'),
    aiCategoryEmoji: String(raw.categoryEmoji || '✨'),
    aiScore: Number(raw.aiScore) || 0,
    funScore: Number(raw.funScore) || 0,
    noveltyScore: Number(raw.noveltyScore) || 0,
    aiReason: String(raw.reason || '스페짱 취향 매칭'),
    isNewChannel: Boolean(raw.isNewChannel),
    isEmergingTaste: Boolean(raw.isEmergingTaste),
    ghostVerified: raw.ghostVerified !== false,
    sourceTopic: String(raw.sourceTopic || ''),
    origin: String(raw.origin || 'ghost_discovery'),
  };
}

function filterSmartAlgorithmItems(feedData, opts) {
  if (!feedData || typeof feedData !== 'object') return [];
  const o = opts || {};
  const mode = o.mode === 'algorithm' ? 'algorithm' : 'smart';
  const rawList = Array.isArray(feedData)
    ? feedData
    : (mode === 'algorithm' ? feedData.algorithm_feed : feedData.smart_feed);
  if (!Array.isArray(rawList)) return [];
  const dismissed =
    o.dismissedIds instanceof Set
      ? o.dismissedIds
      : Array.isArray(o.dismissedIds)
        ? new Set(o.dismissedIds)
        : (o.dismissedIds && typeof o.dismissedIds === 'object'
            ? new Set(Object.keys(o.dismissedIds).filter((k) => o.dismissedIds[k]))
            : new Set());
  const catId = String(o.categoryId || 'all');
  const q = String(o.query || '').trim();
  const hideShorts = Boolean(o.hideShorts);
  const newChannelOnly = Boolean(o.newChannelOnly);
  const emergingOnly = Boolean(o.emergingOnly);

  const out = [];
  for (const raw of rawList) {
    const it =
      raw && raw.aiCategoryId && raw.embedUrl && !dismissed.has(String(raw.videoId || ''))
        ? raw
        : normalizeGhostSmartItem(raw, dismissed);
    if (!it || dismissed.has(String(it.videoId || ''))) continue;
    if (catId !== 'all' && it.aiCategoryId !== catId) continue;
    if (hideShorts && it.isShort) continue;
    if (newChannelOnly && !it.isNewChannel) continue;
    if (emergingOnly && !it.isEmergingTaste) continue;
    if (q && !msItemMatchesSearch(it, q)) continue;
    out.push(it);
  }
  return out;
}

function buildGhostPrivacyTooltip(audit) {
  if (!audit || typeof audit !== 'object') {
    return '고스트 비밀 모드: 쿠키 0 · Google 계정 무전송 · youtube-nocookie.com 전용';
  }
  const cookies = Number(audit.cookies_sent || 0);
  const authUsed = Boolean(audit.google_auth_used);
  const unified = Boolean(audit.unified_profile_transmitted);
  const isolated = audit.isolated_single_topic_queries !== false;
  const nocookie = audit.nocookie_embed_enforced !== false;
  return (
    `🔒 고스트 비밀 프라이버시 감사\n` +
    `• 전송 쿠키: ${cookies}건 (Google 로그인·계정 연동: ${authUsed ? '있음' : '0건'})\n` +
    `• 통합 취향 프로필 외부 전송: ${unified ? '있음' : '완전 차단 (100% 로컬 처리)'}\n` +
    `• 단일 주제 격리 탐색: ${isolated ? '적용됨' : '미확인'} · 무쿠키 임베드: ${nocookie ? 'youtube-nocookie.com' : '일반'}`
  );
}
const STREAM_UA =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const STREAM_HEADERS = {
  'User-Agent': STREAM_UA,
};

const DEFAULT_SETTINGS = {
  seekStepSeconds: 5,
  timestampOffsetSeconds: -2,
  pauseOnTimestampInsert: false,
  timestampTemplate: '- [{ts}]({link}) ',
  defaultSpeed: 1,
  preservePitch: true,
  rememberPosition: true,
  nearEndResetSeconds: 12,
  autoFixYoutubeReferer: true,
  preferNoCookieYoutube: true,
  preferredStreamQuality: 1080,
  screenshotFolder: DEFAULT_SCREENSHOT_FOLDER,
  rangeBehavior: 'loop',
  hideYoutubeShorts: false,
  sidebarCollapsed: false,
  upNextCollapsed: false,
  volume: 1,
  muted: false,
  savedPositions: {},
  recentMedia: [],
  localWatchedIds: {},
  localStarredIds: {},
  playlists: [],
  channelAvatarCache: {},
  channelNameCache: {},
  videoDurationCache: {},
  _starredMigratedToPlaylists: false,
  searchAliasGroups: [],
};

// ============================================================================
// Pure URL, Platform, Timestamp, HLS & Playlist Parsers (exported for testing)
// ============================================================================

function cleanVideoId(value) {
  if (!value) return null;
  const match = String(value).match(/[A-Za-z0-9_-]{6,15}/);
  return match ? match[0] : null;
}

function extractYouTubeVideoId(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') return null;
  let url;
  try {
    url = new URL(rawUrl.trim());
  } catch (_err) {
    return null;
  }
  const host = url.hostname.toLowerCase().replace(/^www\./, '');
  if (host === 'youtu.be') {
    return cleanVideoId(url.pathname.split('/').filter(Boolean)[0]);
  }
  if (host === 'youtube.com' || host === 'm.youtube.com' || host === 'music.youtube.com') {
    if (url.pathname === '/watch') return cleanVideoId(url.searchParams.get('v'));
    const parts = url.pathname.split('/').filter(Boolean);
    if ((parts[0] === 'embed' || parts[0] === 'shorts' || parts[0] === 'live') && parts[1]) {
      return cleanVideoId(parts[1]);
    }
  }
  if (host === 'youtube-nocookie.com') {
    const parts = url.pathname.split('/').filter(Boolean);
    if (parts[0] === 'embed' && parts[1]) return cleanVideoId(parts[1]);
  }
  return null;
}

function parseOnlineVideoPlatform(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') return null;
  const clean = rawUrl.trim();
  if (!/^https?:\/\//i.test(clean)) return null;

  const ytId = extractYouTubeVideoId(clean);
  if (ytId) {
    return {
      kind: 'youtube',
      videoId: ytId,
      url: `https://youtu.be/${ytId}`,
      title: `YouTube (${ytId})`,
      platformLabel: 'YouTube',
    };
  }

  let u;
  try {
    u = new URL(clean);
  } catch (_err) {
    return null;
  }
  const host = u.hostname.toLowerCase().replace(/^www\./, '');
  const parts = u.pathname.split('/').filter(Boolean);

  if (host === 'vimeo.com' || host === 'player.vimeo.com') {
    const id = parts.find((p) => /^\d{6,}$/.test(p));
    if (id) {
      return {
        kind: 'vimeo',
        videoId: id,
        url: `https://vimeo.com/${id}`,
        title: `Vimeo (${id})`,
        platformLabel: 'Vimeo',
      };
    }
  }

  if (host === 'bilibili.com' || host === 'm.bilibili.com') {
    const bvid = parts.find((p) => /^BV[A-Za-z0-9]{8,}$/i.test(p));
    if (bvid) {
      return {
        kind: 'bilibili',
        bvid,
        url: `https://www.bilibili.com/video/${bvid}`,
        title: `Bilibili (${bvid})`,
        platformLabel: 'Bilibili',
      };
    }
  }

  if (host === 'twitch.tv' || host === 'm.twitch.tv' || host === 'clips.twitch.tv') {
    if (host === 'clips.twitch.tv' && parts[0]) {
      return {
        kind: 'twitch',
        twitchType: 'clip',
        twitchId: parts[0],
        url: clean.split('#')[0],
        title: `Twitch Clip (${parts[0]})`,
        platformLabel: 'Twitch',
      };
    }
    if (parts[0] === 'videos' && /^\d+$/.test(parts[1] || '')) {
      return {
        kind: 'twitch',
        twitchType: 'video',
        twitchId: parts[1],
        url: `https://www.twitch.tv/videos/${parts[1]}`,
        title: `Twitch VOD (${parts[1]})`,
        platformLabel: 'Twitch VOD',
      };
    }
    if (parts.length === 1 && /^[A-Za-z0-9_]{3,32}$/.test(parts[0])) {
      return {
        kind: 'twitch',
        twitchType: 'channel',
        twitchId: parts[0],
        url: `https://www.twitch.tv/${parts[0]}`,
        title: `Twitch (${parts[0]})`,
        platformLabel: 'Twitch',
      };
    }
  }

  if (/\.m3u8(\?.*)?(#.*)?$/i.test(u.pathname)) {
    return {
      kind: 'hls',
      url: clean.split('#')[0],
      title: decodeURIComponent(parts[parts.length - 1] || 'HLS Stream'),
      platformLabel: 'HLS Stream',
    };
  }

  if (/\.(mp4|webm|mkv|mov|m4v|ogv|mp3|m4a|wav|ogg)(\?.*)?(#.*)?$/i.test(u.pathname)) {
    return {
      kind: 'url',
      url: clean.split('#')[0],
      title: decodeURIComponent(parts[parts.length - 1] || 'Web Media'),
      platformLabel: 'Web Media',
    };
  }

  return null;
}

function classifyRssFeedPlatform(feedUrl, sampleLink, folder) {
  const u = String(feedUrl || '').trim();
  const lowU = u.toLowerCase();
  const lowLink = String(sampleLink || '').toLowerCase();
  const lowFolder = String(folder || '').toLowerCase();

  if (lowU.includes('youtube.com/feeds/videos.xml') || lowLink.includes('youtube.com/') || lowLink.includes('youtu.be/')) {
    let channelId = '';
    const m = u.match(/[?&]channel_id=([A-Za-z0-9_-]+)/i);
    if (m) channelId = m[1];
    return {
      platform: 'youtube',
      channelId,
      rssUrl: u,
      siteUrl: channelId ? `https://www.youtube.com/channel/${channelId}` : '',
    };
  }

  if (lowU.includes('twitch.tv') || lowLink.includes('twitch.tv')) {
    return {
      platform: 'twitch',
      channelId: '',
      rssUrl: u,
      siteUrl: 'https://www.twitch.tv',
    };
  }

  return null;
}

function decodeXmlEntities(str) {
  if (!str) return '';
  return String(str)
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&#(\d+);/g, (_m, n) => String.fromCharCode(parseInt(n, 10)))
    .trim();
}

function parseXmlAttrs(attrString) {
  const attrs = {};
  const re = /([a-zA-Z0-9_:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
  let m;
  while ((m = re.exec(attrString || '')) !== null) {
    attrs[m[1]] = decodeXmlEntities(m[2] !== undefined ? m[2] : m[3]);
  }
  return attrs;
}

function parseOpmlFeeds(opmlXml) {
  if (!opmlXml || typeof opmlXml !== 'string') return [];
  const results = [];
  const stack = [];
  const tokenRe = /<(\/?)outline\b([^>]*?)(\/?)>/gi;
  let m;
  while ((m = tokenRe.exec(opmlXml)) !== null) {
    const isClosing = m[1] === '/';
    const attrText = m[2] || '';
    const isSelfClosing = m[3] === '/';

    if (isClosing) {
      stack.pop();
      continue;
    }

    const attrs = parseXmlAttrs(attrText);
    const xmlUrl = attrs.xmlUrl || attrs.xmlurl || '';
    const title = attrs.title || attrs.text || '';

    if (xmlUrl) {
      const folder = attrs.category || stack.join('/');
      const cls = classifyRssFeedPlatform(xmlUrl, attrs.htmlUrl || '', folder);
      if (cls) {
        results.push({
          title: title || cls.channelId || xmlUrl,
          url: xmlUrl,
          folder: folder || cls.platform,
          platform: cls.platform,
          channelId: cls.channelId,
          siteUrl: attrs.htmlUrl || cls.siteUrl,
        });
      }
      if (!isSelfClosing) {
        stack.push(title);
      }
    } else if (!isSelfClosing) {
      stack.push(title);
    }
  }
  return results;
}

function parseYouTubeAtomXml(xmlText, feedMeta) {
  if (!xmlText || typeof xmlText !== 'string') return [];
  const meta = feedMeta || {};
  const feedTitleMatch = xmlText.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const feedTitle = meta.title || (feedTitleMatch ? decodeXmlEntities(feedTitleMatch[1]) : 'YouTube');
  const entries = [];
  const entryRe = /<entry\b[^>]*>([\s\S]*?)<\/entry>/gi;
  let m;
  while ((m = entryRe.exec(xmlText)) !== null) {
    const blk = m[1];
    const vidMatch = blk.match(/<yt:videoId>([^<]+)<\/yt:videoId>/i);
    const titleMatch = blk.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
    const linkMatch = blk.match(/<link[^>]+href="([^"]+)"/i);
    const pubMatch = blk.match(/<published>([^<]+)<\/published>/i) || blk.match(/<updated>([^<]+)<\/updated>/i);
    const authorMatch = blk.match(/<author>[\s\S]*?<name>([\s\S]*?)<\/name>/i);
    const thumbMatch = blk.match(/<media:thumbnail[^>]+url="([^"]+)"/i);
    const videoId = vidMatch ? vidMatch[1].trim() : extractYouTubeVideoId(linkMatch ? linkMatch[1] : '');
    if (!videoId) continue;

    const link = (linkMatch && decodeXmlEntities(linkMatch[1])) || `https://www.youtube.com/watch?v=${videoId}`;
    const pubStr = pubMatch ? pubMatch[1].trim() : '';
    const pubMs = pubStr ? Date.parse(pubStr) || 0 : 0;
    const thumb =
      (thumbMatch && decodeXmlEntities(thumbMatch[1])) || `https://i.ytimg.com/vi/${videoId}/hqdefault.jpg`;

    entries.push({
      guid: `yt:video:${videoId}`,
      videoId,
      title: titleMatch ? decodeXmlEntities(titleMatch[1]) : videoId,
      link,
      pubDate: pubStr,
      pubMs,
      coverImage: thumb,
      author: authorMatch ? decodeXmlEntities(authorMatch[1]) : feedTitle,
      feedTitle,
      feedUrl: meta.url || '',
    });
  }
  return entries;
}

function parseRssXmlItems(xmlText, feedMeta) {
  if (!xmlText || typeof xmlText !== 'string') return [];
  const meta = feedMeta || {};
  const chTitleMatch = xmlText.match(/<channel>[\s\S]*?<title[^>]*>([\s\S]*?)<\/title>/i);
  const feedTitle = meta.title || (chTitleMatch ? decodeXmlEntities(chTitleMatch[1]) : 'RSS');
  const items = [];
  const itemRe = /<item\b[^>]*>([\s\S]*?)<\/item>/gi;
  let m;
  while ((m = itemRe.exec(xmlText)) !== null) {
    const blk = m[1];
    const titleMatch = blk.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
    const linkMatch = blk.match(/<link[^>]*>([\s\S]*?)<\/link>/i);
    const guidMatch = blk.match(/<guid[^>]*>([\s\S]*?)<\/guid>/i);
    const pubMatch = blk.match(/<pubDate[^>]*>([\s\S]*?)<\/pubDate>/i);
    const thumbMatch =
      blk.match(/<media:thumbnail[^>]+url="([^"]+)"/i) ||
      blk.match(/<enclosure[^>]+url="([^"]+)"/i) ||
      blk.match(/<img[^>]+src="([^"]+)"/i);
    const link = linkMatch ? decodeXmlEntities(linkMatch[1]) : '';
    if (!link) continue;
    const pubStr = pubMatch ? decodeXmlEntities(pubMatch[1]) : '';
    items.push({
      guid: guidMatch ? decodeXmlEntities(guidMatch[1]) : link,
      title: titleMatch ? decodeXmlEntities(titleMatch[1]) : link,
      link,
      pubDate: pubStr,
      pubMs: pubStr ? Date.parse(pubStr) || 0 : 0,
      coverImage: thumbMatch ? decodeXmlEntities(thumbMatch[1]) : '',
      author: feedTitle,
      feedTitle,
      feedUrl: meta.url || '',
    });
  }
  return items;
}

function isRawYouTubeChannelId(value) {
  return /^UC[A-Za-z0-9_-]{18,}$/.test(String(value || '').trim());
}

function isLowQualityChannelSlug(value) {
  const s = String(value || '').trim();
  if (!s || s.length > 30) return false;
  return /^[a-z0-9._-]+$/.test(s) && !/\s/.test(s);
}

function resolvePreferredChannelTitle(feedTitle, itemAuthor, channelId, nameCache) {
  const cached = channelId && nameCache && nameCache[channelId] ? String(nameCache[channelId]).trim() : '';
  if (cached && !isRawYouTubeChannelId(cached)) return cached;

  const ft = String(feedTitle || '').trim();
  const au = String(itemAuthor || '').trim();
  const ftIsWeak = !ft || isRawYouTubeChannelId(ft) || isLowQualityChannelSlug(ft);

  if (au && !isRawYouTubeChannelId(au)) {
    if (ftIsWeak) return au;
  }
  if (ft && !isRawYouTubeChannelId(ft)) return ft;
  if (au && !isRawYouTubeChannelId(au)) return au;
  return '';
}

function formatSidebarFolderLabel(rawFolder) {
  const raw = String(rawFolder || '').trim();
  if (!raw) return '구독';
  const low = raw.toLowerCase();
  if (low === 'youtube') return 'YouTube 구독';
  const parts = raw.split('/').filter(Boolean);
  if (parts.length >= 2) {
    const head = parts[0].toLowerCase();
    const leaf = parts[parts.length - 1].trim();
    const leafLow = leaf.toLowerCase();
    if (head === 'youtube' && leafLow === 'music') return 'YouTube 음악';
    const pretty = leaf.replace(/[-_]+/g, ' ').trim();
    if (/^[a-z0-9 ]+$/i.test(pretty)) {
      return pretty.length <= 10 ? pretty.toUpperCase() : pretty.replace(/\b\w/g, (m) => m.toUpperCase());
    }
    return pretty;
  }
  return raw;
}

function fixThumbnailUrl(rawUrl, platform, videoId, isShort) {
  let u = String(rawUrl || '').trim();
  if (platform === 'youtube' && videoId) {
    if (isShort) {
      return `https://i.ytimg.com/vi/${videoId}/oardefault.jpg`;
    }
    if (!u || /\/(?:hqdefault|sddefault|default|0|maxresdefault)\.jpg(?:\?.*)?$/i.test(u)) {
      return `https://i.ytimg.com/vi/${videoId}/mqdefault.jpg`;
    }
    return u;
  }
  if (u) {
    u = u.replace(/image_\{type\}/g, 'image_480').replace(/\{type\}/g, '480');
    return u;
  }
  return '';
}

function extractImageFromHtml(html) {
  if (!html || typeof html !== 'string') return '';
  const m = html.match(/<img[^>]+src=["']([^"']+)["']/i);
  return m ? m[1] : '';
}

function normalizeRssVideoItem(rawItem, feedMeta, userStateMap, localWatched, localStarred) {
  if (!rawItem || !rawItem.link) return null;
  const link = String(rawItem.link).trim();
  const parsedPlatform = parseOnlineVideoPlatform(link);
  const feedPlat = feedMeta && feedMeta.platform;
  const platform =
    (parsedPlatform &&
      (parsedPlatform.kind === 'youtube' ? 'youtube' : parsedPlatform.kind === 'twitch' ? 'twitch' : null)) ||
    feedPlat;
  if (platform !== 'youtube' && platform !== 'twitch') return null;

  const videoId =
    rawItem.videoId ||
    (parsedPlatform && parsedPlatform.videoId) ||
    (parsedPlatform && parsedPlatform.videoNo) ||
    (parsedPlatform && parsedPlatform.clipUid) ||
    (parsedPlatform && parsedPlatform.channelId) ||
    '';

  const guid = String(rawItem.guid || link);
  const feedId = (feedMeta && feedMeta.feedId) || '';
  const stateKey = feedId ? `${feedId}:${guid}` : guid;
  const st = (userStateMap && (userStateMap[stateKey] || userStateMap[guid])) || null;

  const isLive =
    Boolean(rawItem.isLive) ||
    /^\[LIVE\]/i.test(String(rawItem.title || ''));
  const isShort = platform === 'youtube' && /\/shorts\//i.test(link);

  const pubMs =
    Number.isFinite(rawItem.pubMs) && rawItem.pubMs > 0
      ? rawItem.pubMs
      : rawItem.pubDate
        ? Date.parse(rawItem.pubDate) || Number(rawItem.firstSeenMs) || 0
        : Number(rawItem.firstSeenMs) || 0;

  const rawThumb = rawItem.coverImage || rawItem.thumbnail || rawItem.image || extractImageFromHtml(rawItem.description);
  const thumbnail = fixThumbnailUrl(rawThumb, platform, platform === 'youtube' ? videoId : '', isShort);

  const rawAuthor = String(rawItem.author || '').trim();
  const rawFeedTitle = (feedMeta && feedMeta.title) || rawItem.feedTitle || '';
  const channelId = (feedMeta && feedMeta.channelId) || (parsedPlatform && parsedPlatform.channelId) || '';
  const resolvedTitle = resolvePreferredChannelTitle(rawFeedTitle, rawAuthor, channelId, null);
  const channelTitle = resolvedTitle || (platform === 'twitch' ? 'Twitch' : 'YouTube');
  const channelKey = (feedMeta && feedMeta.key) || (feedMeta && feedMeta.url) || rawItem.feedUrl || channelTitle;

  const itemKey = `${platform}:${videoId || link}`;
  const watched = Boolean((localWatched && localWatched[itemKey]) || (st && st.read) || rawItem.read);
  const starred = Boolean((localStarred && localStarred[itemKey]) || (st && st.starred) || rawItem.starred);

  return {
    id: itemKey,
    guid,
    platform,
    subkind: parsedPlatform ? parsedPlatform.kind : platform,
    videoId,
    channelKey,
    channelTitle,
    rawAuthor,
    channelId,
    folder: (feedMeta && feedMeta.folder) || platform,
    feedUrl: (feedMeta && feedMeta.url) || rawItem.feedUrl || '',
    title: String(rawItem.title || link).trim(),
    url: link,
    thumbnail,
    pubMs,
    durationSec: Number(rawItem.durationSec || rawItem.duration) || 0,
    viewerCount: Number(rawItem.viewerCount) || 0,
    adult: Boolean(rawItem.adult),
    isLive,
    isShort,
    read: watched,
    starred,
  };
}

function normalizeRecentMediaEntry(r, rssBridge, avatarCache) {
  const isYt = r.kind === 'youtube';
  const plat = isYt ? 'youtube' : r.kind === 'twitch' ? 'twitch' : 'web';
  const isShort = isYt && /\/shorts\//i.test(String(r.url || ''));
  const channels = (rssBridge && rssBridge.channels) || [];
  const matchedCh =
    (r.channelId && channels.find((c) => c && c.channelId === r.channelId && c.platform === plat)) || null;

  const rawTitle = String(r.title || r.url || '').trim();
  const actuallyLive = Boolean(matchedCh && matchedCh.isLive && r.kind === 'twitch');
  const isOfflineLive = false;
  const thumb = fixThumbnailUrl(r.thumbnail || '', plat, isYt ? r.videoId : '', isShort);
  const cleanTitle = rawTitle;
  const chTitle = (matchedCh && matchedCh.title) || r.channelTitle || r.platformLabel || r.kind;

  return {
    id: `recent:${r.url || r.videoId || r.videoNo || r.channelId}`,
    guid: r.url || '',
    platform: plat,
    subkind: r.kind,
    videoId: r.videoId || r.videoNo || r.channelId || '',
    videoNo: r.videoNo || '',
    channelKey: (matchedCh && matchedCh.key) || '',
    channelTitle: chTitle,
    channelId: r.channelId || (matchedCh && matchedCh.channelId) || '',
    folder: plat,
    feedUrl: '',
    title: cleanTitle,
    url: r.url,
    thumbnail: thumb,
    pubMs: Number(r.watchedAtMs) || 0,
    durationSec: 0,
    viewerCount: actuallyLive && matchedCh ? matchedCh.viewerCount || 0 : 0,
    isLive: actuallyLive,
    isOfflineLive,
    isShort,
    read: true,
    starred: false,
    _recentRawUrl: r.url || '',
  };
}

function dedupeRecentMediaItems(entries) {
  const list = Array.isArray(entries) ? entries : [];
  const vodTitlesByCh = new Map();
  for (const it of list) {
    if (it && it.subkind === 'vod' && it.channelId) {
      if (!vodTitlesByCh.has(it.channelId)) vodTitlesByCh.set(it.channelId, []);
      vodTitlesByCh.get(it.channelId).push(String(it.title || '').toLowerCase());
    }
  }
  return list.filter((it) => {
    if (!it) return false;
    if (it.isOfflineLive && it.channelId && vodTitlesByCh.has(it.channelId)) {
      const vodList = vodTitlesByCh.get(it.channelId);
      const normTitle = String(it.title || '')
        .replace(/^[^·]+·\s*/, '')
        .trim()
        .toLowerCase();
      // Collapse offline live record when the same channel's matching VOD is already in recent history
      if (!normTitle || vodList.some((vt) => vt.includes(normTitle) || normTitle.includes(vt))) {
        return false;
      }
      if (vodList.length > 0) return false;
    }
    return true;
  });
}


// Search alias groups are user data (data.json -> settings.searchAliasGroups), never hardcoded here.
let MS_SEARCH_ALIAS_GROUPS = [];

function msSetSearchAliasGroups(groups) {
  const out = [];
  if (Array.isArray(groups)) {
    for (const g of groups) {
      if (!Array.isArray(g)) continue;
      const terms = g.map((x) => String(x == null ? '' : x).trim()).filter(Boolean);
      if (terms.length >= 2) out.push(terms);
    }
  }
  MS_SEARCH_ALIAS_GROUPS = out;
  return out.length;
}

// Generic kana -> romaji (Hepburn-ish) so 'purojekuto' finds 'プロジェクト' without any alias data.
const MS_KANA_ROMAJI = (() => {
  const base = {
    あ: 'a', い: 'i', う: 'u', え: 'e', お: 'o',
    か: 'ka', き: 'ki', く: 'ku', け: 'ke', こ: 'ko', が: 'ga', ぎ: 'gi', ぐ: 'gu', げ: 'ge', ご: 'go',
    さ: 'sa', し: 'shi', す: 'su', せ: 'se', そ: 'so', ざ: 'za', じ: 'ji', ず: 'zu', ぜ: 'ze', ぞ: 'zo',
    た: 'ta', ち: 'chi', つ: 'tsu', て: 'te', と: 'to', だ: 'da', ぢ: 'ji', づ: 'zu', で: 'de', ど: 'do',
    な: 'na', に: 'ni', ぬ: 'nu', ね: 'ne', の: 'no',
    は: 'ha', ひ: 'hi', ふ: 'fu', へ: 'he', ほ: 'ho', ば: 'ba', び: 'bi', ぶ: 'bu', べ: 'be', ぼ: 'bo',
    ぱ: 'pa', ぴ: 'pi', ぷ: 'pu', ぺ: 'pe', ぽ: 'po',
    ま: 'ma', み: 'mi', む: 'mu', め: 'me', も: 'mo',
    や: 'ya', ゆ: 'yu', よ: 'yo',
    ら: 'ra', り: 'ri', る: 'ru', れ: 're', ろ: 'ro',
    わ: 'wa', ゐ: 'i', ゑ: 'e', を: 'o', ん: 'n', ゔ: 'vu',
  };
  return base;
})();

function msFoldKatakana(text) {
  return String(text || '').replace(/[\u30a1-\u30f6]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) - 0x60));
}

function msKanaToRomaji(value) {
  const s = msFoldKatakana(value);
  let out = '';
  let geminate = false;
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    if (ch === 'っ') { geminate = true; continue; }
    if (ch === 'ー') {
      const m = out.match(/[aeiou]$/);
      if (m) out += m[0];
      continue;
    }
    const small = { ぁ: 'a', ぃ: 'i', ぅ: 'u', ぇ: 'e', ぉ: 'o', ゃ: 'ya', ゅ: 'yu', ょ: 'yo' }[ch];
    if (small) {
      if (/[a-z]$/.test(out)) {
        if (small.length === 2) {
          // ki+ya -> kya, shi+ya -> sha, chi+ya -> cha, ji+ya -> ja
          out = out.replace(/i$/, '');
          out += /(sh|ch|j)$/.test(out) ? small[1] : small;
        } else {
          out = out.replace(/[aeiou]$/, '') + small;
        }
      } else {
        out += small;
      }
      continue;
    }
    const r = MS_KANA_ROMAJI[ch];
    if (r) {
      if (geminate) out += r[0] === 'c' ? 't' : r[0];
      out += r;
    } else {
      out += ch;
    }
    geminate = false;
  }
  return out;
}

function msNormalizeSearchText(value) {
  const raw = String(value || '');
  let text = typeof raw.normalize === 'function' ? raw.normalize('NFKC') : raw;
  text = msFoldKatakana(text.toLowerCase());
  text = text.replace(/[._／/·・,!?#♪♪★☆~〜[\]()（）【】「」『』""''-]/g, ' ');
  text = text.replace(/\s+/g, ' ').trim();
  return text;
}

function msExpandSearchAliases(value) {
  const normalized = msNormalizeSearchText(value);
  let out = ` ${normalized} `;
  if (/[\u3041-\u3096\u30fc]/.test(normalized)) {
    const romaji = msKanaToRomaji(normalized);
    if (romaji && romaji !== normalized) out += ` ${romaji} `;
  }
  for (const group of MS_SEARCH_ALIAS_GROUPS) {
    const norms = group.map(msNormalizeSearchText).filter(Boolean);
    if (norms.some((n) => n && out.includes(n))) {
      for (const n of norms) {
        if (n && !out.includes(` ${n} `)) out += ` ${n} `;
      }
    }
  }
  return out.replace(/\s+/g, ' ').trim();
}

function msSearchTextMatches(haystack, query) {
  const qNorm = msNormalizeSearchText(query);
  if (!qNorm) return true;
  const expandedHay = msExpandSearchAliases(haystack);
  const compactHay = expandedHay.replace(/\s+/g, '');
  // Generic: split letter/digit runs so 'project4' == 'project 4'.
  const tokens = qNorm
    .split(' ')
    .flatMap((w) => w.split(/(?<=[^0-9])(?=[0-9])|(?<=[0-9])(?=[^0-9])/))
    .filter(Boolean);
  return tokens.every((tok) => {
    if (expandedHay.includes(tok) || compactHay.includes(tok)) return true;
    if (/[\u3041-\u3096\u30fc]/.test(tok)) {
      const romajiTok = msKanaToRomaji(tok);
      if (romajiTok && (expandedHay.includes(romajiTok) || compactHay.includes(romajiTok))) return true;
    }
    for (const group of MS_SEARCH_ALIAS_GROUPS) {
      const norms = group.map(msNormalizeSearchText).filter(Boolean);
      if (norms.includes(tok) && norms.some((n) => expandedHay.includes(n) || compactHay.includes(n.replace(/\s+/g, '')))) {
        return true;
      }
    }
    return false;
  });
}

function msItemMatchesSearch(item, query) {
  if (!query || !String(query).trim()) return true;
  const hay = `${item && item.title ? item.title : ''} ${item && item.channelTitle ? item.channelTitle : ''} ${item && item.folder ? item.folder : ''} ${item && item.aiCategoryLabel ? item.aiCategoryLabel : ''} ${item && item.aiReason ? item.aiReason : ''}`;
  return msSearchTextMatches(hay, query);
}

function filterAndSortFeedVideos(items, filters, nowMs) {
  const f = filters || {};
  const now = Number(nowMs) || Date.now();
  const q = String(f.query || '').trim();
  const daysLimit = Number(f.daysLimit) || 0;
  const minPubMs = daysLimit > 0 ? now - daysLimit * 86400000 : 0;

  const filtered = (items || []).filter((it) => {
    if (!it) return false;
    if (f.platform && f.platform !== 'all' && it.platform !== f.platform) return false;
    if (f.folder && f.folder !== 'all') {
      if (it.folder !== f.folder && !String(it.folder || '').startsWith(f.folder + '/')) return false;
    }
    if (f.channelKey && it.channelKey !== f.channelKey) return false;
    if (f.unreadOnly && it.read) return false;
    if (f.liveOnly && !it.isLive) return false;
    if (f.starredOnly && !it.starred) return false;
    if (f.hideShorts && it.isShort) return false;
    if (minPubMs > 0 && !it.isLive && it.pubMs > 0 && it.pubMs < minPubMs) return false;
    if (q && !msItemMatchesSearch(it, q)) return false;
    return true;
  });

  const sortBy = f.sortBy || 'newest';
  filtered.sort((a, b) => {
    if (a.isLive !== b.isLive) return a.isLive ? -1 : 1;
    if (sortBy === 'channel') {
      const ch = String(a.channelTitle).localeCompare(String(b.channelTitle));
      if (ch !== 0) return ch;
    }
    return (b.pubMs || 0) - (a.pubMs || 0);
  });

  return filtered;
}

function formatRelativeDateKo(ms, nowMs) {
  if (!ms || !Number.isFinite(ms)) return '';
  const now = Number(nowMs) || Date.now();
  const diffSec = Math.max(0, Math.floor((now - ms) / 1000));
  if (diffSec < 60) return '방금 전';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}분 전`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}시간 전`;
  const days = Math.floor(diffSec / 86400);
  if (days < 14) return `${days}일 전`;
  const d = new Date(ms);
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return `${mm}/${dd}`;
}

function parseSingleTimeToken(token) {
  if (token === null || token === undefined || token === '') return NaN;
  if (typeof token === 'number') return Number.isFinite(token) && token >= 0 ? token : NaN;
  const clean = String(token).trim().toLowerCase();
  if (!clean) return NaN;

  if (clean.includes(':')) {
    const parts = clean.split(':').map(Number);
    if (parts.length < 2 || parts.length > 3 || parts.some((p) => !Number.isFinite(p) || p < 0)) {
      return NaN;
    }
    return parts.reduce((acc, p) => acc * 60 + p, 0);
  }

  const unitMatch = clean.match(/^(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m)?(?:(\d+(?:\.\d+)?)s?)?$/);
  if (unitMatch && (unitMatch[1] || unitMatch[2] || unitMatch[3])) {
    return (
      Number(unitMatch[1] || 0) * 3600 +
      Number(unitMatch[2] || 0) * 60 +
      Number(unitMatch[3] || 0)
    );
  }

  const sec = Number(clean.replace(/s$/, ''));
  return Number.isFinite(sec) && sec >= 0 ? sec : NaN;
}

function parseTimeRange(value) {
  if (value === null || value === undefined || value === '') return null;
  if (typeof value === 'number') {
    return Number.isFinite(value) && value >= 0 ? { start: value, end: null } : null;
  }
  const head = String(value).trim().split('&')[0];
  if (!head) return null;
  const parts = head.split(',');
  const start = parseSingleTimeToken(parts[0]);
  if (!Number.isFinite(start)) return null;
  let end = null;
  if (parts.length >= 2 && parts[1].trim()) {
    const parsedEnd = parseSingleTimeToken(parts[1]);
    if (Number.isFinite(parsedEnd) && parsedEnd > start) {
      end = parsedEnd;
    }
  }
  return { start, end };
}

function parseTimeToSeconds(value) {
  const range = parseTimeRange(value);
  return range ? range.start : NaN;
}

function formatSecondsToTimestamp(totalSeconds) {
  const sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  const pad = (n) => String(n).padStart(2, '0');
  if (h > 0) return `${h}:${pad(m)}:${pad(s)}`;
  return `${pad(m)}:${pad(s)}`;
}

function parseMediaTimestampLink(rawHref) {
  if (!rawHref || typeof rawHref !== 'string') return null;
  const href = rawHref.trim().replace(/^<|>$/g, '');
  if (!href) return null;

  if (href.toLowerCase().startsWith('media-studio://seek')) {
    try {
      const u = new URL(href);
      const range = parseTimeRange(u.searchParams.get('t'));
      if (range) {
        const endParam = parseSingleTimeToken(u.searchParams.get('end'));
        const endSeconds =
          range.end !== null
            ? range.end
            : Number.isFinite(endParam) && endParam > range.start
              ? endParam
              : null;
        return { kind: 'relative', seconds: range.start, endSeconds };
      }
    } catch (_err) {
      return null;
    }
  }

  if (/^https?:\/\//i.test(href)) {
    const platform = parseOnlineVideoPlatform(href);
    if (!platform) return null;
    try {
      const u = new URL(href);
      const rawHash = decodeURIComponent(u.hash.replace(/^#/, ''));
      const hashParams = new URLSearchParams(rawHash);
      const rawTime =
        hashParams.get('t') ||
        u.searchParams.get('changeSecond') ||
        u.searchParams.get('t') ||
        u.searchParams.get('start');
      const range = parseTimeRange(rawTime);
      if (!range) return null;
      const rawEnd = hashParams.get('end') || u.searchParams.get('end');
      const parsedEnd = parseSingleTimeToken(rawEnd);
      const endSeconds =
        range.end !== null
          ? range.end
          : Number.isFinite(parsedEnd) && parsedEnd > range.start
            ? parsedEnd
            : null;
      return Object.assign({}, platform, {
        rawUrl: href,
        seconds: range.start,
        endSeconds,
      });
    } catch (_err) {
      return null;
    }
  }

  return null;
}

function extractMarkdownLinkAtColumn(lineText, ch) {
  if (!lineText || typeof lineText !== 'string') return null;
  const col = Math.max(0, Math.min(lineText.length, Number(ch) || 0));

  const mdRe = /\[[^\]\n]*\]\(([^)\n]+)\)/g;
  let m;
  while ((m = mdRe.exec(lineText)) !== null) {
    const start = m.index;
    const end = start + m[0].length;
    if (col >= start && col <= end) {
      return m[1].trim().replace(/^<|>$/g, '');
    }
  }

  const urlRe = /(?:https?:\/\/|media-studio:\/\/)[^\s<>)\]]+/gi;
  while ((m = urlRe.exec(lineText)) !== null) {
    const start = m.index;
    const end = start + m[0].length;
    if (col >= start && col <= end) {
      return m[0].replace(/[.,;!?]+$/, '');
    }
  }

  return null;
}

function extractVideoUrlsFromMarkdown(markdownText) {
  if (!markdownText || typeof markdownText !== 'string') return [];
  const urlRe = /https?:\/\/[^\s<>)\]"'`]+/gi;
  const seen = new Set();
  const results = [];
  let m;
  while ((m = urlRe.exec(markdownText)) !== null) {
    const raw = m[0].replace(/[.,;!?]+$/, '');
    const parsed = parseOnlineVideoPlatform(raw);
    if (!parsed) continue;
    const key = parsed.videoId || parsed.videoNo || parsed.clipUid || parsed.channelId || parsed.bvid || parsed.url;
    if (seen.has(key)) continue;
    seen.add(key);
    results.push(parsed);
    if (results.length >= 20) break;
  }
  return results;
}

function unwrapFrontmatterMediaValue(rawVal) {
  if (rawVal === null || rawVal === undefined) return '';
  let s = String(rawVal).trim();
  if (!s) return '';

  for (let i = 0; i < 4; i++) {
    const prev = s;
    s = s.replace(/^\\+["']|\\+["']$/g, '').trim();
    s = s.replace(/^["']|["']$/g, '').trim();
    if (s === prev) break;
  }

  const mdMatch = s.match(/^\[[^\]]*\]\(([^)]+)\)$/);
  if (mdMatch) s = mdMatch[1].trim();
  s = s.replace(/^<|>$/g, '').trim();
  return s;
}

function resolveFrontmatterMediaRaw(frontmatter) {
  if (!frontmatter || typeof frontmatter !== 'object') return null;
  const keys = ['media_link', 'video', 'youtube', 'media', 'media_url', 'url'];
  for (const key of keys) {
    const raw = frontmatter[key];
    const candidates = Array.isArray(raw) ? raw : [raw];
    for (const item of candidates) {
      if (typeof item !== 'string' && typeof item !== 'number') continue;
      const clean = unwrapFrontmatterMediaValue(item);
      if (!clean) continue;
      if (parseOnlineVideoPlatform(clean)) return clean;
    }
  }
  return null;
}

function pickPreferredTrack(tracks, preferredHeight) {
  if (!Array.isArray(tracks) || tracks.length === 0) return null;
  const pref = Number(preferredHeight) || 1080;
  const exact = tracks.find((t) => t.height === pref);
  if (exact) return exact;
  const notHigher = tracks.find((t) => t.height > 0 && t.height <= pref);
  return notHigher || tracks[0];
}

function _hlsLevelMeta(levels) {
  return (levels || []).map((lv, i) => ({
    i,
    h: Number(lv && lv.height) || 0,
    bw: Number(lv && (lv.bitrate || lv.bandwidth)) || 0,
  }));
}

function pickHlsLevelIndex(levels, preferredHeight) {
  if (!Array.isArray(levels) || levels.length === 0) return -1;
  const pref = Number(preferredHeight) || 0;
  const withIdx = _hlsLevelMeta(levels);
  if (pref > 0) {
    const exact = withIdx.filter((x) => x.h === pref);
    if (exact.length) {
      exact.sort((a, b) => b.bw - a.bw);
      return exact[0].i;
    }
    const notHigher = withIdx.filter((x) => x.h > 0 && x.h <= pref);
    if (notHigher.length) {
      notHigher.sort((a, b) => b.h - a.h || b.bw - a.bw);
      return notHigher[0].i;
    }
  }
  return withIdx.reduce(
    (best, x) => (x.h > withIdx[best].h || (x.h === withIdx[best].h && x.bw > withIdx[best].bw) ? x.i : best),
    0
  );
}

function pickFastStartLevelIndex(levels, preferredHeight) {
  if (!Array.isArray(levels) || levels.length === 0) return -1;
  if (levels.length === 1) return 0;
  const pref = Number(preferredHeight) || 1080;
  const target = Math.min(720, pref > 0 ? pref : 720);
  const midish = _hlsLevelMeta(levels).filter((x) => x.h > 0 && x.h <= target);
  if (midish.length) {
    midish.sort((a, b) => b.h - a.h || b.bw - a.bw);
    return midish[0].i;
  }
  return Math.max(0, Math.min(levels.length - 2, Math.floor((levels.length - 1) / 2)));
}

// === Generic CMAF-fMP4 HLS Pure Parsers ===

function parseHlsAttributeList(attrText) {
  const attrs = {};
  if (!attrText || typeof attrText !== 'string') return attrs;
  const re = /([A-Z0-9-]+)\s*=\s*(?:"([^"]*)"|([^,]*))/gi;
  let m;
  while ((m = re.exec(attrText)) !== null) {
    const key = m[1].toUpperCase();
    const val = m[2] !== undefined ? m[2] : (m[3] || '').trim();
    attrs[key] = val;
  }
  return attrs;
}

function resolveHlsRelativeUrl(uri, baseUrl) {
  const clean = String(uri || '').trim();
  if (!clean) return '';
  if (!baseUrl) return clean;
  try {
    return new URL(clean, baseUrl).href;
  } catch (_err) {
    return clean;
  }
}

function parseHlsMasterVariants(m3u8Text, masterUrl) {
  if (!m3u8Text || typeof m3u8Text !== 'string') return [];
  const lines = m3u8Text.split(/\r?\n/);
  const rawVariants = [];
  let pendingInf = null;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) continue;
    if (line.startsWith('#EXT-X-STREAM-INF:')) {
      pendingInf = parseHlsAttributeList(line.slice('#EXT-X-STREAM-INF:'.length));
      continue;
    }
    if (line.startsWith('#')) continue;
    if (pendingInf) {
      const bandwidth = Number(pendingInf.BANDWIDTH || pendingInf['AVERAGE-BANDWIDTH']) || 0;
      const codecs = pendingInf.CODECS || '';
      const frameRate = Number(pendingInf['FRAME-RATE']) || 0;
      let width = 0;
      let height = 0;
      if (pendingInf.RESOLUTION) {
        const rm = String(pendingInf.RESOLUTION).match(/^(\d+)x(\d+)$/i);
        if (rm) {
          width = Number(rm[1]) || 0;
          height = Number(rm[2]) || 0;
        }
      }
      const fpsTag = frameRate >= 50 ? String(Math.round(frameRate)) : '';
      const label = height > 0 ? `${height}p${fpsTag}` : `${Math.max(1, Math.round(bandwidth / 1000))}k`;
      rawVariants.push({
        width,
        height,
        frameRate,
        bandwidth,
        codecs,
        label,
        url: resolveHlsRelativeUrl(line, masterUrl),
      });
      pendingInf = null;
    }
  }

  const hasVideoHeight = rawVariants.some((v) => v.height > 0);
  const filtered = hasVideoHeight
    ? rawVariants.filter((v) => v.height > 0 || /avc1|hev1|hvc1|vp09|av01/i.test(v.codecs))
    : rawVariants;

  const byHeight = new Map();
  const zeroHeight = [];
  for (const v of filtered) {
    if (v.height > 0) {
      const prev = byHeight.get(v.height);
      if (!prev || v.frameRate > prev.frameRate || v.bandwidth > prev.bandwidth) {
        byHeight.set(v.height, v);
      }
    } else {
      zeroHeight.push(v);
    }
  }

  return Array.from(byHeight.values())
    .concat(zeroHeight)
    .sort((a, b) => b.height - a.height || b.bandwidth - a.bandwidth);
}

function parseHlsMediaPlaylist(m3u8Text, playlistUrl) {
  if (!m3u8Text || typeof m3u8Text !== 'string') {
    return { mediaSequence: 0, targetDuration: 2, initUrl: '', segments: [], endList: false };
  }
  const lines = m3u8Text.split(/\r?\n/);
  let mediaSequence = 0;
  let targetDuration = 2;
  let initUrl = '';
  let endList = false;
  let pendingDuration = null;
  let pendingDiscontinuity = false;
  const segments = [];

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) continue;
    if (line.startsWith('#EXT-X-MEDIA-SEQUENCE:')) {
      mediaSequence = parseInt(line.slice('#EXT-X-MEDIA-SEQUENCE:'.length).trim(), 10) || 0;
      continue;
    }
    if (line.startsWith('#EXT-X-TARGETDURATION:')) {
      targetDuration = parseFloat(line.slice('#EXT-X-TARGETDURATION:'.length).trim()) || 2;
      continue;
    }
    if (line.startsWith('#EXT-X-MAP:')) {
      const attrs = parseHlsAttributeList(line.slice('#EXT-X-MAP:'.length));
      if (attrs.URI) {
        initUrl = resolveHlsRelativeUrl(attrs.URI, playlistUrl);
      }
      continue;
    }
    if (line === '#EXT-X-DISCONTINUITY') {
      pendingDiscontinuity = true;
      continue;
    }
    if (line.startsWith('#EXTINF:')) {
      const durRaw = line.slice('#EXTINF:'.length).split(',')[0];
      pendingDuration = parseFloat(durRaw);
      if (!Number.isFinite(pendingDuration)) pendingDuration = targetDuration;
      continue;
    }
    if (line === '#EXT-X-ENDLIST') {
      endList = true;
      continue;
    }
    if (line.startsWith('#')) continue;

    if (pendingDuration !== null) {
      segments.push({
        seq: mediaSequence + segments.length,
        duration: pendingDuration,
        url: resolveHlsRelativeUrl(line, playlistUrl),
        discontinuity: pendingDiscontinuity,
      });
      pendingDuration = null;
      pendingDiscontinuity = false;
    }
  }

  return {
    mediaSequence,
    targetDuration,
    initUrl,
    segments,
    endList,
  };
}

function buildYouTubeEmbedUrl(videoId, startSeconds, autoplay, noCookie, endSeconds) {
  const host = noCookie !== false ? 'https://www.youtube-nocookie.com' : 'https://www.youtube.com';
  const start = Math.max(0, Math.floor(Number(startSeconds) || 0));
  const params = new URLSearchParams({
    enablejsapi: '1',
    fs: '1',
    rel: '0',
    modestbranding: '1',
    playsinline: '1',
    start: String(start),
    autoplay: autoplay ? '1' : '0',
  });
  if (Number.isFinite(endSeconds) && endSeconds > start) {
    params.set('end', String(Math.floor(endSeconds)));
  }
  return `${host}/embed/${videoId}?${params.toString()}`;
}

function buildPlatformEmbedUrl(source, startSeconds, autoplay, noCookie, endSeconds) {
  const start = Math.max(0, Math.floor(Number(startSeconds) || 0));
  if (!source) return '';
  if (source.kind === 'youtube') {
    return buildYouTubeEmbedUrl(source.videoId, start, autoplay, noCookie, endSeconds);
  }
  if (source.kind === 'vimeo') {
    return `https://player.vimeo.com/video/${source.videoId}?autoplay=${autoplay ? '1' : '0'}${start > 0 ? `#t=${start}s` : ''}`;
  }
  if (source.kind === 'bilibili') {
    return `https://player.bilibili.com/player.html?bvid=${source.bvid}&t=${start}&high_quality=1&autoplay=${autoplay ? '1' : '0'}`;
  }
  if (source.kind === 'twitch') {
    const parent = 'localhost';
    if (source.twitchType === 'video') {
      return `https://player.twitch.tv/?video=v${source.twitchId}&parent=${parent}&time=${start}s&autoplay=${autoplay ? 'true' : 'false'}`;
    }
    if (source.twitchType === 'clip') {
      return `https://clips.twitch.tv/embed?clip=${source.twitchId}&parent=${parent}&autoplay=${autoplay ? 'true' : 'false'}`;
    }
    return `https://player.twitch.tv/?channel=${source.twitchId}&parent=${parent}&autoplay=${autoplay ? 'true' : 'false'}`;
  }
  return source.url || '';
}

function buildTimestampMarkdown(mediaSource, rawSeconds, settings, endSeconds) {
  const cfg = settings || DEFAULT_SETTINGS;
  const offset = Number.isFinite(cfg.timestampOffsetSeconds) ? cfg.timestampOffsetSeconds : -2;
  const sec = Math.max(0, Math.floor((Number(rawSeconds) || 0) + offset));
  const hasRange = Number.isFinite(endSeconds) && Math.floor(endSeconds) > sec;
  const endSec = hasRange ? Math.floor(endSeconds) : null;
  const ts = hasRange
    ? `${formatSecondsToTimestamp(sec)}-${formatSecondsToTimestamp(endSec)}`
    : formatSecondsToTimestamp(sec);
  const fragTs = hasRange
    ? `${formatSecondsToTimestamp(sec)},${formatSecondsToTimestamp(endSec)}`
    : formatSecondsToTimestamp(sec);

  let link;
  if (mediaSource && mediaSource.kind === 'youtube' && mediaSource.videoId) {
    link = hasRange
      ? `https://www.youtube.com/watch?v=${mediaSource.videoId}#t=${fragTs}`
      : `https://youtu.be/${mediaSource.videoId}?t=${sec}`;

  } else {
    const baseUrl = (mediaSource && mediaSource.url) || 'media-studio://seek';
    link = baseUrl.includes('?')
      ? `${baseUrl}&t=${sec}${hasRange ? `&end=${endSec}` : ''}`
      : `${baseUrl}#t=${fragTs}`;
  }

  const tpl = (cfg.timestampTemplate || DEFAULT_SETTINGS.timestampTemplate).replace(/\\n/g, '\n');
  return tpl.replace(/\{ts\}/g, ts).replace(/\{link\}/g, link).replace(/\{sec\}/g, String(sec));
}

function computeResumeSeconds(savedSeconds, durationSeconds, nearEndResetSeconds) {
  const saved = Number(savedSeconds) || 0;
  const dur = Number(durationSeconds) || 0;
  const resetWindow = Number.isFinite(nearEndResetSeconds) ? nearEndResetSeconds : 12;
  if (saved < 3) return 0;
  if (dur > 0 && saved >= dur - resetWindow) return 0;
  return saved;
}

function shouldLoopBackToA(currentTime, loopA, loopB) {
  if (!Number.isFinite(loopA) || !Number.isFinite(loopB)) return false;
  if (loopB <= loopA + 0.25) return false;
  return Number(currentTime) >= loopB;
}

function resolveScreenshotFolder(configuredFolder) {
  const cleanCfg = String(configuredFolder || '').trim().replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
  if (cleanCfg && !cleanCfg.startsWith('900.maintenance/')) {
    return cleanCfg;
  }
  return DEFAULT_SCREENSHOT_FOLDER;
}

function buildMediaNoteTargetPath(rawUrl, _hasRawInboxDir, nowMs) {
  const platform = parseOnlineVideoPlatform(rawUrl);
  let safeSlug = `video-${String(nowMs || Date.now()).replace(/[^0-9]/g, '')}`;
  if (platform) {
    if (platform.kind === 'youtube') safeSlug = `youtube-${platform.videoId}`;
    else if (platform.kind === 'vimeo') safeSlug = `vimeo-${platform.videoId}`;
    else if (platform.kind === 'bilibili') safeSlug = `bilibili-${platform.bvid}`;
    else if (platform.kind === 'twitch') safeSlug = `twitch-${platform.twitchId}`;
    else if (platform.kind === 'hls') safeSlug = `hls-${String(nowMs || Date.now()).replace(/[^0-9]/g, '')}`;
  }
  const dir = 'media-notes';
  return {
    slug: safeSlug,
    dir,
    path: `${dir}/${safeSlug}.md`,
  };
}

function buildMediaNoteContent(rawUrl, slug, nowIso) {
  const iso = String(nowIso || new Date().toISOString());
  const dt = iso.slice(0, 16);
  const safeUrl = String(rawUrl || '').replace(/"/g, '\\"');
  return [
    '---',
    `title: "Media Note - ${slug}"`,
    'type:',
    '  - "note"',
    `media_link: "${safeUrl}"`,
    `created: ${dt}`,
    `updated: ${dt}`,
    '---',
    '',
    '### 1. 타임스탬프 메모',
    '',
  ].join('\n');
}

function computeCursorInsertion(lineText, cursorCh, insertText, hasSelection) {
  const raw = String(insertText || '');
  if (hasSelection) return raw;
  const before = String(lineText || '').slice(0, Math.max(0, Number(cursorCh) || 0));
  if (before.trim().length > 0 && /^\s*[-*]\s+/.test(raw) && !raw.startsWith('\n')) {
    return `\n${raw}`;
  }
  return raw;
}

// ============================================================================
// Playlist Management Pure Helpers (exported for automated testing)
// ============================================================================

function normalizePlaylistMediaEntry(input, nowMs) {
  if (!input || typeof input !== 'object') return null;
  const rawUrl = String(input.url || '').trim();
  const parsed = rawUrl ? parseOnlineVideoPlatform(rawUrl) : null;
  const kind = input.kind || input.subkind || (parsed && parsed.kind) || '';
  if (!kind) return null;

  const videoId =
    kind === 'youtube'
      ? input.videoId || (parsed && parsed.videoId) || ''
      : input.videoId || '';
  const videoNo = '';
  const clipUid = '';
  const channelId = String(input.channelId || '');

  let canonicalUrl = rawUrl;
  let canonicalId = '';
  if (kind === 'youtube' && videoId) {
    canonicalUrl = `https://www.youtube.com/watch?v=${videoId}`;
    canonicalId = `youtube:${videoId}`;
  } else if (canonicalUrl) {
    canonicalId = `${kind}:${canonicalUrl}`;
  } else {
    return null;
  }

  const platform = kind === 'youtube' ? 'youtube' : kind === 'twitch' ? 'twitch' : 'web';
  const thumbnail = fixThumbnailUrl(input.thumbnail || '', platform, kind === 'youtube' ? videoId : '');

  return {
    id: canonicalId,
    kind,
    platform,
    videoId: kind === 'youtube' ? videoId : videoNo || clipUid || channelId || videoId,
    videoNo,
    clipUid,
    channelId,
    title: String(input.title || (parsed && parsed.title) || canonicalUrl).trim(),
    channelTitle: String(input.channelTitle || input.platformLabel || '').trim(),
    url: canonicalUrl,
    thumbnail,
    durationSec: Number(input.durationSec) || 0,
    addedAtMs: Number(input.addedAtMs) || Number(nowMs) || Date.now(),
  };
}

function reconstructStarredEntryFromKey(starKey, itemLookup, nowMs) {
  if (!starKey || typeof starKey !== 'string') return null;
  const hit = itemLookup && itemLookup.get(starKey);
  if (hit) {
    return normalizePlaylistMediaEntry(hit, nowMs);
  }
  if (starKey.startsWith('youtube:')) {
    const vid = starKey.slice('youtube:'.length).trim();
    if (!vid) return null;
    if (/^https?:\/\//i.test(vid)) return normalizePlaylistMediaEntry({ url: vid }, nowMs);
    return normalizePlaylistMediaEntry(
      {
        kind: 'youtube',
        videoId: vid,
        url: `https://www.youtube.com/watch?v=${vid}`,
        title: `YouTube (${vid})`,
      },
      nowMs
    );
  }
  return null;
}

function ensurePlaylistsInitialized(settings, rssItems, nowMs) {
  if (!settings || typeof settings !== 'object') return [];
  const now = Number(nowMs) || Date.now();
  if (!Array.isArray(settings.playlists)) {
    settings.playlists = [];
  }

  if (settings.playlists.length === 0) {
    settings.playlists.push({
      id: 'pl_watch_later',
      name: '나중에 볼 영상',
      items: [],
      createdAtMs: now,
      updatedAtMs: now,
    });
  }

  const itemLookup = new Map();
  if (Array.isArray(rssItems)) {
    for (const it of rssItems) {
      if (it && it.id) itemLookup.set(it.id, it);
    }
  }

  const starredObj = settings.localStarredIds && typeof settings.localStarredIds === 'object' ? settings.localStarredIds : {};
  const starredKeys = Object.keys(starredObj).filter((k) => Boolean(starredObj[k]));

  if (!settings._starredMigratedToPlaylists) {
    if (starredKeys.length > 0) {
      let starPl = settings.playlists.find((p) => p.id === 'pl_starred' || p.name === '즐겨찾기');
      if (!starPl) {
        starPl = {
          id: 'pl_starred',
          name: '즐겨찾기',
          items: [],
          createdAtMs: now,
          updatedAtMs: now,
        };
        settings.playlists.push(starPl);
      }
      for (const sk of starredKeys) {
        const entry = reconstructStarredEntryFromKey(sk, itemLookup, now);
        if (entry && !starPl.items.some((x) => x.id === entry.id || x.url === entry.url)) {
          starPl.items.push(entry);
        }
      }
    }
    settings._starredMigratedToPlaylists = true;
  }

  // Enrich fallback titles/thumbnails once RSS items are loaded
  if (itemLookup.size > 0) {
    for (const pl of settings.playlists) {
      if (!Array.isArray(pl.items)) pl.items = [];
      for (const entry of pl.items) {
        const hit = itemLookup.get(entry.id);
        if (hit) {
          if (!entry.channelTitle && hit.channelTitle) entry.channelTitle = hit.channelTitle;
          if (!entry.thumbnail && hit.thumbnail) entry.thumbnail = hit.thumbnail;
          if (/^(YouTube|Twitch|Vimeo|HLS Stream)\s*\(/.test(entry.title || '') && hit.title) {
            entry.title = hit.title;
          }
        }
      }
    }
  }

  return settings.playlists;
}

function createPlaylist(settings, name, nowMs) {
  const cleanName = String(name || '').trim();
  if (!cleanName) return null;
  ensurePlaylistsInitialized(settings, null, nowMs);
  const now = Number(nowMs) || Date.now();
  const existing = settings.playlists.find((p) => p.name === cleanName);
  if (existing) return existing;
  const pl = {
    id: `pl_${now.toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
    name: cleanName,
    items: [],
    createdAtMs: now,
    updatedAtMs: now,
  };
  settings.playlists.push(pl);
  return pl;
}

function renamePlaylist(settings, playlistId, newName, nowMs) {
  const clean = String(newName || '').trim();
  if (!clean || !settings || !Array.isArray(settings.playlists)) return false;
  const pl = settings.playlists.find((p) => p.id === playlistId);
  if (!pl) return false;
  pl.name = clean;
  pl.updatedAtMs = Number(nowMs) || Date.now();
  return true;
}

function deletePlaylist(settings, playlistId, nowMs) {
  if (!settings || !Array.isArray(settings.playlists)) return false;
  const before = settings.playlists.length;
  settings.playlists = settings.playlists.filter((p) => p.id !== playlistId);
  if (settings.playlists.length === 0) {
    ensurePlaylistsInitialized(settings, null, nowMs);
  }
  return settings.playlists.length !== before || before === 1;
}

function isVideoInPlaylist(playlist, mediaOrItem) {
  if (!playlist || !Array.isArray(playlist.items) || !mediaOrItem) return false;
  const norm = normalizePlaylistMediaEntry(mediaOrItem);
  if (!norm) return false;
  return playlist.items.some((x) => x && (x.id === norm.id || x.url === norm.url));
}

function toggleVideoInPlaylist(settings, playlistId, mediaOrItem, nowMs) {
  ensurePlaylistsInitialized(settings, null, nowMs);
  const pl = settings.playlists.find((p) => p.id === playlistId);
  if (!pl) return { added: false, playlist: null, entry: null };
  const norm = normalizePlaylistMediaEntry(mediaOrItem, nowMs);
  if (!norm) return { added: false, playlist: pl, entry: null };
  const now = Number(nowMs) || Date.now();
  const idx = pl.items.findIndex((x) => x && (x.id === norm.id || x.url === norm.url));
  if (idx >= 0) {
    pl.items.splice(idx, 1);
    pl.updatedAtMs = now;
    return { added: false, playlist: pl, entry: norm };
  }
  pl.items.unshift(norm);
  pl.updatedAtMs = now;
  return { added: true, playlist: pl, entry: norm };
}

function removeVideoFromPlaylist(settings, playlistId, itemIdOrUrl, nowMs) {
  if (!settings || !Array.isArray(settings.playlists)) return false;
  const pl = settings.playlists.find((p) => p.id === playlistId);
  if (!pl || !Array.isArray(pl.items)) return false;
  const before = pl.items.length;
  pl.items = pl.items.filter((x) => x && x.id !== itemIdOrUrl && x.url !== itemIdOrUrl);
  if (pl.items.length !== before) {
    pl.updatedAtMs = Number(nowMs) || Date.now();
    return true;
  }
  return false;
}

// ============================================================================
// Navigation History Stack & Channel Context Sync (exported for testing)
// ============================================================================

function computeMediaIdentityKey(src) {
  if (!src) return '';
  if (src.kind === 'youtube') return `yt:${src.videoId}`;

  if (src.kind === 'vimeo') return `vimeo:${src.videoId}`;
  if (src.kind === 'bilibili') return `bili:${src.bvid}`;
  return `url:${src.url || ''}`;
}

function cloneNavSnapshot(snap) {
  if (!snap) return null;
  return Object.assign({}, snap, {
    mediaSource: snap.mediaSource ? Object.assign({}, snap.mediaSource) : null,
    currentFeedItemSnap: snap.currentFeedItemSnap ? Object.assign({}, snap.currentFeedItemSnap) : null,
  });
}

class MediaNavHistory {
  constructor(maxSize) {
    this.maxSize = Number(maxSize) || 50;
    this.entries = [];
    this.index = -1;
  }

  canGoBack() {
    return this.index > 0;
  }

  canGoForward() {
    return this.index >= 0 && this.index < this.entries.length - 1;
  }

  current() {
    return this.index >= 0 ? cloneNavSnapshot(this.entries[this.index]) : null;
  }

  peekBack() {
    return this.canGoBack() ? this.entries[this.index - 1] : null;
  }

  peekForward() {
    return this.canGoForward() ? this.entries[this.index + 1] : null;
  }

  syncCurrent(patch) {
    if (this.index < 0 || this.index >= this.entries.length || !patch) return;
    const cur = this.entries[this.index];
    Object.assign(cur, patch);
    if (patch.mediaSource !== undefined) {
      cur.mediaSource = patch.mediaSource ? Object.assign({}, patch.mediaSource) : null;
    }
    if (patch.currentFeedItemSnap !== undefined) {
      cur.currentFeedItemSnap = patch.currentFeedItemSnap ? Object.assign({}, patch.currentFeedItemSnap) : null;
    }
  }

  isSameDestination(a, b) {
    if (!a || !b) return false;
    if (a.viewMode !== b.viewMode) return false;
    if (a.viewMode === 'hub') {
      return (
        a.hubTab === b.hubTab &&
        (a.selectedFolder || 'all') === (b.selectedFolder || 'all') &&
        (a.selectedChannelKey || null) === (b.selectedChannelKey || null) &&
        (a.selectedPlaylistId || null) === (b.selectedPlaylistId || null) &&
        (a.searchQuery || '') === (b.searchQuery || '')
      );
    }
    return computeMediaIdentityKey(a.mediaSource) === computeMediaIdentityKey(b.mediaSource);
  }

  push(snapshot) {
    if (!snapshot) return;
    const snap = cloneNavSnapshot(snapshot);
    if (this.index >= 0 && this.isSameDestination(this.entries[this.index], snap)) {
      this.entries[this.index] = snap;
      return;
    }
    if (this.index < this.entries.length - 1) {
      this.entries = this.entries.slice(0, this.index + 1);
    }
    this.entries.push(snap);
    if (this.entries.length > this.maxSize) {
      this.entries.shift();
    }
    this.index = this.entries.length - 1;
  }

  goBack(currentPatch) {
    if (!this.canGoBack()) return null;
    if (currentPatch) this.syncCurrent(currentPatch);
    this.index -= 1;
    return cloneNavSnapshot(this.entries[this.index]);
  }

  goForward(currentPatch) {
    if (!this.canGoForward()) return null;
    if (currentPatch) this.syncCurrent(currentPatch);
    this.index += 1;
    return cloneNavSnapshot(this.entries[this.index]);
  }
}

function doesFeedItemMatchSource(item, source) {
  if (!item || !source) return false;
  if (source.kind === 'youtube') {
    return (
      item.platform === 'youtube' &&
      Boolean(source.videoId) &&
      (item.videoId === source.videoId || extractYouTubeVideoId(item.url || '') === source.videoId)
    );
  }
  return Boolean(item.url && source.url && item.url === source.url);
}

function resolveMediaChannelContext(source, currentFeedItem, rssBridge) {
  if (!source) return { feedItem: null, channel: null };
  const channelByKey = (rssBridge && rssBridge.channelByKey) || new Map();
  const items = (rssBridge && rssBridge.items) || [];
  const channels = (rssBridge && rssBridge.channels) || [];

  if (doesFeedItemMatchSource(currentFeedItem, source)) {
    const ch =
      (currentFeedItem.channelKey && channelByKey.get(currentFeedItem.channelKey)) ||
      channels.find((c) => source.channelId && c.channelId === source.channelId) ||
      null;
    return { feedItem: currentFeedItem, channel: ch };
  }

  // Search rssBridge.items for exact video/live match
  const foundItem = items.find((it) => doesFeedItemMatchSource(it, source)) || null;

  if (foundItem) {
    const ch = (foundItem.channelKey && channelByKey.get(foundItem.channelKey)) || null;
    return { feedItem: foundItem, channel: ch };
  }

  // Search rssBridge.channels by channelId
  if (source.channelId) {
    const targetPlat = source.kind === 'youtube' ? 'youtube' : source.kind === 'twitch' ? 'twitch' : '';
    const matchedCh = channels.find(
      (c) => c && c.channelId === source.channelId && (!targetPlat || c.platform === targetPlat)
    );
    if (matchedCh) {
      const synthItem = {
        id: `${matchedCh.platform}:${source.videoId || source.videoNo || source.channelId || source.url}`,
        guid: source.url || '',
        platform: matchedCh.platform,
        subkind: source.kind,
        videoId: source.videoId || source.videoNo || source.channelId || '',
        channelKey: matchedCh.key,
        channelTitle: matchedCh.title,
        channelId: matchedCh.channelId,
        folder: matchedCh.folder || matchedCh.platform,
        feedUrl: matchedCh.url || '',
        title:
          source.title ||
          (source.kind === 'hls' && matchedCh.liveTitle ? `[LIVE] ${matchedCh.liveTitle}` : matchedCh.title),
        url: source.url || '',
        thumbnail: source.thumbnail || '',
        isLive: source.kind === 'hls',
      };
      return { feedItem: synthItem, channel: matchedCh };
    }
  }

  return { feedItem: null, channel: null };
}

function queryDeepAll(root, selector) {
  const out = [];
  const seen = new Set();
  const visit = (node) => {
    if (!node || seen.has(node)) return;
    seen.add(node);
    if (typeof Element !== 'undefined' && node instanceof Element) {
      if (node.matches(selector)) out.push(node);
      for (const child of node.children) visit(child);
      if (node.shadowRoot) visit(node.shadowRoot);
    } else if (node && node.children) {
      for (const child of node.children) visit(child);
    }
  };
  visit(root);
  return out;
}

function resolveYouTubeShortcutAction(evt, ctx) {
  if (!evt || evt.ctrlKey || evt.metaKey) return null;
  const c = ctx || {};
  const code = String(evt.code || '');
  const key = String(evt.key || '');
  const shift = Boolean(evt.shiftKey);
  const alt = Boolean(evt.altKey);
  const seekStep = Number.isFinite(c.seekStepSeconds) && c.seekStepSeconds > 0 ? c.seekStepSeconds : 5;
  const isLive = Boolean(c.isLive);

  if (alt) {
    if (key === 'ArrowLeft' || code === 'ArrowLeft') return { type: 'nav-back' };
    if (key === 'ArrowRight' || code === 'ArrowRight') return { type: 'nav-forward' };
    if (code === 'KeyK') return { type: 'insert-timestamp' };
    if (shift && code === 'KeyV') return { type: 'capture-frame' };
    if (code === 'KeyJ') return { type: 'seek-relative', delta: -seekStep };
    if (code === 'KeyL') return { type: 'seek-relative', delta: seekStep };
    return null;
  }

  // '/' focuses search bar in both Hub and Watch modes (YouTube standard)
  if ((code === 'Slash' || key === '/') && !shift) {
    return { type: 'focus-search' };
  }

  // 'I' toggles floating PiP mini player (Watch <-> Hub), YouTube-style I
  if (code === 'KeyI' && !shift && (c.hasMedia || c.pipActive)) {
    return { type: 'toggle-miniplayer' };
  }

  if (c.viewMode !== 'watch' || !c.hasMedia) return null;

  // 'Escape' closes shortcut help popover if open
  if (code === 'Escape' || key === 'Escape') {
    return { type: 'close-help' };
  }

  // '?' opens shortcut help popover
  if (key === '?' || (code === 'Slash' && shift)) {
    return { type: 'toggle-help' };
  }

  // Shift-modified YouTube playback shortcuts
  if (shift) {
    if (code === 'Comma' || key === '<') return isLive ? null : { type: 'speed-delta', delta: -0.25 };
    if (code === 'Period' || key === '>') return isLive ? null : { type: 'speed-delta', delta: 0.25 };
    if (code === 'KeyN') return { type: 'next-video' };
    if (code === 'KeyP') return { type: 'prev-video' };
    if (code === 'Backspace') return isLive ? null : { type: 'speed-reset', rate: 1 };
    if (code === 'KeyL' && isLive) return { type: 'sync-live' };
    return null;
  }

  // Standard YouTube & Media Studio Watch shortcuts (evt.code works cleanly under Korean IME too!)
  if (code === 'Space' || code === 'KeyK') return { type: 'toggle-play' };
  if (code === 'ArrowLeft' || key === 'ArrowLeft') return isLive ? null : { type: 'seek-relative', delta: -seekStep };
  if (code === 'ArrowRight' || key === 'ArrowRight') return isLive ? null : { type: 'seek-relative', delta: seekStep };
  if (code === 'KeyJ') return isLive ? null : { type: 'seek-relative', delta: -10 };
  if (code === 'KeyL') return isLive ? { type: 'sync-live' } : { type: 'seek-relative', delta: 10 };
  if (code === 'ArrowUp' || key === 'ArrowUp') return { type: 'volume-delta', delta: 0.05 };
  if (code === 'ArrowDown' || key === 'ArrowDown') return { type: 'volume-delta', delta: -0.05 };
  if (code === 'KeyM') return { type: 'toggle-mute' };
  if (code === 'KeyF') return { type: 'toggle-fullscreen' };
  if (code === 'KeyT') return { type: 'toggle-theater' };

  // YouTube 0~9 percentage seek (0 = 0%, 1 = 10%, ..., 9 = 90%)
  const digitMatch = code.match(/^(?:Digit|Numpad)([0-9])$/);
  if (digitMatch) {
    const d = parseInt(digitMatch[1], 10);
    if (isLive) return d === 0 ? { type: 'sync-live' } : null;
    return { type: 'seek-percent', percent: d * 10 };
  }
  if (/^[0-9]$/.test(key)) {
    const d = parseInt(key, 10);
    if (isLive) return d === 0 ? { type: 'sync-live' } : null;
    return { type: 'seek-percent', percent: d * 10 };
  }

  // Home / End (0:00 / video end or live edge)
  if (code === 'Home' || key === 'Home') return isLive ? null : { type: 'seek-start' };
  if (code === 'End' || key === 'End') return isLive ? { type: 'sync-live' } : { type: 'seek-end' };

  // YouTube frame-by-frame stepping (',' previous frame, '.' next frame)
  if (code === 'Comma' || key === ',') return isLive ? null : { type: 'frame-step', frames: -1 };
  if (code === 'Period' || key === '.') return isLive ? null : { type: 'frame-step', frames: 1 };

  // Legacy bracket & reset speed keys
  if (code === 'BracketLeft' || key === '[') return isLive ? null : { type: 'speed-delta', delta: -0.25 };
  if (code === 'BracketRight' || key === ']') return isLive ? null : { type: 'speed-delta', delta: 0.25 };
  if (code === 'Backslash' || key === '\\') return isLive ? null : { type: 'speed-reset', rate: 1 };

  // Media Studio companion actions
  if (code === 'KeyP') return { type: 'save-playlist' };
  if (code === 'KeyN' && c.hasMediaUrl) return { type: 'create-note' };
  if (code === 'KeyD') return { type: 'dock-right' };
  if (code === 'KeyO') return { type: 'open-external' };

  return null;
}

function shouldOpenInNewTab(evt) {
  if (!evt) return false;
  if (evt.type === 'auxclick') return evt.button === 1;
  return Boolean((evt.ctrlKey || evt.metaKey) && (evt.button === undefined || evt.button === 0));
}

function isManagedByMediaStudio(el) {
  if (!el) return false;
  if (el.dataset && el.dataset.msManaged === '1') return true;
  if (typeof el.closest === 'function' && el.closest('.ms-view')) return true;
  return false;
}

function getElectronRemoteSafe() {
  try {
    const electron = require('electron');
    if (electron && electron.remote) return { electron, remote: electron.remote };
    try {
      return { electron, remote: require('@electron/remote') };
    } catch (_err) {
      return { electron, remote: null };
    }
  } catch (_err) {
    return { electron: null, remote: null };
  }
}

// ============================================================================
// Network Helpers & Native CMAF-fMP4 MSE HLS Live Engine
// ============================================================================

async function fetchJsonSafe(url, extraHeaders) {
  try {
    const resp = await obsidian.requestUrl({
      url,
      method: 'GET',
      headers: Object.assign({ 'User-Agent': STREAM_UA, Accept: 'application/json' }, extraHeaders || {}),
      throw: false,
    });
    if (!resp || resp.status < 200 || resp.status >= 300) return null;
    if (resp.json) return resp.json;
    return JSON.parse(resp.text);
  } catch (_err) {
    return null;
  }
}

async function fetchTextSafe(url, extraHeaders) {
  try {
    const resp = await obsidian.requestUrl({
      url,
      method: 'GET',
      headers: Object.assign({ 'User-Agent': STREAM_UA }, extraHeaders || {}),
      throw: false,
    });
    if (!resp || resp.status < 200 || resp.status >= 300) return '';
    return String(resp.text || '');
  } catch (_err) {
    return '';
  }
}

async function fetchBinarySafe(url, extraHeaders) {
  try {
    const resp = await obsidian.requestUrl({
      url,
      method: 'GET',
      headers: Object.assign({ 'User-Agent': STREAM_UA }, extraHeaders || {}),
      throw: false,
    });
    if (!resp || resp.status < 200 || resp.status >= 300 || !resp.arrayBuffer) return null;
    return resp.arrayBuffer;
  } catch (_err) {
    return null;
  }
}

class CmafHlsLiveEngine {
  constructor(videoEl, variant, options) {
    const opts = options || {};
    this.videoEl = videoEl;
    this.variant = variant;
    this.autoPlay = opts.autoPlay !== false;
    this.onFatalError = typeof opts.onFatalError === 'function' ? opts.onFatalError : null;
    this.mediaSource = null;
    this.sourceBuffer = null;
    this.objectUrl = '';
    this._destroyed = false;
    this._pollTimer = null;
    this._polling = false;
    this._initAppended = false;
    this._initUrl = '';
    this._lastAppendedSeq = -1;
    this._initialSynced = false;
    this._consecutiveErrors = 0;
    this._opChain = Promise.resolve();
  }

  start() {
    if (typeof MediaSource === 'undefined' || !this.videoEl || !this.variant || !this.variant.url) {
      if (this.onFatalError) this.onFatalError('MediaSource unavailable');
      return false;
    }
    this.mediaSource = new MediaSource();
    this.objectUrl = URL.createObjectURL(this.mediaSource);
    this.videoEl.src = this.objectUrl;

    this.mediaSource.addEventListener(
      'sourceopen',
      () => {
        if (this._destroyed || !this.mediaSource || this.mediaSource.readyState !== 'open') return;
        const candidates = [
          this.variant.codecs ? `video/mp4; codecs="${this.variant.codecs}"` : '',
          'video/mp4; codecs="avc1.640028,mp4a.40.2"',
          'video/mp4; codecs="avc1.64002A,mp4a.40.2"',
          'video/mp4; codecs="avc1.4D401F,mp4a.40.2"',
          'video/mp4',
        ].filter(Boolean);

        const supportedMime = candidates.find((m) => {
          try {
            return MediaSource.isTypeSupported(m);
          } catch (_err) {
            return false;
          }
        });

        if (!supportedMime) {
          if (this.onFatalError) this.onFatalError('No supported CMAF MP4 codec');
          return;
        }

        try {
          this.sourceBuffer = this.mediaSource.addSourceBuffer(supportedMime);
          this.sourceBuffer.mode = 'segments';
        } catch (err) {
          if (this.onFatalError) this.onFatalError(String(err));
          return;
        }

        this._pollOnce();
        this._pollTimer = window.setInterval(() => this._pollOnce(), 1500);
      },
      { once: true }
    );
    return true;
  }

  _waitUpdateEnd() {
    if (!this.sourceBuffer || !this.sourceBuffer.updating) return Promise.resolve();
    return new Promise((resolve) => {
      const done = () => {
        if (this.sourceBuffer) {
          this.sourceBuffer.removeEventListener('updateend', done);
          this.sourceBuffer.removeEventListener('error', done);
        }
        resolve();
      };
      this.sourceBuffer.addEventListener('updateend', done, { once: true });
      this.sourceBuffer.addEventListener('error', done, { once: true });
    });
  }

  _enqueueBufferOp(taskFn) {
    this._opChain = this._opChain.then(() => taskFn()).catch(() => {});
    return this._opChain;
  }

  async _appendBufferSafe(arrayBuffer) {
    if (this._destroyed || !this.sourceBuffer || !this.mediaSource || this.mediaSource.readyState !== 'open') return;
    await this._waitUpdateEnd();
    if (this._destroyed || !this.sourceBuffer) return;
    try {
      this.sourceBuffer.appendBuffer(arrayBuffer);
      await this._waitUpdateEnd();
    } catch (err) {
      if (err && err.name === 'QuotaExceededError' && this.videoEl && this.videoEl.currentTime > 6) {
        await this._waitUpdateEnd();
        if (!this._destroyed && this.sourceBuffer) {
          this.sourceBuffer.remove(0, Math.max(0, this.videoEl.currentTime - 4));
          await this._waitUpdateEnd();
          if (!this._destroyed && this.sourceBuffer) {
            this.sourceBuffer.appendBuffer(arrayBuffer);
            await this._waitUpdateEnd();
          }
        }
      } else {
        throw err;
      }
    }
  }

  async _pollOnce() {
    if (this._destroyed || this._polling) return;
    this._polling = true;
    try {
      const m3u8Text = await fetchTextSafe(this.variant.url, STREAM_HEADERS);
      if (this._destroyed) return;
      const parsed = parseHlsMediaPlaylist(m3u8Text, this.variant.url);
      if (!m3u8Text || (!parsed.segments.length && !parsed.initUrl)) {
        this._consecutiveErrors += 1;
        if (this._consecutiveErrors >= 5 && this.onFatalError) {
          this.onFatalError('HLS live playlist fetch failed');
        }
        return;
      }
      this._consecutiveErrors = 0;

      let newSegs;
      if (this._lastAppendedSeq < 0) {
        newSegs = parsed.segments.slice(-3);
      } else {
        newSegs = parsed.segments.filter((s) => s.seq > this._lastAppendedSeq);
        if (newSegs.length > 6) {
          newSegs = newSegs.slice(-3);
        }
      }

      const needInit = Boolean(parsed.initUrl && (!this._initAppended || this._initUrl !== parsed.initUrl));
      const fetched = await Promise.all([
        needInit ? fetchBinarySafe(parsed.initUrl, STREAM_HEADERS) : Promise.resolve(null),
        ...newSegs.map((seg) => fetchBinarySafe(seg.url, STREAM_HEADERS)),
      ]);
      if (this._destroyed) return;

      if (needInit) {
        const initBuf = fetched[0];
        if (!initBuf) {
          this._consecutiveErrors += 1;
          return;
        }
        await this._enqueueBufferOp(() => this._appendBufferSafe(initBuf));
        this._initAppended = true;
        this._initUrl = parsed.initUrl;
      }

      for (let i = 0; i < newSegs.length; i += 1) {
        if (this._destroyed) return;
        const segBuf = fetched[i + 1];
        if (!segBuf) continue;
        await this._enqueueBufferOp(() => this._appendBufferSafe(segBuf));
        this._lastAppendedSeq = newSegs[i].seq;

        if (!this._initialSynced && this.videoEl) {
          this._initialSynced = true;
          if (this.autoPlay) {
            this.videoEl.play().catch(() => {});
          }
          if (this.videoEl.buffered && this.videoEl.buffered.length > 0) {
            const bEnd = this.videoEl.buffered.end(this.videoEl.buffered.length - 1);
            if (bEnd > 0.4) {
              this.videoEl.currentTime = Math.max(0, bEnd - 2.2);
            }
          }
        }
      }

      if (this._initialSynced && this.videoEl && this.videoEl.buffered && this.videoEl.buffered.length > 0) {
        const bEnd = this.videoEl.buffered.end(this.videoEl.buffered.length - 1);
        const cur = this.videoEl.currentTime || 0;
        if (!this.videoEl.paused && bEnd - cur > 12) {
          this.videoEl.currentTime = Math.max(0, bEnd - 2.2);
        }
        if (cur > 40) {
          const bStart = this.videoEl.buffered.start(0);
          if (cur - 30 > bStart + 2) {
            const removeEnd = cur - 30;
            await this._enqueueBufferOp(async () => {
              if (this._destroyed || !this.sourceBuffer || !this.mediaSource || this.mediaSource.readyState !== 'open') {
                return;
              }
              await this._waitUpdateEnd();
              if (!this._destroyed && this.sourceBuffer) {
                this.sourceBuffer.remove(0, removeEnd);
                await this._waitUpdateEnd();
              }
            });
          }
        }
      }

      if (parsed.endList && this._pollTimer !== null) {
        window.clearInterval(this._pollTimer);
        this._pollTimer = null;
      }
    } finally {
      this._polling = false;
    }
  }

  syncToLiveEdge() {
    if (!this.videoEl || !this.videoEl.buffered || this.videoEl.buffered.length === 0) return false;
    const bEnd = this.videoEl.buffered.end(this.videoEl.buffered.length - 1);
    this.videoEl.currentTime = Math.max(0, bEnd - 2.0);
    if (this.videoEl.paused) {
      this.videoEl.play().catch(() => {});
    }
    return true;
  }

  destroy() {
    if (this._destroyed) return;
    this._destroyed = true;
    if (this._pollTimer !== null) {
      window.clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
    try {
      if (this.sourceBuffer && this.mediaSource && this.mediaSource.readyState === 'open') {
        if (this.sourceBuffer.updating) this.sourceBuffer.abort();
      }
    } catch (_err) {
      // ignore
    }
    try {
      if (this.videoEl) {
        this.videoEl.pause();
        this.videoEl.removeAttribute('src');
        this.videoEl.load();
      }
    } catch (_err) {
      // ignore
    }
    if (this.objectUrl) {
      try {
        URL.revokeObjectURL(this.objectUrl);
      } catch (_err) {
        // ignore
      }
      this.objectUrl = '';
    }
    this.sourceBuffer = null;
    this.mediaSource = null;
    this.videoEl = null;
  }
}

let _msBlobWorkerSupportCache = null;

function canUseHlsBlobWorker() {
  if (_msBlobWorkerSupportCache !== null) return _msBlobWorkerSupportCache;
  if (typeof Worker !== 'function' || typeof Blob !== 'function' || typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') {
    _msBlobWorkerSupportCache = false;
    return false;
  }
  let blobUrl = '';
  try {
    blobUrl = URL.createObjectURL(new Blob([''], { type: 'text/javascript' }));
    const w = new Worker(blobUrl);
    w.terminate();
    _msBlobWorkerSupportCache = true;
  } catch (_err) {
    _msBlobWorkerSupportCache = false;
  } finally {
    if (blobUrl) {
      try {
        URL.revokeObjectURL(blobUrl);
      } catch (_err) {
        // ignore
      }
    }
  }
  return _msBlobWorkerSupportCache;
}

function loadLocalHlsConstructor(plugin) {
  if (globalThis.__msHlsCtor && typeof globalThis.__msHlsCtor === 'function') {
    return globalThis.__msHlsCtor;
  }
  try {
    const fs = require('fs');
    const path = require('path');
    const candidates = [];
    const adapter = plugin && plugin.app && plugin.app.vault && plugin.app.vault.adapter;
    const basePath = adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : '';
    const manifestDir = plugin && plugin.manifest && plugin.manifest.dir ? plugin.manifest.dir : '';
    if (basePath && manifestDir) {
      candidates.push(path.join(basePath, manifestDir, 'hls.light.min.js'));
    }
    if (basePath) {
      candidates.push(path.join(basePath, '.obsidian', 'plugins', 'media-studio', 'hls.light.min.js'));
    }
    if (typeof __dirname === 'string' && __dirname) {
      candidates.push(path.join(__dirname, 'hls.light.min.js'));
    }
    for (const filePath of candidates) {
      if (!filePath || !fs.existsSync(filePath)) continue;
      const code = fs.readFileSync(filePath, 'utf8');
      const mod = { exports: {} };
      const fn = new Function('module', 'exports', code);
      fn(mod, mod.exports);
      const Ctor = (mod.exports && mod.exports.default) || mod.exports;
      if (typeof Ctor === 'function' && typeof Ctor.isSupported === 'function') {
        globalThis.__msHlsCtor = Ctor;
        return Ctor;
      }
    }
  } catch (_err) {
    // fallback to progressive MP4 if local hls bundle unavailable
  }
  return null;
}

class VodHlsEngine {
  constructor(videoEl, playlistUrl, HlsCtor, options) {
    const opts = options || {};
    this.videoEl = videoEl;
    this.playlistUrl = String(playlistUrl || '').trim();
    this.HlsCtor = HlsCtor;
    this.startPosition = Number.isFinite(opts.startPosition) && opts.startPosition > 0 ? opts.startPosition : -1;
    this.autoPlay = opts.autoPlay !== false;
    this.playbackRate = Number.isFinite(opts.playbackRate) && opts.playbackRate > 0 ? opts.playbackRate : 1;
    this.onManifestReady = typeof opts.onManifestReady === 'function' ? opts.onManifestReady : null;
    this.onFatalError = typeof opts.onFatalError === 'function' ? opts.onFatalError : null;
    this.preferredHeight = Number.isFinite(opts.preferredHeight) && opts.preferredHeight > 0 ? Number(opts.preferredHeight) : 0;
    this.fastStart = opts.fastStart !== false;
    this._preferredApplied = false;
    this.hls = null;
    this._destroyed = false;
    this._mediaRecoveryAttempts = 0;
    this._networkRetryAttempts = 0;
  }

  start() {
    if (
      this._destroyed ||
      !this.videoEl ||
      !this.playlistUrl ||
      typeof this.HlsCtor !== 'function' ||
      !this.HlsCtor.isSupported()
    ) {
      if (this.onFatalError) this.onFatalError('HLS MSE unavailable');
      return false;
    }

    const HlsCtor = this.HlsCtor;
    const BaseLoader = HlsCtor.DefaultConfig && HlsCtor.DefaultConfig.loader;
    const LoaderClass = BaseLoader;

    const hlsConfig = {
      enableWorker: canUseHlsBlobWorker(),
      lowLatencyMode: false,
      startPosition: this.startPosition,
      // Fast first frame: mid-rung start + modest buffer. Preferred height is applied after the first fragment.
      maxBufferLength: 12,
      maxMaxBufferLength: 30,
      maxBufferSize: 40 * 1000 * 1000,
      backBufferLength: 30,
      maxBufferHole: 0.5,
      nudgeMaxRetry: 6,
      fragLoadingMaxRetry: 4,
      fragLoadingRetryDelay: 500,
      fragLoadingTimeOut: 15000,
      manifestLoadingMaxRetry: 3,
      levelLoadingMaxRetry: 3,
      startFragPrefetch: true,
      capLevelToPlayerSize: false,
      testBandwidth: false,
    };
    if (LoaderClass) {
      hlsConfig.loader = LoaderClass;
    }

    const hls = new HlsCtor(hlsConfig);
    this.hls = hls;

    hls.on(HlsCtor.Events.MANIFEST_PARSED, (_event, data) => {
      if (this._destroyed || !this.videoEl) return;
      const levels = (data && Array.isArray(data.levels) && data.levels) || hls.levels || [];
      if (levels.length > 1) {
        if (this.fastStart) {
          const startIdx = pickFastStartLevelIndex(levels, this.preferredHeight);
          if (startIdx >= 0) {
            try {
              hls.startLevel = startIdx;
              hls.nextLevel = startIdx;
            } catch (_err) {
              // ignore
            }
          }
          if (this.preferredHeight > 0 && HlsCtor.Events && HlsCtor.Events.FRAG_LOADED) {
            const applyPreferred = () => {
              if (this._destroyed || this._preferredApplied || !this.hls) return;
              const prefIdx = pickHlsLevelIndex(this.hls.levels || levels, this.preferredHeight);
              if (prefIdx < 0) return;
              this._preferredApplied = true;
              try {
                this.hls.nextLevel = prefIdx;
              } catch (_err) {
                // ignore
              }
            };
            hls.on(HlsCtor.Events.FRAG_LOADED, applyPreferred);
          }
        } else if (this.preferredHeight > 0) {
          const prefIdx = pickHlsLevelIndex(levels, this.preferredHeight);
          if (prefIdx >= 0) {
            this._preferredApplied = true;
            try {
              hls.startLevel = prefIdx;
              hls.nextLevel = prefIdx;
            } catch (_err) {
              // ignore
            }
          }
        }
      }
      if (this.startPosition > 0 && Math.abs((this.videoEl.currentTime || 0) - this.startPosition) > 1.5) {
        try {
          this.videoEl.currentTime = this.startPosition;
        } catch (_err) {
          // ignore
        }
      }
      this.videoEl.playbackRate = this.playbackRate;
      if (this.onManifestReady) {
        try {
          this.onManifestReady(data);
        } catch (_err) {
          // ignore
        }
      }
      if (this.autoPlay) {
        this.videoEl.play().catch(() => {});
      }
    });

    hls.on(HlsCtor.Events.ERROR, (_event, data) => {
      if (this._destroyed || !data || !data.fatal) return;
      const errTypes = HlsCtor.ErrorTypes || {};
      const statusCode = data.response && Number(data.response.code);
      if (data.type === errTypes.MEDIA_ERROR && this._mediaRecoveryAttempts < 2) {
        this._mediaRecoveryAttempts += 1;
        try {
          if (this._mediaRecoveryAttempts === 2 && typeof hls.swapAudioCodec === 'function') {
            hls.swapAudioCodec();
          }
          hls.recoverMediaError();
          return;
        } catch (_err) {
          // fall through to fatal handler
        }
      }
      if (
        data.type === errTypes.NETWORK_ERROR &&
        this._networkRetryAttempts < 1 &&
        statusCode !== 400 &&
        statusCode !== 401 &&
        statusCode !== 403 &&
        statusCode !== 404
      ) {
        this._networkRetryAttempts += 1;
        try {
          hls.startLoad();
          return;
        } catch (_err) {
          // fall through
        }
      }
      const detail = `${data.type || 'HLS_ERROR'}:${data.details || ''}${statusCode ? `(${statusCode})` : ''}`;
      if (this.onFatalError) {
        this.onFatalError(detail);
      }
    });

    hls.on(HlsCtor.Events.MEDIA_ATTACHED, () => {
      if (this._destroyed || !this.hls) return;
      this.hls.loadSource(this.playlistUrl);
    });
    hls.attachMedia(this.videoEl);
    return true;
  }

  setPreferredHeight(preferredHeight, immediate) {
    this.preferredHeight = Number(preferredHeight) || this.preferredHeight;
    this._preferredApplied = false;
    if (!this.hls || !Array.isArray(this.hls.levels) || this.hls.levels.length <= 1) return false;
    const idx = pickHlsLevelIndex(this.hls.levels, this.preferredHeight);
    if (idx < 0) return false;
    this._preferredApplied = true;
    try {
      if (immediate) this.hls.currentLevel = idx;
      else this.hls.nextLevel = idx;
      return true;
    } catch (_err) {
      return false;
    }
  }

  destroy() {
    if (this._destroyed) return;
    this._destroyed = true;
    const hls = this.hls;
    this.hls = null;
    if (hls) {
      try {
        hls.detachMedia();
      } catch (_err) {
        // ignore
      }
      try {
        hls.destroy();
      } catch (_err) {
        // ignore
      }
    }
    this.videoEl = null;
  }
}

const MS_AVATAR_GRADIENTS = [
  ['#282b33', '#1e2027'],
  ['#2a2d36', '#1f222a'],
  ['#252830', '#1b1d24'],
  ['#2c2f38', '#20232b'],
];

function computeChannelAvatarVisual(title, platform) {
  const clean = String(title || '?')
    .replace(/\s*(?:youtube|유튜브|twitch)\s*$/i, '')
    .trim();
  const initial = clean ? Array.from(clean)[0].toUpperCase() : '?';
  let hash = 0;
  for (let i = 0; i < clean.length; i += 1) {
    hash = (hash * 31 + clean.charCodeAt(i)) >>> 0;
  }
  const pair = MS_AVATAR_GRADIENTS[hash % MS_AVATAR_GRADIENTS.length];
  const bgGradient = `linear-gradient(135deg, ${pair[0]}, ${pair[1]})`;
  const ringColor = platform === 'twitch' ? 'rgba(145, 70, 255, 0.35)' : 'rgba(255, 255, 255, 0.12)';
  return { initial, bgGradient, ringColor };
}

function formatCompactCount(num) {
  const n = Number(num) || 0;
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, '')}만`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, '')}K`;
  return String(n);
}

// ============================================================================
// Dynamic RSS Bridge (Zero Hardcoding — Connects to rss-dashboard Plugin & Storage)
// ============================================================================

class RssFeedBridge {
  constructor(app, plugin) {
    this.app = app;
    this.plugin = plugin;
    this.channels = [];
    this.channelByKey = new Map();
    this.items = [];
    this.itemById = new Map();
    this.sourceMode = 'idle';
    this.dataJsonEmptyWarning = false;
    this.lastLoadedMs = 0;
    this._loadingPromise = null;
    this._userStateMap = {};
  }

  getLiveRssPlugin() {
    try {
      return this.app.plugins && typeof this.app.plugins.getPlugin === 'function'
        ? this.app.plugins.getPlugin('rss-dashboard')
        : null;
    } catch (_err) {
      return null;
    }
  }

  async _readJsonAdapter(relPath) {
    try {
      const adapter = this.app.vault.adapter;
      if (!(await adapter.exists(relPath))) return null;
      const raw = await adapter.read(relPath);
      const clean = String(raw || '').replace(/^\uFEFF/, '').trim();
      if (!clean) return { __empty: true };
      return JSON.parse(clean);
    } catch (_err) {
      return null;
    }
  }

  async _resolveRssStorageFolder() {
    const livePlugin = this.getLiveRssPlugin();
    if (livePlugin && livePlugin.settings && livePlugin.settings.metadataStorageFolder) {
      return String(livePlugin.settings.metadataStorageFolder).replace(/^\/+|\/+$/g, '');
    }
    const cfgDir = this.app.vault.configDir || '.obsidian';
    const pointer = await this._readJsonAdapter(`${cfgDir}/plugins/rss-dashboard/data.json`);
    if (pointer && typeof pointer.metadataStorageFolder === 'string' && pointer.metadataStorageFolder.trim()) {
      return pointer.metadataStorageFolder.trim().replace(/^\/+|\/+$/g, '');
    }
    return '.rss-dashboard-data';
  }

  async load(forceReload, onProgress) {
    if (!forceReload && this.lastLoadedMs > 0 && Date.now() - this.lastLoadedMs < 60000 && this.channels.length > 0) {
      return { channels: this.channels, items: this.items, sourceMode: this.sourceMode };
    }
    if (this._loadingPromise) return this._loadingPromise;

    this._loadingPromise = this._loadInternal(onProgress).finally(() => {
      this._loadingPromise = null;
    });
    return this._loadingPromise;
  }

  async _loadInternal(onProgress) {
    this.dataJsonEmptyWarning = false;
    const channelsMap = new Map();
    const itemsMap = new Map();
    const localWatched = this.plugin.settings.localWatchedIds || {};
    const localStarred = this.plugin.settings.localStarredIds || {};

    const livePlugin = this.getLiveRssPlugin();
    const liveFeeds =
      livePlugin && livePlugin.settings && Array.isArray(livePlugin.settings.feeds)
        ? livePlugin.settings.feeds
        : [];

    if (liveFeeds.length > 0) {
      this.sourceMode = 'live-plugin';
      for (const feed of liveFeeds) {
        const sampleLink = Array.isArray(feed.items) && feed.items[0] ? feed.items[0].link : feed.siteUrl || '';
        const cls = classifyRssFeedPlatform(feed.url, sampleLink, feed.folder);
        if (!cls) continue;
        const key = feed.url || `${cls.platform}:${cls.channelId || feed.title}`;
        const ch = {
          key,
          feedId: feed.id || '',
          title: feed.title || cls.channelId || key,
          url: feed.url || '',
          folder: feed.folder || cls.platform,
          platform: cls.platform,
          channelId: cls.channelId,
          siteUrl: feed.siteUrl || cls.siteUrl,
          unreadCount: 0,
          totalCount: 0,
          isLive: false,
          viewerCount: 0,
          liveTitle: '',
          rawFeedRef: feed,
        };
        channelsMap.set(key, ch);
        for (const rawIt of feed.items || []) {
          const norm = normalizeRssVideoItem(rawIt, ch, null, localWatched, localStarred);
          if (norm) itemsMap.set(norm.id, norm);
        }
      }
      this._finalizeIndex(channelsMap, itemsMap);
      return { channels: this.channels, items: this.items, sourceMode: this.sourceMode };
    }

    const storageFolder = await this._resolveRssStorageFolder();
    const cfgDir = this.app.vault.configDir || '.obsidian';
    const adapter = this.app.vault.adapter;

    const uState = await this._readJsonAdapter(`${storageFolder}/user-state.json`);
    this._userStateMap = uState && uState.states && typeof uState.states === 'object' ? uState.states : {};

    const metaData = await this._readJsonAdapter(`${storageFolder}/data.json`);
    const feedMetaByUrl = new Map();
    if (metaData && metaData.__empty) {
      this.dataJsonEmptyWarning = true;
    } else if (metaData && Array.isArray(metaData.feeds) && metaData.feeds.length > 0) {
      this.sourceMode = 'storage-data';
      for (const feed of metaData.feeds) {
        const cls = classifyRssFeedPlatform(feed.url, feed.siteUrl || '', feed.folder);
        if (!cls) continue;
        const key = feed.url;
        const ch = {
          key,
          feedId: feed.id || '',
          title: feed.title || cls.channelId || key,
          url: feed.url || '',
          folder: feed.folder || cls.platform,
          platform: cls.platform,
          channelId: cls.channelId,
          siteUrl: feed.siteUrl || cls.siteUrl,
          unreadCount: 0,
          totalCount: 0,
          isLive: false,
          viewerCount: 0,
          liveTitle: '',
          rawFeedRef: null,
        };
        channelsMap.set(key, ch);
        feedMetaByUrl.set(key, ch);
        for (const rawIt of feed.items || []) {
          const norm = normalizeRssVideoItem(rawIt, ch, this._userStateMap, localWatched, localStarred);
          if (norm) itemsMap.set(norm.id, norm);
        }
      }
    }

    const opmlPath = `${cfgDir}/plugins/rss-dashboard/feeds.opml.backup`;
    if (channelsMap.size === 0 && (await adapter.exists(opmlPath))) {
      try {
        const opmlText = await adapter.read(opmlPath);
        const opmlFeeds = parseOpmlFeeds(opmlText);
        for (const ofeed of opmlFeeds) {
          const ch = {
            key: ofeed.url,
            feedId: '',
            title: ofeed.title,
            url: ofeed.url,
            folder: ofeed.folder,
            platform: ofeed.platform,
            channelId: ofeed.channelId,
            siteUrl: ofeed.siteUrl,
            unreadCount: 0,
            totalCount: 0,
            isLive: false,
            viewerCount: 0,
            liveTitle: '',
            rawFeedRef: null,
          };
          channelsMap.set(ch.key, ch);
          feedMetaByUrl.set(ch.key, ch);
        }
      } catch (_err) {
        // ignore OPML parse failure
      }
    }

    const shardsDir = `${storageFolder}/feeds`;
    if (await adapter.exists(shardsDir)) {
      this.sourceMode = this.sourceMode === 'storage-data' ? 'storage-data' : 'storage-shards';
      const listed = await adapter.list(shardsDir);
      const jsonFiles = (listed && listed.files ? listed.files : []).filter((f) => f.endsWith('.json'));
      const BATCH = 30;
      for (let i = 0; i < jsonFiles.length; i += BATCH) {
        const slice = jsonFiles.slice(i, i + BATCH);
        const docs = await Promise.all(slice.map((fp) => this._readJsonAdapter(fp)));
        for (const sd of docs) {
          if (!sd || sd.__empty || typeof sd !== 'object') continue;
          const fUrl = sd.feedUrl || sd.url || '';
          const its = Array.isArray(sd.items) ? sd.items : [];
          const sampleLink = its[0] ? its[0].link : '';
          let ch = feedMetaByUrl.get(fUrl);
          if (!ch) {
            const cls = classifyRssFeedPlatform(fUrl, sampleLink, '');
            if (!cls) continue;
            const inferredTitle = (its[0] && (its[0].author || its[0].feedTitle)) || cls.channelId || fUrl;
            // Skip empty orphan shard files that have 0 items and only a raw UC... YouTube channel ID
            if (its.length === 0 && isRawYouTubeChannelId(inferredTitle)) {
              const nameCache = (this.plugin && this.plugin.settings && this.plugin.settings.channelNameCache) || {};
              if (!nameCache[cls.channelId]) continue;
            }
            ch = {
              key: fUrl || `${cls.platform}:${sd.feedId || inferredTitle}`,
              feedId: sd.feedId || '',
              title: inferredTitle,
              url: fUrl,
              folder: cls.platform,
              platform: cls.platform,
              channelId: cls.channelId,
              siteUrl: cls.siteUrl,
              unreadCount: 0,
              totalCount: 0,
              isLive: false,
              viewerCount: 0,
              liveTitle: '',
              rawFeedRef: null,
            };
            channelsMap.set(ch.key, ch);
            feedMetaByUrl.set(ch.key, ch);
          } else if (sd.feedId && !ch.feedId) {
            ch.feedId = sd.feedId;
          }

          for (const rawIt of its) {
            const norm = normalizeRssVideoItem(rawIt, ch, this._userStateMap, localWatched, localStarred);
            if (norm) itemsMap.set(norm.id, norm);
          }
        }
        if (typeof onProgress === 'function') {
          onProgress(Math.min(i + BATCH, jsonFiles.length), jsonFiles.length);
        }
        await new Promise((r) => window.setTimeout(r, 0));
      }
    }

    if (channelsMap.size === 0) {
      this.sourceMode = 'none';
    }
    this._finalizeIndex(channelsMap, itemsMap);
    return { channels: this.channels, items: this.items, sourceMode: this.sourceMode };
  }

  _finalizeIndex(channelsMap, itemsMap) {
    const items = Array.from(itemsMap.values());
    const avatarCache = (this.plugin && this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
    const nameCache = (this.plugin && this.plugin.settings && this.plugin.settings.channelNameCache) || {};

    // Reverse-map rich author names from already-loaded feed items (zero network cost!)
    const authorByChannelKey = new Map();
    for (const it of items) {
      if (it && it.channelKey && it.rawAuthor && !isRawYouTubeChannelId(it.rawAuthor)) {
        if (!authorByChannelKey.has(it.channelKey)) {
          authorByChannelKey.set(it.channelKey, it.rawAuthor);
        }
      }
    }

    for (const [k, ch] of Array.from(channelsMap.entries())) {
      ch.totalCount = 0;
      ch.unreadCount = 0;
      const cacheKey = ch.channelId || ch.key;
      if (!ch.avatarUrl && cacheKey && avatarCache[cacheKey]) {
        ch.avatarUrl = avatarCache[cacheKey];
      }
      const preferred = resolvePreferredChannelTitle(
        ch.title,
        authorByChannelKey.get(ch.key) || '',
        ch.channelId,
        nameCache
      );
      if (preferred) {
        ch.title = preferred;
      }
      // Drop unresolved raw UC... ghost channels that have 0 items
      if (ch.platform === 'youtube' && isRawYouTubeChannelId(ch.title) && !authorByChannelKey.has(ch.key)) {
        const hasAnyItem = items.some((it) => it && it.channelKey === k);
        if (!hasAnyItem) {
          channelsMap.delete(k);
        }
      }
    }

    // Second pass: share avatars across duplicate @handle / UC... feeds with identical channel titles (0 network cost!)
    const avatarByTitle = new Map();
    for (const ch of channelsMap.values()) {
      if (ch.avatarUrl && ch.title) {
        const kTitle = ch.title.trim().toLowerCase();
        if (!avatarByTitle.has(kTitle)) avatarByTitle.set(kTitle, ch.avatarUrl);
      }
    }
    for (const ch of channelsMap.values()) {
      if (!ch.avatarUrl && ch.title) {
        const inherited = avatarByTitle.get(ch.title.trim().toLowerCase());
        if (inherited) ch.avatarUrl = inherited;
      }
    }

    for (const it of items) {
      const ch = channelsMap.get(it.channelKey);
      if (ch) {
        if (ch.title && !isRawYouTubeChannelId(ch.title)) {
          it.channelTitle = ch.title;
        }
        ch.totalCount += 1;
        if (!it.read) ch.unreadCount += 1;
        if (it.isLive) {
          ch.isLive = true;
          ch.viewerCount = Math.max(ch.viewerCount || 0, it.viewerCount || 0);
          ch.liveTitle = it.title;
        }
      }
    }
    this.channelByKey = channelsMap;
    this.channels = Array.from(channelsMap.values()).sort((a, b) => {
      if (a.isLive !== b.isLive) return a.isLive ? -1 : 1;
      if (a.platform !== b.platform) return a.platform === 'youtube' ? -1 : 1;
      return String(a.title).localeCompare(String(b.title), 'ko');
    });
    this.itemById = itemsMap;
    this.items = items;
    this.lastLoadedMs = Date.now();
  }

  async prefetchYouTubeChannelMetadata(priorityChannelIds, onUpdated) {
    if (!this._ytMetaTriedIds) this._ytMetaTriedIds = new Set();
    if (!this._ytMetaQueuedIds) this._ytMetaQueuedIds = new Set();
    if (Array.isArray(priorityChannelIds)) {
      for (const id of priorityChannelIds) {
        if (id && !this._ytMetaTriedIds.has(id)) this._ytMetaQueuedIds.add(id);
      }
    }
    if (this._ytMetaPrefetchRunning) return 0;
    if (!this.plugin.settings.channelAvatarCache || typeof this.plugin.settings.channelAvatarCache !== 'object') {
      this.plugin.settings.channelAvatarCache = {};
    }
    if (!this.plugin.settings.channelNameCache || typeof this.plugin.settings.channelNameCache !== 'object') {
      this.plugin.settings.channelNameCache = {};
    }
    const avatarCache = this.plugin.settings.channelAvatarCache;
    const nameCache = this.plugin.settings.channelNameCache;

    const prioSet = new Set(this._ytMetaQueuedIds);
    const getChFetchKey = (c) => c.channelId || c.key;
    const getChPageUrl = (c) => {
      if (c.channelId) return `https://www.youtube.com/channel/${c.channelId}`;
      const raw = String(c.siteUrl || c.url || '').trim();
      const handleMatch = raw.match(/https?:\/\/(?:www\.)?youtube\.com\/(@[^/?#\s]+)/i);
      if (handleMatch) return `https://www.youtube.com/${handleMatch[1]}`;
      return '';
    };
    const candidates = this.channels.filter(
      (c) =>
        c &&
        c.platform === 'youtube' &&
        getChPageUrl(c) &&
        !this._ytMetaTriedIds.has(getChFetchKey(c)) &&
        (!c.avatarUrl || isRawYouTubeChannelId(c.title))
    );
    if (candidates.length === 0) return 0;

    candidates.sort((a, b) => {
      const ap = prioSet.has(getChFetchKey(a)) ? 0 : 1;
      const bp = prioSet.has(getChFetchKey(b)) ? 0 : 1;
      if (ap !== bp) return ap - bp;
      const ar = isRawYouTubeChannelId(a.title) ? 0 : 1;
      const br = isRawYouTubeChannelId(b.title) ? 0 : 1;
      return ar - br;
    });

    const batch = candidates.slice(0, 40);
    for (const ch of batch) this._ytMetaQueuedIds.delete(getChFetchKey(ch));
    this._ytMetaPrefetchRunning = true;
    let updated = 0;
    try {
      let idx = 0;
      const worker = async () => {
        while (idx < batch.length) {
          const ch = batch[idx++];
          const fetchKey = getChFetchKey(ch);
          const pageUrl = getChPageUrl(ch);
          this._ytMetaTriedIds.add(fetchKey);
          try {
            const html = await fetchTextSafe(pageUrl, {
              'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.8',
            });
            if (!html) continue;
            const imgMatch = html.match(/<meta\s+property="og:image"\s+content="([^"]+)"/i);
            const titleMatch = html.match(/<meta\s+property="og:title"\s+content="([^"]+)"/i);
            if (imgMatch && imgMatch[1] && /yt3\.(?:ggpht|googleusercontent)\.com/i.test(imgMatch[1])) {
              const smallAvatar = decodeXmlEntities(imgMatch[1]).replace(/=s\d+-c-/i, '=s88-c-');
              ch.avatarUrl = smallAvatar;
              avatarCache[fetchKey] = smallAvatar;
              if (ch.channelId) avatarCache[ch.channelId] = smallAvatar;
              avatarCache[ch.key] = smallAvatar;
              updated += 1;
            }
            if (titleMatch && titleMatch[1]) {
              const realTitle = decodeXmlEntities(titleMatch[1]).trim();
              if (realTitle && !isRawYouTubeChannelId(realTitle)) {
                nameCache[fetchKey] = realTitle;
                if (isRawYouTubeChannelId(ch.title) || isLowQualityChannelSlug(ch.title)) {
                  ch.title = realTitle;
                  for (const it of this.items) {
                    if (it && it.channelKey === ch.key) it.channelTitle = realTitle;
                  }
                  updated += 1;
                }
              }
            }
          } catch (_err) {
            // ignore
          }
        }
      };
      await Promise.all(Array.from({ length: Math.min(6, batch.length) }, () => worker()));
      if (updated > 0) {
        this.plugin.scheduleSaveSettings();
        if (typeof onUpdated === 'function') onUpdated(updated);
      }
    } finally {
      this._ytMetaPrefetchRunning = false;
    }
    // Drain any queued priority IDs added while batch 1 was running
    if (this._ytMetaQueuedIds.size > 0) {
      const remaining = Array.from(this._ytMetaQueuedIds);
      this.prefetchYouTubeChannelMetadata(remaining, onUpdated).catch(() => {});
    }
    return updated;
  }

  async prefetchYouTubeDurations(videoItems, onUpdated) {
    if (this._ytDurPrefetchRunning) return 0;
    if (!this._ytDurTriedIds) this._ytDurTriedIds = new Set();
    if (!this.plugin.settings.videoDurationCache || typeof this.plugin.settings.videoDurationCache !== 'object') {
      this.plugin.settings.videoDurationCache = {};
    }
    const durCache = this.plugin.settings.videoDurationCache;
    const targets = (videoItems || [])
      .filter(
        (it) =>
          it &&
          it.platform === 'youtube' &&
          !it.isShort &&
          it.videoId &&
          !it.durationSec &&
          !durCache[it.videoId] &&
          !this._ytDurTriedIds.has(it.videoId)
      )
      .slice(0, 16);
    if (targets.length === 0) return 0;

    this._ytDurPrefetchRunning = true;
    let updated = 0;
    try {
      let idx = 0;
      const worker = async () => {
        while (idx < targets.length) {
          const it = targets[idx++];
          this._ytDurTriedIds.add(it.videoId);
          try {
            const html = await fetchTextSafe(`https://www.youtube.com/watch?v=${it.videoId}`);
            if (!html) continue;
            const m = html.match(/"lengthSeconds":"(\d+)"/);
            const sec = m ? parseInt(m[1], 10) : 0;
            if (Number.isFinite(sec) && sec > 0) {
              durCache[it.videoId] = sec;
              it.durationSec = sec;
              updated += 1;
            }
          } catch (_err) {
            // ignore
          }
        }
      };
      await Promise.all(Array.from({ length: Math.min(5, targets.length) }, () => worker()));
      if (updated > 0) {
        this.plugin.scheduleSaveSettings();
        if (typeof onUpdated === 'function') onUpdated(updated);
      }
    } finally {
      this._ytDurPrefetchRunning = false;
    }
    return updated;
  }

  _recomputeChannelCounts() {
    for (const ch of this.channelByKey.values()) {
      ch.totalCount = 0;
      ch.unreadCount = 0;
    }
    for (const it of this.itemById.values()) {
      const ch = this.channelByKey.get(it.channelKey);
      if (ch) {
        ch.totalCount += 1;
        if (!it.read) ch.unreadCount += 1;
      }
    }
    this.items = Array.from(this.itemById.values());
  }

  async refreshSingleChannelLive(channel, opts) {
    if (!channel) return 0;
    const options = opts || {};
    const quiet = Boolean(options.quiet);
    const preserveLiveOnError = options.preserveLiveOnError !== false;
    const localWatched = this.plugin.settings.localWatchedIds || {};
    const localStarred = this.plugin.settings.localStarredIds || {};

    const livePlugin = this.getLiveRssPlugin();
    if (!quiet && livePlugin && channel.rawFeedRef && typeof livePlugin.refreshSelectedFeed === 'function') {
      try {
        await livePlugin.refreshSelectedFeed(channel.rawFeedRef);
        let added = 0;
        for (const rawIt of channel.rawFeedRef.items || []) {
          const norm = normalizeRssVideoItem(rawIt, channel, null, localWatched, localStarred);
          if (norm) {
            this.itemById.set(norm.id, norm);
            added += 1;
          }
        }
        this._recomputeChannelCounts();
        return added;
      } catch (_err) {
        // Fall through to direct RSS / API fetch
      }
    }

    if (channel.platform === 'youtube') {
      const rssUrl =
        channel.url && channel.url.includes('youtube.com/feeds/videos.xml')
          ? channel.url
          : channel.channelId
            ? `https://www.youtube.com/feeds/videos.xml?channel_id=${channel.channelId}`
            : '';
      if (!rssUrl) return 0;
      const xml = await fetchTextSafe(rssUrl);
      if (!xml) return 0;
      const rawItems = parseYouTubeAtomXml(xml, channel);
      let count = 0;
      for (const rawIt of rawItems) {
        const norm = normalizeRssVideoItem(rawIt, channel, this._userStateMap, localWatched, localStarred);
        if (norm) {
          this.itemById.set(norm.id, norm);
          count += 1;
        }
      }
      this._recomputeChannelCounts();
      return count;
    }

    return 0;
  }

  async refreshChannelsBatch(targetChannels, maxCount, onProgress) {
    const list = (targetChannels || []).slice(0, maxCount || 20);
    const CONCURRENCY = 5;
    let idx = 0;
    let updatedItems = 0;
    const worker = async () => {
      while (idx < list.length) {
        const ch = list[idx++];
        try {
          updatedItems += await this.refreshSingleChannelLive(ch, { quiet: true, preserveLiveOnError: true });
        } catch (_err) {
          // ignore
        }
        if (typeof onProgress === 'function') onProgress(idx, list.length);
      }
    };
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, list.length) }, () => worker()));
    return updatedItems;
  }

  async markItemState(item, patch) {
    if (!item) return;
    if (typeof patch.read === 'boolean') {
      item.read = patch.read;
      if (patch.read) this.plugin.settings.localWatchedIds[item.id] = true;
      else delete this.plugin.settings.localWatchedIds[item.id];
    }
    if (typeof patch.starred === 'boolean') {
      item.starred = patch.starred;
      if (patch.starred) this.plugin.settings.localStarredIds[item.id] = true;
      else delete this.plugin.settings.localStarredIds[item.id];
    }
    this.plugin.scheduleSaveSettings();
    this._recomputeChannelCounts();

    const livePlugin = this.getLiveRssPlugin();
    if (livePlugin && typeof livePlugin.updateArticle === 'function' && item.guid && item.feedUrl) {
      try {
        await livePlugin.updateArticle(item.guid, item.feedUrl, patch, true);
      } catch (_err) {
        // ignore if rss-dashboard not loaded
      }
    }
  }
}

// ============================================================================
// Playlist Modals (Save to Playlist Picker & Create/Rename Prompt)
// ============================================================================

class PlaylistPromptModal extends obsidian.Modal {
  constructor(app, titleText, initialValue, submitLabel, onSubmit) {
    super(app);
    this.titleText = titleText;
    this.initialValue = initialValue || '';
    this.submitLabel = submitLabel || '확인';
    this.onSubmit = onSubmit;
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.addClass('ms-modal-form');
    contentEl.createEl('h3', { text: this.titleText });

    const row = contentEl.createDiv({ cls: 'ms-pl-create-row' });
    const input = row.createEl('input', {
      type: 'text',
      placeholder: '플레이리스트 이름 입력...',
      value: this.initialValue,
    });
    const submitBtn = row.createEl('button', { cls: 'mod-cta', text: this.submitLabel });

    const commit = () => {
      const val = input.value.trim();
      if (!val) return;
      if (typeof this.onSubmit === 'function') this.onSubmit(val);
      this.close();
    };

    submitBtn.addEventListener('click', commit);
    input.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter') {
        evt.preventDefault();
        commit();
      }
    });
    window.setTimeout(() => {
      input.focus();
      input.select();
    }, 10);
  }
}

class PlaylistPickerModal extends obsidian.Modal {
  constructor(app, plugin, mediaOrItem, onChanged) {
    super(app);
    this.plugin = plugin;
    this.mediaOrItem = mediaOrItem;
    this.onChanged = onChanged;
  }

  onOpen() {
    ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
    const entry = normalizePlaylistMediaEntry(this.mediaOrItem);
    const { contentEl } = this;
    contentEl.empty();
    contentEl.addClass('ms-modal-form');
    contentEl.createEl('h3', { text: '플레이리스트에 저장' });

    if (entry) {
      contentEl.createDiv({ cls: 'ms-modal-sub', text: entry.title });
    }

    const listEl = contentEl.createDiv({ cls: 'ms-playlist-list' });
    const renderRows = () => {
      listEl.empty();
      for (const pl of this.plugin.settings.playlists) {
        const row = listEl.createDiv({ cls: 'ms-pl-row' });
        const left = row.createDiv({ cls: 'ms-pl-row-left' });
        const cb = left.createEl('input', { type: 'checkbox' });
        cb.checked = isVideoInPlaylist(pl, entry);
        left.createSpan({ cls: 'ms-pl-row-name', text: pl.name });
        const countBadge = row.createSpan({ cls: 'ms-ch-badge', text: `${pl.items.length}개` });

        const toggle = () => {
          const res = toggleVideoInPlaylist(this.plugin.settings, pl.id, this.mediaOrItem);
          cb.checked = res.added;
          countBadge.setText(`${pl.items.length}개`);
          this.plugin.scheduleSaveSettings();
          new obsidian.Notice(
            res.added ? `'${pl.name}' 플레이리스트에 저장됨` : `'${pl.name}' 플레이리스트에서 제거됨`
          );
          if (typeof this.onChanged === 'function') this.onChanged();
        };

        row.addEventListener('click', (evt) => {
          if (evt.target === cb) return;
          toggle();
        });
        cb.addEventListener('change', toggle);
      }
    };
    renderRows();

    const createRow = contentEl.createDiv({ cls: 'ms-pl-create-row' });
    const newInput = createRow.createEl('input', {
      type: 'text',
      placeholder: '새 플레이리스트 이름...',
    });
    const createBtn = createRow.createEl('button', { cls: 'ms-btn is-active', text: '+ 새 목록 생성 후 저장' });

    const doCreateAndSave = () => {
      const name = newInput.value.trim();
      if (!name) return;
      const pl = createPlaylist(this.plugin.settings, name);
      if (!pl) return;
      if (!isVideoInPlaylist(pl, entry)) {
        toggleVideoInPlaylist(this.plugin.settings, pl.id, this.mediaOrItem);
      }
      this.plugin.scheduleSaveSettings();
      new obsidian.Notice(`'${pl.name}' 플레이리스트 생성 및 저장됨`);
      newInput.value = '';
      renderRows();
      if (typeof this.onChanged === 'function') this.onChanged();
      this.close();
    };

    createBtn.addEventListener('click', doCreateAndSave);
    newInput.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter') {
        evt.preventDefault();
        doCreateAndSave();
      }
    });

    if (entry && entry.kind === 'youtube' && entry.videoId) {
      const extRow = contentEl.createDiv({ cls: 'ms-pl-ext-row' });
      const extLink = extRow.createSpan({
        cls: 'ms-pl-ext-link',
        text: 'YouTube 웹 재생목록에 저장 ↗',
      });
      extLink.addEventListener('click', () => {
        window.open(`https://www.youtube.com/watch?v=${entry.videoId}`, '_blank');
      });
    }
  }
}

// ============================================================================
// Mini YouTube + RSS + HLS Unified View (RSS Hub + Live/HLS + Playlists + Nav Stack)
// ============================================================================


function silenceMediaElement(el) {
  if (!el) return;
  try {
    if (typeof el.pause === "function") el.pause();
  } catch (_err) {
    // ignore
  }
  try {
    el.muted = true;
    el.defaultMuted = true;
    if ("volume" in el) el.volume = 0;
    if (el.removeAttribute) el.removeAttribute("autoplay");
    const tag = String(el.tagName || "").toUpperCase();
    if (tag === "VIDEO" || tag === "AUDIO") {
      try { el.removeAttribute("src"); } catch (_err2) {}
      try { while (el.firstChild) el.removeChild(el.firstChild); } catch (_err3) {}
      try { el.load(); } catch (_err4) {}
    } else if (tag === "IFRAME" || tag === "WEBVIEW") {
      try { el.src = "about:blank"; } catch (_err5) {}
    }
  } catch (_err6) {}
}

function cleanupOrphanMediaStudioPlayers() {
  if (typeof document === "undefined") return;
  const pips = document.querySelectorAll(".ms-pip-player");
  for (const pip of Array.from(pips)) {
    pip.querySelectorAll("video, audio, iframe, webview").forEach(silenceMediaElement);
    try { pip.remove(); } catch (_err) {}
  }
}

class MediaStudioView extends obsidian.ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.viewMode = 'hub'; // 'hub' | 'watch'
    this.mediaSource = null;
    this.currentFeedItem = null;
    this.activePlaylistId = null;
    this.mediaEl = null;
    this.ytIframe = null;
    this.embedIframe = null;
    this.ytPlayerId = 'ms_' + Math.random().toString(36).slice(2, 9);
    this.ytHandshakeReady = false;
    this._ytUseNoCookie = Boolean(plugin.settings.preferNoCookieYoutube);
    this._ytFallbackTried = false;
    this._ytSpeedNoticeShown = false;
    this._ytPendingOps = null;
    this._lastYtState = -1;
    this._stageOverlayEl = null;
    this._streamTracks = [];
    this._liveEngine = null;
    this._vodHlsEngine = null;
    this._channelVodFetchedSet = new Set();
    this.currentTime = 0;
    this.duration = 0;
    this.isPlaying = false;
    this.speed = plugin.settings.defaultSpeed || 1;
    this._lastSavePosMs = 0;
    this._ytMsgHandler = null;
    this._docClickClosePopover = null;
    this._docKeydownHandler = null;
    this._osdHideTimer = null;
    this._lastUpNextCandidates = [];
    this._nativeBackBtn = null;
    this._nativeFwdBtn = null;
    this._nativeNavClickHandler = null;

    // Navigation History Stack
    this._navStack = new MediaNavHistory(50);
    this._suppressNavPush = false;
    this._lastHubScrollTop = 0;

    // Hub & Watch UI state
    this.hubTab = 'all'; // 'all' | 'youtube' | 'algo' | 'playlists' | 'recent'
    this.selectedFolder = 'all';
    this.selectedChannelKey = null;
    this.selectedPlaylistId = null;
    this.ytSmartMode = true;
    this.selectedAiCategoryId = 'all';
    this.algoNewChannelOnly = true;
    this.algoEmergingOnly = false;
    this._isAlgoRefreshing = false;
    this.searchQuery = '';
    this.channelSearchQuery = '';
    this.unreadOnly = false;
    this.liveOnly = false;
    this.daysLimit = 0;
    this.sortBy = 'newest';
    this.hideShorts = Boolean(plugin.settings.hideYoutubeShorts);
    this.sidebarCollapsed = Boolean(plugin.settings.sidebarCollapsed);
    this.upNextCollapsed = Boolean(plugin.settings.upNextCollapsed);
    this.visibleLimit = PAGE_SIZE;
    this._collapsedFolders = new Set();
    this._isRefreshing = false;
    this._statusText = '';
    this._pinnedFeedItemIds = new Set();
    this._pendingNewItemCount = 0;
    this.newItemsBannerEl = null;
    this._shortcutPopoverEl = null;
    this._cardMenuEl = null;
    this._refreshBtnEl = null;
  }

  get _navHistory() {
    return this._navStack.entries;
  }

  get _navIndex() {
    return this._navStack.index;
  }

  getViewType() {
    return VIEW_TYPE_MEDIA_STUDIO;
  }

  getDisplayText() {
    if (this.viewMode === 'watch' && this.mediaSource) {
      return `Media · ${this.mediaSource.title}`;
    }
    return 'Media Studio · YouTube & RSS';
  }

  getIcon() {
    return 'play-circle';
  }

  getState() {
    return {
      viewMode: this.viewMode,
      hubTab: this.hubTab,
      selectedFolder: this.selectedFolder,
      selectedChannelKey: this.selectedChannelKey,
      selectedPlaylistId: this.selectedPlaylistId,
      mediaSource: this.mediaSource ? Object.assign({}, this.mediaSource) : null,
      savedTime: Math.floor(this.currentTime || 0),
    };
  }

  async setState(state, result) {
    if (state && typeof state === 'object') {
      if (state.hubTab) this.hubTab = state.hubTab;
      if (state.selectedFolder) this.selectedFolder = state.selectedFolder;
      this.selectedChannelKey = state.selectedChannelKey || null;
      this.selectedPlaylistId = state.selectedPlaylistId || null;
      this._syncTabButtonsUi();
      // Workspace restore must never remount or autoplay the last watch session.
      this.showHubMode(true);
    }
    if (typeof super.setState === 'function') {
      await super.setState(state, result);
    }
  }

  async onOpen() {
    cleanupOrphanMediaStudioPlayers();
    this._ytMsgHandler = (evt) => this._onYouTubeMessage(evt);
    window.addEventListener('message', this._ytMsgHandler);
    this._docClickClosePopover = (evt) => {
      if (
        this._shortcutPopoverEl &&
        evt.target &&
        typeof evt.target.closest === 'function' &&
        !evt.target.closest('.ms-shortcut-popover') &&
        !evt.target.closest('.ms-help-btn')
      ) {
        this._shortcutPopoverEl.remove();
        this._shortcutPopoverEl = null;
      }
      if (
        this._cardMenuEl &&
        evt.target &&
        typeof evt.target.closest === 'function' &&
        !evt.target.closest('.ms-card-menu') &&
        !evt.target.closest('.ms-card-more-btn')
      ) {
        this._closeCardActionMenu();
      }
    };
    document.addEventListener('pointerdown', this._docClickClosePopover);
    this._docKeydownHandler = (evt) => this._handleGlobalShortcutKeydown(evt);
    document.addEventListener('keydown', this._docKeydownHandler);

    ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
    this.renderRootShell();
    this._bindNativeLeafHeaderButtons();
    if (this._navStack.entries.length === 0) {
      this._pushNavSnapshot();
    }
    this._bindPipLeafWatcher();
    await this.ensureRssLoaded(false);
    ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
  }

  async onClose() {
    this._exitPip({ restore: false, pause: true, remove: true });
    this._closeCardActionMenu();
    this._saveCurrentPosition(true);
    this._destroyActiveLiveEngine();
    this._unbindNativeLeafHeaderButtons();
    if (this._ytMsgHandler) {
      window.removeEventListener('message', this._ytMsgHandler);
      this._ytMsgHandler = null;
    }
    if (this._docClickClosePopover) {
      document.removeEventListener('pointerdown', this._docClickClosePopover);
      this._docClickClosePopover = null;
    }
    if (this._docKeydownHandler) {
      document.removeEventListener('keydown', this._docKeydownHandler);
      this._docKeydownHandler = null;
    }
    if (this._osdHideTimer) {
      window.clearTimeout(this._osdHideTimer);
      this._osdHideTimer = null;
    }
    if (this.plugin && this.plugin._lastFocusedPlayerView === this) {
      this.plugin._lastFocusedPlayerView = null;
    }
    this.mediaEl = null;
    this.ytIframe = null;
    this.embedIframe = null;
  }

  // === Navigation History & Native Leaf Header Integration ===

  canGoBack() {
    return this._navStack.canGoBack();
  }

  canGoForward() {
    return this._navStack.canGoForward();
  }

  _computeSnapshotLabel() {
    if (this.viewMode === 'watch' && this.mediaSource) {
      return this.mediaSource.title || '영상 시청';
    }
    if (this.hubTab === 'playlists') {
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId);
      return pl ? `플레이리스트: ${pl.name}` : '플레이리스트';
    }
    if (this.selectedChannelKey) {
      const ch = this.plugin.rssBridge.channelByKey.get(this.selectedChannelKey);
      return ch ? ch.title : '구독 채널';
    }
    if (this.selectedFolder && this.selectedFolder !== 'all') {
      return this.selectedFolder;
    }
    const labels = {
      all: '피드 홈',
      youtube: 'YouTube 구독',
      recent: '시청기록',
    };
    return labels[this.hubTab] || '피드 홈';
  }

  _captureCurrentPatch() {
    const scrollTop =
      this.viewMode === 'hub' && this.gridScrollEl
        ? this.gridScrollEl.scrollTop
        : this._lastHubScrollTop || 0;
    if (this.viewMode === 'hub') {
      this._lastHubScrollTop = scrollTop;
    }
    return {
      visibleLimit: this.visibleLimit,
      gridScrollTop: scrollTop,
      savedTime: Math.floor(this.currentTime || 0),
      unreadOnly: this.unreadOnly,
      liveOnly: this.liveOnly,
      daysLimit: this.daysLimit,
      searchQuery: this.searchQuery,
      label: this._computeSnapshotLabel(),
    };
  }

  _captureNavSnapshot() {
    const scrollTop =
      this.viewMode === 'hub' && this.gridScrollEl
        ? this.gridScrollEl.scrollTop
        : this._lastHubScrollTop || 0;
    return {
      viewMode: this.viewMode,
      hubTab: this.hubTab,
      selectedFolder: this.selectedFolder,
      selectedChannelKey: this.selectedChannelKey,
      selectedPlaylistId: this.selectedPlaylistId,
      ytSmartMode: this.ytSmartMode,
      selectedAiCategoryId: this.selectedAiCategoryId,
      algoNewChannelOnly: this.algoNewChannelOnly,
      algoEmergingOnly: this.algoEmergingOnly,
      searchQuery: this.searchQuery,
      unreadOnly: this.unreadOnly,
      liveOnly: this.liveOnly,
      daysLimit: this.daysLimit,
      visibleLimit: this.visibleLimit,
      gridScrollTop: scrollTop,
      mediaSource: this.mediaSource ? Object.assign({}, this.mediaSource) : null,
      currentFeedItemId: this.currentFeedItem ? this.currentFeedItem.id : '',
      currentFeedItemSnap: this.currentFeedItem ? Object.assign({}, this.currentFeedItem) : null,
      activePlaylistId: this.activePlaylistId || null,
      savedTime: Math.floor(this.currentTime || 0),
      label: this._computeSnapshotLabel(),
    };
  }

  _syncCurrentNavSnapshot() {
    if (this._suppressNavPush) return;
    this._navStack.syncCurrent(this._captureCurrentPatch());
  }

  _pushNavSnapshot() {
    if (this._suppressNavPush) {
      this._updateNavButtonsUi();
      return;
    }
    this._navStack.push(this._captureNavSnapshot());
    this._updateNavButtonsUi();
  }

  async _restoreNavSnapshot(snap) {
    if (!snap) return;
    this._suppressNavPush = true;
    try {
      this.hubTab = snap.hubTab || 'all';
      this.selectedFolder = snap.selectedFolder || 'all';
      this.selectedChannelKey = snap.selectedChannelKey || null;
      this.selectedPlaylistId = snap.selectedPlaylistId || null;
      if (typeof snap.ytSmartMode === 'boolean') this.ytSmartMode = snap.ytSmartMode;
      this.selectedAiCategoryId = snap.selectedAiCategoryId || 'all';
      if (typeof snap.algoNewChannelOnly === 'boolean') this.algoNewChannelOnly = snap.algoNewChannelOnly;
      if (typeof snap.algoEmergingOnly === 'boolean') this.algoEmergingOnly = snap.algoEmergingOnly;
      this.searchQuery = snap.searchQuery || '';
      this.unreadOnly = Boolean(snap.unreadOnly);
      this.liveOnly = Boolean(snap.liveOnly);
      this.daysLimit = Number(snap.daysLimit) || 0;
      this.visibleLimit = Number(snap.visibleLimit) || PAGE_SIZE;
      this._lastHubScrollTop = Number(snap.gridScrollTop) || 0;
      if (this.searchInputEl && this.searchInputEl.value !== this.searchQuery) {
        this.searchInputEl.value = this.searchQuery;
      }
      this._syncTabButtonsUi();
      this._syncChipButtonsUi();

      if (snap.viewMode === 'watch' && snap.mediaSource) {
        this.activePlaylistId = snap.activePlaylistId || null;
        this.currentFeedItem =
          (snap.currentFeedItemId && this.plugin.rssBridge.itemById.get(snap.currentFeedItemId)) ||
          snap.currentFeedItemSnap ||
          null;
        const alreadyMounted =
          computeMediaIdentityKey(this.mediaSource) === computeMediaIdentityKey(snap.mediaSource) &&
          (this.mediaEl || this.ytIframe || this.embedIframe);
        if (alreadyMounted) {
          this.showWatchMode(true);
        } else {
          await this.loadMedia(snap.mediaSource, snap.savedTime > 0 ? snap.savedTime : -1, true);
        }
      } else {
        this.showHubMode(true);
        this._renderSidebarChannels();
        this._renderVideoGrid();
        const targetScroll = Number(snap.gridScrollTop) || 0;
        if (this.gridScrollEl) {
          this.gridScrollEl.scrollTop = targetScroll;
          if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
            window.requestAnimationFrame(() => {
              if (this.gridScrollEl && this.viewMode === 'hub') {
                this.gridScrollEl.scrollTop = targetScroll;
              }
            });
          }
        }
      }
    } finally {
      this._suppressNavPush = false;
      this._updateNavButtonsUi();
    }
  }

  async goBack() {
    if (!this.canGoBack()) return false;
    const snap = this._navStack.goBack(this._captureCurrentPatch());
    if (!snap) return false;
    await this._restoreNavSnapshot(snap);
    return true;
  }

  async goForward() {
    if (!this.canGoForward()) return false;
    const snap = this._navStack.goForward(this._captureCurrentPatch());
    if (!snap) return false;
    await this._restoreNavSnapshot(snap);
    return true;
  }

  navigateToHub() {
    if (this.viewMode === 'hub') return;
    this._syncCurrentNavSnapshot();
    this.showHubMode(true);
    this._pushNavSnapshot();
  }

  navigateToWatchCurrent() {
    if (!this.mediaSource) return;
    this._syncCurrentNavSnapshot();
    this.showWatchMode(true);
    this._pushNavSnapshot();
  }

  _bindNativeLeafHeaderButtons() {
    this._unbindNativeLeafHeaderButtons();
    const host = this.containerEl || (this.leaf && this.leaf.view && this.leaf.view.containerEl);
    if (!host || typeof host.querySelector !== 'function') return;
    const navWrap = host.querySelector('.view-header-nav-buttons');
    if (!navWrap) return;

    const icons = Array.from(navWrap.querySelectorAll('.clickable-icon'));
    this._nativeBackBtn =
      navWrap.querySelector('.clickable-icon[aria-label*="back" i], .clickable-icon[aria-label*="뒤로"]') ||
      icons[0] ||
      null;
    this._nativeFwdBtn =
      navWrap.querySelector('.clickable-icon[aria-label*="forward" i], .clickable-icon[aria-label*="앞으로"]') ||
      icons[1] ||
      null;

    this._nativeNavClickHandler = (evt) => {
      const t = evt.target && typeof evt.target.closest === 'function' ? evt.target.closest('.clickable-icon') : null;
      if (!t) return;
      if (t === this._nativeBackBtn && this.canGoBack()) {
        evt.preventDefault();
        evt.stopPropagation();
        if (typeof evt.stopImmediatePropagation === 'function') evt.stopImmediatePropagation();
        this.goBack();
      } else if (t === this._nativeFwdBtn && this.canGoForward()) {
        evt.preventDefault();
        evt.stopPropagation();
        if (typeof evt.stopImmediatePropagation === 'function') evt.stopImmediatePropagation();
        this.goForward();
      }
    };
    navWrap.addEventListener('click', this._nativeNavClickHandler, { capture: true });
    this._updateNavButtonsUi();
  }

  _unbindNativeLeafHeaderButtons() {
    const host = this.containerEl || (this.leaf && this.leaf.view && this.leaf.view.containerEl);
    const navWrap = host && typeof host.querySelector === 'function' ? host.querySelector('.view-header-nav-buttons') : null;
    if (navWrap && this._nativeNavClickHandler) {
      navWrap.removeEventListener('click', this._nativeNavClickHandler, { capture: true });
    }
    this._nativeNavClickHandler = null;
    this._nativeBackBtn = null;
    this._nativeFwdBtn = null;
  }

  _updateNavButtonsUi() {
    const backEntry = this._navStack.peekBack();
    const fwdEntry = this._navStack.peekForward();
    const hasBack = Boolean(backEntry);
    const hasFwd = Boolean(fwdEntry);

    if (this.navBackBtn) {
      this.navBackBtn.toggleClass('is-disabled', !hasBack);
      this.navBackBtn.setAttribute(
        'title',
        hasBack ? `이전 화면: ${backEntry.label} (Alt+←)` : '이전 화면 없음'
      );
    }
    if (this.navFwdBtn) {
      this.navFwdBtn.toggleClass('is-disabled', !hasFwd);
      this.navFwdBtn.setAttribute(
        'title',
        hasFwd ? `다음 화면: ${fwdEntry.label} (Alt+→)` : '다음 화면 없음'
      );
    }
    if (this.watchBackBtn) {
      this.watchBackBtn.setAttribute(
        'title',
        hasBack ? `이전 화면: ${backEntry.label} (Alt+←)` : '피드 홈으로 돌아가기 (Alt+←)'
      );
    }

    // Sync Obsidian's native leaf header <- / -> icons
    if (this._nativeBackBtn) {
      const leafHasBack = Boolean(
        this.leaf && this.leaf.history && Array.isArray(this.leaf.history.backHistory) && this.leaf.history.backHistory.length > 0
      );
      const enableBack = hasBack || leafHasBack;
      this._nativeBackBtn.classList.toggle('is-disabled', !enableBack);
      if (enableBack) this._nativeBackBtn.removeAttribute('aria-disabled');
      else this._nativeBackBtn.setAttribute('aria-disabled', 'true');
    }
    if (this._nativeFwdBtn) {
      const leafHasFwd = Boolean(
        this.leaf && this.leaf.history && Array.isArray(this.leaf.history.forwardHistory) && this.leaf.history.forwardHistory.length > 0
      );
      const enableFwd = hasFwd || leafHasFwd;
      this._nativeFwdBtn.classList.toggle('is-disabled', !enableFwd);
      if (enableFwd) this._nativeFwdBtn.removeAttribute('aria-disabled');
      else this._nativeFwdBtn.setAttribute('aria-disabled', 'true');
    }
  }

  _syncTabButtonsUi() {
    if (this.contentEl) {
      this.contentEl.dataset.msTab = this.hubTab || 'all';
    }
    if (!this.tabButtons) return;
    for (const [k, btn] of Object.entries(this.tabButtons)) {
      btn.toggleClass('is-active', k === this.hubTab);
    }
  }

  _syncChipButtonsUi() {
    if (!this._chipUpdaters) return;
    for (const fn of this._chipUpdaters) fn();
  }

  setStatusText(msg) {
    this._statusText = msg || '';
    if (this.statusBannerEl) {
      this.statusBannerEl.setText(this._statusText);
      this.statusBannerEl.style.display = this._statusText ? '' : 'none';
    }
    if (this._refreshBtnEl) {
      this._refreshBtnEl.setAttribute(
        'title',
        this._statusText
          ? `실시간 RSS 피드 새로고침 (${this._statusText})`
          : '선택된 채널(또는 현재 탭 상위 채널) 실시간 RSS 피드 새로고침'
      );
    }
  }

  async ensureRssLoaded(forceReload) {
    this.setStatusText('구독 피드 동기화 중...');
    await this.plugin.loadSmartFeed(Boolean(forceReload));
    const res = await this.plugin.rssBridge.load(forceReload, (done, total) => {
      this.setStatusText(`피드 로딩 (${done}/${total})`);
    });
    const ytCh = res.channels.filter((c) => c.platform === 'youtube').length;
    this.setStatusText(`채널 ${res.channels.length} · 영상 ${res.items.length.toLocaleString()}개`);
    this._renderSidebarChannels();
    this._renderVideoGrid();

    // Non-blocking real YouTube channel avatar & title prefetch (patch in-place — zero thumbnail flash!)
    if (ytCh > 0) {
      const topYtIds = res.items
        .filter((it) => it && it.platform === 'youtube' && it.channelId)
        .slice(0, 36)
        .map((it) => it.channelId);
      this.plugin.rssBridge
        .prefetchYouTubeChannelMetadata(topYtIds, () => {
          this._patchVisibleAvatarsAndNames();
        })
        .catch(() => {});
    }

    this._snapshotPinnedFeedItems();
  }

  focusSearchInput() {
    if (this.searchInputEl) {
      this.searchInputEl.focus();
      this.searchInputEl.select();
    }
  }

  showHubMode(skipHistoryPush, opts) {
    if (!skipHistoryPush && this.viewMode !== 'hub') {
      this._syncCurrentNavSnapshot();
    }
    const forcePip = Boolean(opts && opts.forcePip);
    const leavingWatch = this.viewMode === 'watch';
    const canPip =
      leavingWatch &&
      this.mediaSource &&
      !this.mediaSource._isOffline &&
      (forcePip || this._isMediaActuallyPlaying());
    this.viewMode = 'hub';
    if (this.contentEl) this.contentEl.dataset.msMode = 'hub';
    if (this.hubContainerEl) this.hubContainerEl.style.display = 'flex';
    if (this.watchContainerEl) this.watchContainerEl.style.display = 'none';
    if (this.backToHubBtn) this.backToHubBtn.style.display = 'none';
    if (this.statusBannerEl) {
      this.statusBannerEl.style.display = this._statusText ? '' : 'none';
    }
    if (canPip) {
      const pipOk = this._startInAppPip();
      if (pipOk && this.pipEl) this.pipEl.style.display = '';
      if (!pipOk) {
        if (!forcePip) this._silenceHiddenPlayback();
        this._updateMiniResumeBarUi();
      } else if (this.miniResumeBarEl) this.miniResumeBarEl.style.display = 'none';
    } else {
      if (!forcePip && (leavingWatch || (this.mediaEl && !this._pipActive))) this._silenceHiddenPlayback();
      this._updateMiniResumeBarUi();
    }
    this._renderVideoGrid();
    if (!skipHistoryPush) {
      this._pushNavSnapshot();
    }
    if (typeof this.leaf.updateHeader === 'function') this.leaf.updateHeader();
  }

  showWatchMode(skipHistoryPush) {
    if (!skipHistoryPush && this.viewMode === 'hub') {
      this._syncCurrentNavSnapshot();
    }
    this.viewMode = 'watch';
    if (this.contentEl) this.contentEl.dataset.msMode = 'watch';
    if (this.hubContainerEl) this.hubContainerEl.style.display = 'none';
    if (this.watchContainerEl) this.watchContainerEl.style.display = 'flex';
    if (this.backToHubBtn) this.backToHubBtn.style.display = '';
    if (this.statusBannerEl) this.statusBannerEl.style.display = 'none';
    if (this.miniResumeBarEl) this.miniResumeBarEl.style.display = 'none';
    this._exitPip({ restore: true });
    this._renderUpNextList();
    if (!skipHistoryPush) {
      this._pushNavSnapshot();
    }
    if (typeof this.leaf.updateHeader === 'function') this.leaf.updateHeader();
    if (this.contentEl && typeof this.contentEl.focus === 'function') {
      const focusTarget = this.contentEl;
      if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
        window.requestAnimationFrame(() => {
          try {
            focusTarget.focus({ preventScroll: true });
          } catch (_err) {
            // ignore
          }
        });
      }
    }
  }

  _updateMiniResumeBarUi() {
    if (!this.miniResumeBarEl) return;
    if (this._pipActive) {
      this.miniResumeBarEl.style.display = 'none';
      return;
    }
    if (this.viewMode === 'hub' && this.mediaSource && !this.mediaSource._isOffline) {
      this.miniResumeBarEl.style.display = 'flex';
      const isLiveKind = this.mediaSource.kind === 'hls';
      const isYt = this.mediaSource.kind === 'youtube';
      this.miniResumeBarEl.toggleClass('is-live-stream', Boolean(isLiveKind));
      this.miniResumeBarEl.toggleClass('is-youtube', Boolean(isYt));
      this.miniResumeBarEl.toggleClass('is-paused', !this.isPlaying);
      if (this.miniResumeThumbEl) {
        const thumbUrl =
          this.mediaSource.thumbnail ||
          (isYt && this.mediaSource.videoId ? `https://i.ytimg.com/vi/${this.mediaSource.videoId}/mqdefault.jpg` : '');
        if (thumbUrl) {
          this.miniResumeThumbEl.src = thumbUrl;
          this.miniResumeThumbEl.style.display = '';
        } else {
          this.miniResumeThumbEl.style.display = 'none';
        }
      }
      if (this.miniResumeAvatarWrapEl) {
        this.miniResumeAvatarWrapEl.empty();
        const ch = this._resolveActiveChannelObject();
        const avatarCache = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
        const avUrl = (ch && ch.avatarUrl) || (this.mediaSource.channelId && avatarCache[this.mediaSource.channelId]) || '';
        const chName = this.mediaSource.channelTitle || (ch && ch.title) || '';
        if (avUrl || chName) {
          this._createChannelAvatarEl(this.miniResumeAvatarWrapEl, {
            title: chName,
            platform: isYt ? 'youtube' : 'web',
            avatarUrl: avUrl,
            isLive: false,
            size: 'xs',
          });
          this.miniResumeAvatarWrapEl.style.display = '';
        } else {
          this.miniResumeAvatarWrapEl.style.display = 'none';
        }
      }
      if (this.miniResumeTitleEl) {
        this.miniResumeTitleEl.setText(this.mediaSource.title || this.mediaSource.url || '재생 중');
      }
      if (this.miniResumePlayBtn) {
        this.miniResumePlayBtn.empty();
        obsidian.setIcon(this.miniResumePlayBtn, this.isPlaying ? 'pause' : 'play');
        this.miniResumePlayBtn.setAttribute('title', this.isPlaying ? '일시정지' : '재생');
      }
    } else {
      this.miniResumeBarEl.style.display = 'none';
    }
  }

  _getActiveMediaNode() {
    return this.mediaEl || this.embedIframe || this.ytIframe || null;
  }

  _moveMediaNodeTo(target) {
    const el = this._getActiveMediaNode();
    if (!el || !target) return false;
    if (el.parentElement === target) return true;
    try {
      target.appendChild(el);
      return true;
    } catch (_err) {
      return false;
    }
  }

  _restoreMediaToStage() {
    const el = this._getActiveMediaNode();
    if (!el || !this.stageEl) return false;
    try {
      if (this.stageEl.firstChild && this.stageEl.firstChild !== el) {
        this.stageEl.insertBefore(el, this.stageEl.firstChild);
      } else if (el.parentElement !== this.stageEl) {
        this.stageEl.appendChild(el);
      }
      return true;
    } catch (_err) {
      return false;
    }
  }

  _ensurePipDom() {
    if (this.pipEl && this.pipStageEl && document.body.contains(this.pipEl)) return this.pipEl;
    const host = (typeof document !== 'undefined' && document.body) || this.contentEl;
    if (!host) return null;
    if (this.pipEl && this.pipEl.parentElement) this.pipEl.remove();
    const maker = this.contentEl || this.hubContainerEl;
    const pip = maker ? maker.createDiv({ cls: 'ms-pip-player' }) : document.createElement('div');
    if (!maker) pip.className = 'ms-pip-player';
    host.appendChild(pip);
    pip.style.display = 'none';
    const chrome = pip.createDiv ? pip.createDiv({ cls: 'ms-pip-chrome' }) : pip.appendChild(Object.assign(document.createElement('div'), { className: 'ms-pip-chrome' }));
    this.pipTitleEl = chrome.createSpan ? chrome.createSpan({ cls: 'ms-pip-title', text: '재생 중' }) : chrome.appendChild(Object.assign(document.createElement('span'), { className: 'ms-pip-title', textContent: '재생 중' }));
    const expandBtn = chrome.createEl ? chrome.createEl('button', { cls: 'ms-pip-expand', attr: { type: 'button', title: '크게 · 시청 화면 복귀 (I)' } }) : chrome.appendChild(Object.assign(document.createElement('button'), { className: 'ms-pip-expand', type: 'button', title: '크게 · 시청 화면 복귀 (I)' }));
    if (typeof expandBtn.setText === 'function') expandBtn.setText('크게');
    else expandBtn.textContent = '크게';
    expandBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      evt.stopPropagation();
      this.navigateToWatchCurrent();
    });
    const closeBtn = chrome.createEl ? chrome.createEl('button', { cls: 'ms-pip-close', attr: { type: 'button', title: '미니 플레이어 닫기' } }) : chrome.appendChild(Object.assign(document.createElement('button'), { className: 'ms-pip-close', type: 'button', title: '미니 플레이어 닫기' }));
    if (typeof closeBtn.setText === 'function') closeBtn.setText('×');
    else closeBtn.textContent = '×';
    closeBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      evt.stopPropagation();
      this._exitPip({ restore: true, pause: true });
      if (this.miniResumeBarEl) this.miniResumeBarEl.style.display = 'none';
    });
    this.pipStageEl = pip.createDiv ? pip.createDiv({ cls: 'ms-pip-stage' }) : pip.appendChild(Object.assign(document.createElement('div'), { className: 'ms-pip-stage' }));
    this.pipStageEl.addEventListener('click', (evt) => {
      if (this._pipJustDragged) {
        this._pipJustDragged = false;
        evt.preventDefault();
        return;
      }
      evt.preventDefault();
      this.navigateToWatchCurrent();
    });
    this._bindPipDrag(pip, chrome);
    this.pipEl = pip;
    return pip;
  }

  _bindPipDrag(pip, handle) {
    handle.addEventListener('pointerdown', (evt) => {
      if (evt.button !== 0) return;
      if (evt.target && evt.target.closest && evt.target.closest('.ms-pip-close, .ms-pip-expand')) return;
      evt.preventDefault();
      const rect = pip.getBoundingClientRect();
      const startX = evt.clientX;
      const startY = evt.clientY;
      const origLeft = rect.left;
      const origTop = rect.top;
      let moved = false;
      const onMove = (mv) => {
        const dx = mv.clientX - startX;
        const dy = mv.clientY - startY;
        if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
        const maxX = Math.max(0, window.innerWidth - rect.width);
        const maxY = Math.max(0, window.innerHeight - rect.height);
        const left = Math.min(maxX, Math.max(0, origLeft + dx));
        const top = Math.min(maxY, Math.max(0, origTop + dy));
        pip.style.left = `${left}px`;
        pip.style.top = `${top}px`;
        pip.style.right = 'auto';
        pip.style.bottom = 'auto';
        this._pipPos = { left, top };
      };
      const onUp = () => {
        window.removeEventListener('pointermove', onMove);
        window.removeEventListener('pointerup', onUp);
        this._pipJustDragged = moved;
      };
      window.addEventListener('pointermove', onMove);
      window.addEventListener('pointerup', onUp);
    });
  }

  _startInAppPip() {
    const el = this._getActiveMediaNode();
    if (!el || !this.mediaSource || this.mediaSource._isOffline) return false;
    const pip = this._ensurePipDom();
    if (!pip || !this.pipStageEl) return false;
    if (!this._moveMediaNodeTo(this.pipStageEl)) return false;
    if (this.pipTitleEl) {
      this.pipTitleEl.setText(this.mediaSource.title || this.mediaSource.url || '재생 중');
    }
    if (this._pipPos && Number.isFinite(this._pipPos.left) && Number.isFinite(this._pipPos.top)) {
      pip.style.left = `${this._pipPos.left}px`;
      pip.style.top = `${this._pipPos.top}px`;
      pip.style.right = 'auto';
      pip.style.bottom = 'auto';
    }
    pip.style.display = '';
    this._pipActive = true;
    if (this.miniResumeBarEl) this.miniResumeBarEl.style.display = 'none';
    return true;
  }

  async _tryNativePip() {
    const v = this.mediaEl;
    if (!v || v.tagName !== 'VIDEO') return false;
    try {
      if (typeof document !== 'undefined' && document.pictureInPictureEnabled && typeof v.requestPictureInPicture === 'function') {
        if (document.pictureInPictureElement === v) return true;
        await v.requestPictureInPicture();
        this._nativePipVideo = v;
        const onLeave = () => {
          this._nativePipVideo = null;
          if (this.viewMode === 'watch') this._restoreMediaToStage();
        };
        v.addEventListener('leavepictureinpicture', onLeave, { once: true });
        return true;
      }
    } catch (_err) {
      // fall through to Document PiP
    }
    try {
      const docPip = typeof window !== 'undefined' ? window.documentPictureInPicture : null;
      if (docPip && typeof docPip.requestWindow === 'function') {
        const pipWin = await docPip.requestWindow({ width: 360, height: 220 });
        const style = pipWin.document.createElement('style');
        style.textContent = 'html,body{margin:0;background:#000;height:100%;}video,iframe,webview{width:100%;height:100%;object-fit:contain;background:#000;border:0;}';
        pipWin.document.head.appendChild(style);
        this._moveMediaNodeTo(pipWin.document.body);
        this._docPipWindow = pipWin;
        pipWin.addEventListener('pagehide', () => {
          this._docPipWindow = null;
          if (this.viewMode === 'watch') this._restoreMediaToStage();
          else if (this.viewMode === 'hub') this._startInAppPip();
        });
        return true;
      }
    } catch (_err2) {
      return false;
    }
    return false;
  }

  _exitPip(opts) {
    const o = opts || {};
    if (this._nativePipVideo && typeof document !== 'undefined' && document.pictureInPictureElement) {
      try {
        document.exitPictureInPicture();
      } catch (_err) {
        // ignore
      }
      this._nativePipVideo = null;
    }
    if (this._docPipWindow) {
      try {
        this._docPipWindow.close();
      } catch (_err2) {
        // ignore
      }
      this._docPipWindow = null;
    }
    if (o.pause) {
      try {
        if (this.mediaEl && typeof this.mediaEl.pause === 'function') this.mediaEl.pause();
      } catch (_err3) {
        // ignore
      }
    }
    if (o.restore !== false) this._restoreMediaToStage();
    if (this.pipEl) this.pipEl.style.display = 'none';
    if (o.remove && this.pipEl) {
      try {
        this.pipEl.remove();
      } catch (_err4) {
        // ignore
      }
      this.pipEl = null;
      this.pipStageEl = null;
      this.pipTitleEl = null;
    }
    this._pipActive = false;
  }

  _bindPipLeafWatcher() {
    if (this._pipLeafBound || !this.plugin || !this.app || !this.app.workspace) return;
    this._pipLeafBound = true;
    this.registerEvent(
      this.app.workspace.on('active-leaf-change', (leaf) => {
        const isSelf = leaf === this.leaf;
        if (
          !isSelf &&
          this.mediaSource &&
          !this.mediaSource._isOffline &&
          this._isMediaActuallyPlaying() &&
          (this.viewMode === 'watch' || this._pipActive)
        ) {
          this._tryNativePip().then((ok) => {
            if (!ok && this.viewMode === 'watch') {
              this._startInAppPip();
            }
          });
        }
      })
    );
  }

  stopAndCloseMedia() {
    this._exitPip({ restore: false, pause: true, remove: true });
    this._saveCurrentPosition(true);
    this._destroyActiveLiveEngine();
    if (this.mediaEl) {
      try {
        this.mediaEl.pause();
        this.mediaEl.removeAttribute('src');
        this.mediaEl.load();
      } catch (_err) {
        // ignore
      }
    }
    this.mediaEl = null;
    this.ytIframe = null;
    this.embedIframe = null;
    this.mediaSource = null;
    this.currentFeedItem = null;
    this.activePlaylistId = null;
    this.isPlaying = false;
    if (this.stageEl) this._renderEmptyStage();
    this._updateMiniResumeBarUi();
  }

  renderRootShell() {
    const root = this.contentEl;
    root.empty();
    root.addClass('ms-view');
    root.dataset.msTab = this.hubTab || 'all';
    root.dataset.msMode = this.viewMode || 'hub';
    root.setAttribute('tabindex', '0');
    root.addEventListener('pointerdown', () => {
      this.plugin._lastFocusedPlayerView = this;
    });
    root.addEventListener('focusin', () => {
      this.plugin._lastFocusedPlayerView = this;
    });
    this._bindViewShortcutsAndMouseNav(root);

    // === Global Streaming Masthead (YouTube × Twitch × RSS synthesis) ===
    const nav = root.createDiv({ cls: 'ms-nav-bar' });
    const navLeft = nav.createDiv({ cls: 'ms-nav-left' });

    // Back / Forward Arrows + Sidebar Toggle
    const navArrows = navLeft.createDiv({ cls: 'ms-nav-arrow-group' });
    this.navBackBtn = navArrows.createEl('button', { cls: 'ms-btn ms-icon-btn ms-nav-arrow is-disabled' });
    obsidian.setIcon(this.navBackBtn, 'chevron-left');
    this.navBackBtn.addEventListener('click', () => this.goBack());

    this.navFwdBtn = navArrows.createEl('button', { cls: 'ms-btn ms-icon-btn ms-nav-arrow is-disabled' });
    obsidian.setIcon(this.navFwdBtn, 'chevron-right');
    this.navFwdBtn.addEventListener('click', () => this.goForward());

    const sideToggleBtn = navLeft.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(sideToggleBtn, 'panel-left');
    sideToggleBtn.setAttribute('title', '구독/플레이리스트 사이드바 접기/펼치기');
    sideToggleBtn.addEventListener('click', () => {
      this.sidebarCollapsed = !this.sidebarCollapsed;
      this.plugin.settings.sidebarCollapsed = this.sidebarCollapsed;
      this.plugin.scheduleSaveSettings();
      if (this.sidebarEl) this.sidebarEl.toggleClass('is-collapsed', this.sidebarCollapsed);
    });

    // Sleek Vector Brand Wordmark (clickable -> Hub Home)
    const brandBtn = navLeft.createEl('button', { cls: 'ms-brand-btn' });
    brandBtn.setAttribute('title', 'Media Studio 피드 홈으로 이동');
    const brandIcon = brandBtn.createSpan({ cls: 'ms-brand-icon' });
    brandIcon.innerHTML =
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" aria-hidden="true">' +
      '<rect x="2" y="3" width="20" height="18" rx="5" fill="url(#msBrandGrad)"/>' +
      '<path d="M10 8.5L16.2 12L10 15.5V8.5Z" fill="#0b0d12"/>' +
      '<defs><linearGradient id="msBrandGrad" x1="2" y1="3" x2="22" y2="21" gradientUnits="userSpaceOnUse">' +
      '<stop stop-color="#00ffa3"/><stop offset="0.55" stop-color="#2b95ff"/><stop offset="1" stop-color="#9147ff"/>' +
      '</linearGradient></defs></svg>';
    brandBtn.createSpan({ cls: 'ms-brand-word', text: 'MEDIA' });
    this._bindNewTabClick(
      brandBtn,
      () => this.navigateToHub(),
      () => this.plugin.openHubInNewTab({ hubTab: 'all' })
    );

    this.backToHubBtn = navLeft.createEl('button', { cls: 'ms-btn ms-pill-btn ms-hub-return-btn' });
    const hubIco = this.backToHubBtn.createSpan({ cls: 'ms-btn-ico' });
    obsidian.setIcon(hubIco, 'home');
    this.backToHubBtn.createSpan({ text: '피드 홈' });
    this.backToHubBtn.style.display = this.viewMode === 'watch' ? '' : 'none';
    this._bindNewTabClick(
      this.backToHubBtn,
      () => this.navigateToHub(),
      () => this.plugin.openHubInNewTab({ hubTab: this.hubTab || 'all' })
    );

    // Segmented Platform Tabs
    const tabStrip = navLeft.createDiv({ cls: 'ms-tab-strip' });
    const ytTabSvg =
      '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" aria-hidden="true">' +
      '<rect x="2" y="5" width="20" height="14" rx="4" fill="#ff2b4a"/>' +
      '<path d="M10 9L15.5 12L10 15V9Z" fill="#ffffff"/></svg>';
    const algoTabSvg =
      '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" aria-hidden="true">' +
      '<path d="M12 2.5L14.6 9.4L21.5 12L14.6 14.6L12 21.5L9.4 14.6L2.5 12L9.4 9.4L12 2.5Z" fill="#00e5ff"/></svg>';
    const tabSpecs = [
      ['all', '전체', '', ''],
      ['youtube', 'YouTube', 'is-yt', ytTabSvg],
      ['algo', '알고리즘', 'is-algo', algoTabSvg],
      ['playlists', '플레이리스트', 'is-pl', ''],
      ['recent', '시청기록', 'is-rec', ''],
    ];
    this.tabButtons = {};
    for (const [key, label, brandCls, svgIcon] of tabSpecs) {
      const btn = tabStrip.createEl('button', {
        cls: `ms-btn ms-tab-btn ${brandCls} ${this.hubTab === key ? 'is-active' : ''}`,
      });
      if (svgIcon) {
        const icSpan = btn.createSpan({ cls: `ms-tab-svg ${brandCls}` });
        icSpan.innerHTML = svgIcon;
      }
      btn.createSpan({ text: label });
      this._bindNewTabClick(
        btn,
        () => {
          this._syncCurrentNavSnapshot();
          this.hubTab = key;
          this.selectedFolder = 'all';
          this.selectedChannelKey = null;
          this.selectedAiCategoryId = 'all';
          if (key === 'algo' || key === 'youtube') {
            this.plugin
              .loadSmartFeed(false)
              .then(() => {
                if (this.viewMode === 'hub') {
                  this._renderSidebarChannels();
                  this._renderVideoGrid();
                }
              })
              .catch(() => {});
          }
          if (key === 'playlists') {
            ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
            if (!this.selectedPlaylistId && this.plugin.settings.playlists.length > 0) {
              this.selectedPlaylistId = this.plugin.settings.playlists[0].id;
            }
          }
          this.visibleLimit = PAGE_SIZE;
          this._lastHubScrollTop = 0;
          this._syncTabButtonsUi();
          this.showHubMode(true);
          this._renderSidebarChannels();
          this._renderVideoGrid();
          if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
          this._pushNavSnapshot();
        },
        () => this.plugin.openHubInNewTab({ hubTab: key })
      );
      this.tabButtons[key] = btn;
    }

    // YouTube / Video Pill Search & Direct URL Omnibar
    const navCenter = nav.createDiv({ cls: 'ms-nav-search' });
    const searchShell = navCenter.createDiv({ cls: 'ms-search-shell' });
    const searchIco = searchShell.createSpan({ cls: 'ms-search-ico' });
    obsidian.setIcon(searchIco, 'search');

    this.searchInputEl = searchShell.createEl('input', {
      type: 'search',
      cls: 'ms-omni-input',
      placeholder: '채널·영상 검색 또는 URL 입력',
    });
    this.searchInputEl.addEventListener('input', () => {
      const val = this.searchInputEl.value;
      if (!parseOnlineVideoPlatform(val.trim())) {
        this.searchQuery = val;
        this.visibleLimit = PAGE_SIZE;
        this._scheduleRemoteYoutubeSearch(val);
        if (this.viewMode === 'hub') this._renderVideoGrid();
      }
    });
    this.searchInputEl.addEventListener('keydown', async (evt) => {
      if (evt.key === 'Enter') {
        const raw = this.searchInputEl.value.trim();
        if (!raw) return;
        const tsParsed = parseMediaTimestampLink(raw);
        const newTab = Boolean(evt.ctrlKey || evt.metaKey);
        if (tsParsed) {
          evt.preventDefault();
          await this.plugin.openMediaFromRaw(tsParsed.rawUrl || raw, tsParsed.seconds, tsParsed.endSeconds, false, newTab);
          return;
        }
        if (parseOnlineVideoPlatform(raw)) {
          evt.preventDefault();
          if (evt.shiftKey) await this.plugin.createMediaNoteAndPlay(raw);
          else await this.plugin.openMediaFromRaw(raw, -1, null, false, newTab);
          return;
        }
        this._syncCurrentNavSnapshot();
        this.searchQuery = raw;
        this._scheduleRemoteYoutubeSearch(raw);
        this.showHubMode(true);
        this._renderVideoGrid();
        this._pushNavSnapshot();
      }
    });

    const playDirectBtn = searchShell.createEl('button', { cls: 'ms-search-go-btn' });
    obsidian.setIcon(playDirectBtn, 'arrow-right');
    playDirectBtn.setAttribute('title', 'URL 바로 재생 (Ctrl+클릭: 새 탭)');
    this._bindNewTabClick(
      playDirectBtn,
      async () => {
        const raw = this.searchInputEl.value.trim();
        if (raw && parseOnlineVideoPlatform(raw)) {
          await this.plugin.openMediaFromRaw(raw, -1);
        } else {
          this.plugin.openUrlModal();
        }
      },
      async () => {
        const raw = this.searchInputEl.value.trim();
        if (raw && parseOnlineVideoPlatform(raw)) {
          await this.plugin.openMediaFromRaw(raw, -1, null, false, true);
        } else {
          this.plugin.openUrlModal();
        }
      }
    );

    const navRight = nav.createDiv({ cls: 'ms-nav-right' });
    const refreshBtn = navRight.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    this._refreshBtnEl = refreshBtn;
    obsidian.setIcon(refreshBtn, 'refresh-cw');
    refreshBtn.setAttribute('title', '선택된 채널(또는 현재 탭 상위 채널) 실시간 RSS 피드 새로고침');
    refreshBtn.addEventListener('click', () => this._handleRefreshVisibleFeeds());

    const noteMediaBtn = navRight.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(noteMediaBtn, 'file-video');
    noteMediaBtn.setAttribute('title', '현재 열린 노트에서 영상 열기');
    noteMediaBtn.addEventListener('click', () => this.plugin.openActiveNoteMedia());

    // Restrained Cinema Mini-Dock in Hub mode
    this.miniResumeBarEl = root.createDiv({ cls: 'ms-mini-resume' });
    this.miniResumeBarEl.style.display = 'none';
    const miniLeft = this.miniResumeBarEl.createDiv({ cls: 'ms-mini-resume-left' });
    this.miniResumeThumbEl = miniLeft.createEl('img', { cls: 'ms-mini-resume-thumb', attr: { alt: '' } });
    this.miniResumeThumbEl.style.display = 'none';
    this.miniResumeAvatarWrapEl = miniLeft.createDiv({ cls: 'ms-mini-avatar-wrap' });
    this.miniResumeAvatarWrapEl.style.display = 'none';
    const eqWrap = miniLeft.createDiv({ cls: 'ms-eq-bars', attr: { 'aria-hidden': 'true' } });
    eqWrap.createSpan();
    eqWrap.createSpan();
    eqWrap.createSpan();
    this.miniResumeTitleEl = miniLeft.createSpan({ cls: 'ms-mini-resume-title', text: '' });
    const resumeActs = this.miniResumeBarEl.createDiv({ cls: 'ms-mini-resume-actions' });
    this.miniResumePlayBtn = resumeActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(this.miniResumePlayBtn, 'pause');
    this.miniResumePlayBtn.addEventListener('click', () => this.togglePlayPause());
    const resumeWatchBtn = resumeActs.createEl('button', { cls: 'ms-btn ms-pill-btn ms-mini-return-btn' });
    const watchIco = resumeWatchBtn.createSpan({ cls: 'ms-btn-ico' });
    obsidian.setIcon(watchIco, 'tv');
    resumeWatchBtn.createSpan({ text: '시청 화면' });
    resumeWatchBtn.addEventListener('click', () => this.navigateToWatchCurrent());
    const resumeCloseBtn = resumeActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(resumeCloseBtn, 'x');
    resumeCloseBtn.setAttribute('title', '재생 종료');
    resumeCloseBtn.addEventListener('click', () => this.stopAndCloseMedia());

    // === MODE 1: HUB CONTAINER ===
    this.hubContainerEl = root.createDiv({ cls: 'ms-hub-layout' });
    this.hubContainerEl.style.display = this.viewMode === 'hub' ? 'flex' : 'none';

    this.sidebarEl = this.hubContainerEl.createDiv({
      cls: `ms-sub-sidebar ${this.sidebarCollapsed ? 'is-collapsed' : ''}`,
    });
    this.sideHeadEl = this.sidebarEl.createDiv({ cls: 'ms-side-head' });
    const sideSearchWrap = this.sideHeadEl.createDiv({ cls: 'ms-side-search-wrap' });
    const sideSearchIco = sideSearchWrap.createSpan({ cls: 'ms-side-search-ico' });
    obsidian.setIcon(sideSearchIco, 'filter');
    this.channelSearchEl = sideSearchWrap.createEl('input', {
      type: 'search',
      cls: 'ms-side-search',
      placeholder: '구독 채널 필터...',
    });
    this.channelSearchEl.addEventListener('input', () => {
      this.channelSearchQuery = this.channelSearchEl.value;
      this._renderSidebarChannels();
    });
    this.channelListEl = this.sidebarEl.createDiv({ cls: 'ms-channel-list' });

    // Subtle telemetry footer tucked cleanly at the bottom of the left sidebar
    const sideFooter = this.sidebarEl.createDiv({ cls: 'ms-side-footer' });
    this.statusBannerEl = sideFooter.createDiv({ cls: 'ms-status-line', text: this._statusText });
    this.statusBannerEl.style.display = this._statusText ? '' : 'none';

    const feedMain = this.hubContainerEl.createDiv({ cls: 'ms-feed-main' });
    this.chipBarEl = feedMain.createDiv({ cls: 'ms-chip-bar' });
    const chipLeft = this.chipBarEl.createDiv({ cls: 'ms-chip-left' });
    this.activeScopeLabelEl = chipLeft.createSpan({ cls: 'ms-scope-label', text: '전체 구독 피드' });

    this.playAllPlaylistBtn = chipLeft.createEl('button', {
      cls: 'ms-btn ms-pill-btn ms-cta-btn',
      text: '▶ 전체 연속 재생',
    });
    this.playAllPlaylistBtn.style.display = 'none';
    this._bindNewTabClick(
      this.playAllPlaylistBtn,
      () => {
        const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId);
        if (pl && pl.items.length > 0) {
          this.playPlaylistItem(pl, pl.items[0]);
        }
      },
      () => {
        const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId);
        if (pl && pl.items.length > 0) {
          this.plugin.openPlaylistItemInNewTab(pl, pl.items[0]);
        }
      }
    );

    this._chipUpdaters = [];
    this._feedChipElements = [];
    const mkToggleChip = (label, getVal, onToggle, extraCls) => {
      const b = chipLeft.createEl('button', {
        cls: `ms-btn ms-chip ${extraCls || ''} ${getVal() ? 'is-active' : ''}`,
        text: label,
      });
      const syncFn = () => b.toggleClass('is-active', Boolean(getVal()));
      this._chipUpdaters.push(syncFn);
      this._feedChipElements.push(b);
      b.addEventListener('click', () => {
        onToggle();
        syncFn();
        this.visibleLimit = PAGE_SIZE;
        this._renderVideoGrid();
      });
      return b;
    };

    mkToggleChip('안 본 영상', () => this.unreadOnly, () => {
      this.unreadOnly = !this.unreadOnly;
    });
    mkToggleChip(
      'LIVE만',
      () => this.liveOnly,
      () => {
        this.liveOnly = !this.liveOnly;
      },
      'is-live-chip'
    );
    mkToggleChip('Shorts 제외', () => this.hideShorts, () => {
      this.hideShorts = !this.hideShorts;
      this.plugin.settings.hideYoutubeShorts = this.hideShorts;
      this.plugin.scheduleSaveSettings();
    });
    mkToggleChip('최근 7일', () => this.daysLimit === 7, () => {
      this.daysLimit = this.daysLimit === 7 ? 0 : 7;
    });

    // Clean sort dropdown & Recent-clear button aligned on the right of the chip bar (consistent 28px height!)
    const chipRight = this.chipBarEl.createDiv({ cls: 'ms-chip-right' });
    this.sortSelectEl = chipRight.createEl('select', { cls: 'ms-sort-select' });
    this.sortSelectEl.createEl('option', { value: 'newest', text: '최신순' });
    this.sortSelectEl.createEl('option', { value: 'channel', text: '채널명순' });
    this.sortSelectEl.value = this.sortBy || 'newest';
    this.sortSelectEl.setAttribute('title', '피드 정렬 기준');
    this.sortSelectEl.addEventListener('change', () => {
      this.sortBy = this.sortSelectEl.value || 'newest';
      this.visibleLimit = PAGE_SIZE;
      this._renderVideoGrid();
    });

    this.clearRecentBtn = chipRight.createEl('button', { cls: 'ms-btn ms-ghost-btn ms-clear-recent-btn' });
    const clrIco = this.clearRecentBtn.createSpan({ cls: 'ms-btn-ico' });
    obsidian.setIcon(clrIco, 'trash-2');
    this.clearRecentBtn.createSpan({ text: '시청기록 비우기' });
    this.clearRecentBtn.style.display = 'none';
    this.clearRecentBtn.addEventListener('click', () => {
      this.plugin.clearAllRecentMedia();
      this._renderVideoGrid();
      new obsidian.Notice('최근 시청 기록을 비웠습니다.');
    });

    // Dynamic Spe-chan AI Category & Ghost Algorithm Control Bar (0 hardcoded topics!)
    this.aiCategoryBarEl = feedMain.createDiv({ cls: 'ms-ai-cat-bar' });
    this.aiCategoryBarEl.style.display = 'none';

    this.gridScrollEl = feedMain.createDiv({ cls: 'ms-grid-scroll' });
    this.gridScrollEl.addEventListener(
      'scroll',
      () => {
        if (this._cardMenuEl) this._closeCardActionMenu();
        if (this.viewMode === 'hub') {
          this._lastHubScrollTop = this.gridScrollEl.scrollTop;
        }
      },
      { passive: true }
    );
    this.newItemsBannerEl = this.gridScrollEl.createDiv({ cls: 'ms-new-items-banner' });
    this.newItemsBannerEl.style.display = 'none';
    this.newItemsBannerEl.addEventListener('click', () => this._applyPendingNewFeedItems());
    this.videoGridEl = this.gridScrollEl.createDiv({ cls: 'ms-video-grid' });
    this.loadMoreWrapEl = this.gridScrollEl.createDiv({ cls: 'ms-load-more-wrap' });

    // === MODE 2: WATCH CONTAINER (Single Masthead + Exact 16:9 Stage + Bottom Watch Meta Bar + Up-Next Rail) ===
    this.watchContainerEl = root.createDiv({ cls: 'ms-watch-layout' });
    this.watchContainerEl.style.display = this.viewMode === 'watch' ? 'flex' : 'none';

    const watchPrimary = this.watchContainerEl.createDiv({ cls: 'ms-watch-primary' });

    // Stage sits directly below the single global masthead (zero 2-row top toolbar!)
    this.stageEl = watchPrimary.createDiv({ cls: 'ms-stage is-video' });
    this._bindStageDragDrop();
    if (!this.mediaSource) {
      this._renderEmptyStage();
    }

    // Flush Commercial 2-Row Watch Info & Action Panel directly beneath the exact 16:9 stage (zero letterbox gap!)
    this.watchTopbarEl = watchPrimary.createDiv({ cls: 'ms-topbar ms-watch-meta-bar' });

    // Row 1: Prominent 17px Video Title + Right Action Controls
    const watchRowTop = this.watchTopbarEl.createDiv({ cls: 'ms-watch-row-top' });
    this.titleEl = watchRowTop.createDiv({
      cls: 'ms-title',
      text: this.mediaSource ? this.mediaSource.title : 'Media Studio',
    });

    const topActs = watchRowTop.createDiv({ cls: 'ms-top-actions' });

    // Pure custom .ms-quality-select (NEVER add Obsidian .dropdown class to avoid ^v chevron overlap!)
    this.qualitySelectEl = topActs.createEl('select', { cls: 'ms-quality-select' });
    this.qualitySelectEl.style.display = 'none';
    this.qualitySelectEl.setAttribute('title', '화질 선택');
    this.qualitySelectEl.addEventListener('change', () => {
      const h = parseInt(this.qualitySelectEl.value, 10);
      this.qualitySelectEl.blur();
      if (Number.isFinite(h) && h > 0) {
        this.plugin.settings.preferredStreamQuality = h;
        this.plugin.scheduleSaveSettings();
        this._switchStreamQuality(h);
      }
    });

    this.savePlaylistBtn = topActs.createEl('button', { cls: 'ms-btn ms-pill-btn' });
    const plIconSpan = this.savePlaylistBtn.createSpan({ cls: 'ms-btn-ico' });
    obsidian.setIcon(plIconSpan, 'list-plus');
    this.savePlaylistBtn.createSpan({ text: '저장' });
    this.savePlaylistBtn.setAttribute('title', '플레이리스트에 저장 (P)');
    this.savePlaylistBtn.addEventListener('click', () => this.openSaveToPlaylistForCurrent());

    const createNoteBtn = topActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(createNoteBtn, 'file-plus-2');
    createNoteBtn.setAttribute('title', '미디어 노트 생성 및 열기 (N)');
    createNoteBtn.addEventListener('click', () => {
      if (this.mediaSource && this.mediaSource.url) {
        this.plugin.createMediaNoteAndPlay(this.mediaSource.url);
      }
    });

    const dockBtn = topActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(dockBtn, 'panel-right-open');
    dockBtn.setAttribute('title', '우측 사이드바로 도킹 (D)');
    dockBtn.addEventListener('click', () => this.plugin.dockCurrentVideoToRightSidebar());

    this.upNextToggleBtn = topActs.createEl('button', {
      cls: `ms-btn ms-icon-btn ms-ghost-btn ms-upnext-toggle-btn ${!this.upNextCollapsed ? 'is-active' : ''}`,
    });
    obsidian.setIcon(this.upNextToggleBtn, 'list-video');
    this.upNextToggleBtn.setAttribute('title', '우측 영상 목록 접기/펼치기 (T)');
    this.upNextToggleBtn.addEventListener('click', () => this.toggleUpNextCollapsed());

    const miniPlayerBtn = topActs.createEl('button', { cls: 'ms-btn ms-pill-btn' });
    miniPlayerBtn.createSpan({ text: '미니로' });
    miniPlayerBtn.setAttribute('title', '미니 플레이어로 작아지기 (I)');
    miniPlayerBtn.addEventListener('click', () => this._toggleFloatingMiniplayer());

    const fullscreenBtn = topActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(fullscreenBtn, 'maximize');
    fullscreenBtn.setAttribute('title', '전체화면 토글 — 작업표시줄 완전 숨김 (F)');
    fullscreenBtn.addEventListener('click', () => this.toggleFullscreen());

    const extBtn = topActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn' });
    obsidian.setIcon(extBtn, 'external-link');
    extBtn.setAttribute('title', '외부 브라우저에서 열기 (O)');
    extBtn.addEventListener('click', () => this.openCurrentExternally());

    const helpBtn = topActs.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn ms-help-btn' });
    obsidian.setIcon(helpBtn, 'keyboard');
    helpBtn.setAttribute('title', '단축키 안내 (?)');
    helpBtn.addEventListener('click', () => this.toggleShortcutHelpPopover());

    // Row 2: [← 이전] + 36px Circular Streamer Avatar + Channel Name + Platform/Category/Date Meta
    const watchRowBottom = this.watchTopbarEl.createDiv({ cls: 'ms-watch-row-bottom' });
    const titleWrap = watchRowBottom.createDiv({ cls: 'ms-title-wrap' });

    this.watchBackBtn = titleWrap.createEl('button', { cls: 'ms-btn ms-icon-btn ms-ghost-btn ms-watch-back-btn' });
    obsidian.setIcon(this.watchBackBtn, 'arrow-left');
    this.watchBackBtn.setAttribute('title', '이전 화면으로 돌아가기 (Alt+←)');
    this.watchBackBtn.addEventListener('click', () => {
      if (this.canGoBack()) this.goBack();
      else this.navigateToHub();
    });

    this.watchAvatarWrapEl = titleWrap.createDiv({ cls: 'ms-watch-avatar-wrap' });
    const watchTextCol = titleWrap.createDiv({ cls: 'ms-watch-text-col' });
    this.watchChannelNameEl = watchTextCol.createDiv({ cls: 'ms-watch-channel-name', text: '' });
    const watchSubRow = watchTextCol.createDiv({ cls: 'ms-watch-sub-row' });
    this.badgeEl = watchSubRow.createSpan({ cls: 'ms-platform-badge', text: 'VIDEO' });
    this.watchChannelMetaEl = watchSubRow.createSpan({ cls: 'ms-watch-channel-meta', text: '' });

    this.liveSyncBtn = watchSubRow.createEl('button', {
      cls: 'ms-btn ms-live-sync-pill',
      text: '● 실시간 동기화',
    });
    this.liveSyncBtn.style.display = 'none';
    this.liveSyncBtn.setAttribute('title', '생방송 최신 위치로 즉시 점프');
    this.liveSyncBtn.addEventListener('click', () => this.syncLiveToEdge());

    // Collapsible Right Up-Next / Playlist Queue Panel
    this.upNextWrapEl = this.watchContainerEl.createDiv({
      cls: `ms-upnext-panel ${this.upNextCollapsed ? 'is-collapsed' : ''}`,
    });

    this._updateNavButtonsUi();
  }

  _bindNewTabClick(el, onSameTab, onNewTab) {
    if (!el) return;
    el.addEventListener('mousedown', (evt) => {
      if (evt.button === 1) evt.preventDefault();
    });
    el.addEventListener('click', (evt) => {
      if (shouldOpenInNewTab(evt)) {
        evt.preventDefault();
        evt.stopPropagation();
        onNewTab(evt);
        return;
      }
      onSameTab(evt);
    });
    el.addEventListener('auxclick', (evt) => {
      if (evt.button === 1) {
        evt.preventDefault();
        evt.stopPropagation();
        onNewTab(evt);
      }
    });
  }

  _bindViewShortcutsAndMouseNav(root) {
    root.addEventListener('mouseup', (evt) => {
      if (evt.button === 3 && this.canGoBack()) {
        evt.preventDefault();
        evt.stopPropagation();
        this.goBack();
      } else if (evt.button === 4 && this.canGoForward()) {
        evt.preventDefault();
        evt.stopPropagation();
        this.goForward();
      }
    });
  }

  _showStageOsd(text) {
    if (!this.stageEl || !text) return;
    let osd = this.stageEl.querySelector('.ms-stage-osd');
    if (!osd) {
      osd = this.stageEl.createDiv({ cls: 'ms-stage-osd' });
    }
    osd.setText(text);
    osd.addClass('is-visible');
    if (this._osdHideTimer) {
      window.clearTimeout(this._osdHideTimer);
      this._osdHideTimer = null;
    }
    this._osdHideTimer = window.setTimeout(() => {
      if (osd && osd.isConnected) osd.removeClass('is-visible');
    }, 950);
  }

  _handleGlobalShortcutKeydown(evt) {
    if (!evt || evt.defaultPrevented || evt.ctrlKey || evt.metaKey) return;
    if (!this.contentEl || !this.contentEl.isConnected) return;
    if (typeof document !== 'undefined' && document.querySelector('.modal-container')) return;

    const t = evt.target;
    const isHudVolSlider = Boolean(
      t && t.tagName === 'INPUT' && t.type === 'range' && t.classList && t.classList.contains('ms-hud-vol')
    );
    if (
      t &&
      !isHudVolSlider &&
      (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)
    ) {
      return;
    }
    if (typeof window !== 'undefined' && typeof window.getSelection === 'function') {
      const sel = window.getSelection();
      if (sel && String(sel).length > 0) return;
    }

    const inFullscreen = Boolean(
      typeof document !== 'undefined' && document.fullscreenElement && this.contentEl.contains(document.fullscreenElement)
    );
    const insideView = Boolean(t && this.contentEl.contains(t));
    const insidePip = Boolean(t && this.pipEl && this.pipEl.contains(t));
    const isActiveLeaf = Boolean(
      this.app &&
        this.app.workspace &&
        this.app.workspace.activeLeaf === this.leaf &&
        this.contentEl.offsetParent !== null
    );
    if (!inFullscreen && !insideView && !insidePip && !isActiveLeaf) return;

    const action = resolveYouTubeShortcutAction(evt, {
      viewMode: this.viewMode,
      hasMedia: Boolean(this.mediaSource),
      pipActive: Boolean(this._pipActive),
      isLive: Boolean(this.mediaSource && this.mediaSource.kind === 'hls'),
      hasMediaUrl: Boolean(this.mediaSource && this.mediaSource.url),
      seekStepSeconds: this.plugin.settings.seekStepSeconds,
    });
    if (!action) return;

    if (action.type === 'close-help') {
      if (this._shortcutPopoverEl) {
        evt.preventDefault();
        evt.stopPropagation();
        this._shortcutPopoverEl.remove();
        this._shortcutPopoverEl = null;
      }
      return;
    }

    if (action.type === 'nav-back' && !this.canGoBack() && this.viewMode !== 'watch') return;
    if (action.type === 'nav-forward' && !this.canGoForward()) return;

    evt.preventDefault();
    evt.stopPropagation();
    if (isHudVolSlider || (t && t.tagName === 'BUTTON' && insideView && action.type === 'toggle-play')) {
      if (typeof t.blur === 'function') t.blur();
    }
    this._executeShortcutAction(action);
  }

  _executeShortcutAction(action) {
    if (!action) return;
    const flashHud = () => {
      if (typeof this._flashHudFn === 'function') this._flashHudFn();
    };

    switch (action.type) {
      case 'nav-back':
        if (this.canGoBack()) this.goBack();
        else if (this.viewMode === 'watch') this.navigateToHub();
        return;
      case 'nav-forward':
        if (this.canGoForward()) this.goForward();
        return;
      case 'insert-timestamp':
        this.plugin.insertTimestampIntoActiveNote(Boolean(this.plugin.settings.pauseOnTimestampInsert));
        return;
      case 'capture-frame':
        this.plugin.captureFrameScreenshot();
        return;
      case 'focus-search':
        this.focusSearchInput();
        return;
      case 'toggle-miniplayer':
        this._toggleFloatingMiniplayer();
        return;
      case 'toggle-play': {
        const willPlay = this.mediaEl ? this.mediaEl.paused : !this.isPlaying;
        this.togglePlayPause();
        this._showStageOsd(willPlay ? '▶ 재생' : '⏸ 일시정지');
        flashHud();
        return;
      }
      case 'seek-relative': {
        if (this.seekRelative(action.delta)) {
          const sign = action.delta >= 0 ? '+' : '';
          this._showStageOsd(`${sign}${action.delta}초 · ${formatSecondsToTimestamp(this.currentTime)}`);
          flashHud();
        }
        return;
      }
      case 'seek-percent': {
        const res = this.seekPercent(action.percent);
        if (res) {
          this._showStageOsd(`${res.percent}% · ${formatSecondsToTimestamp(res.target)}`);
          flashHud();
        }
        return;
      }
      case 'seek-start': {
        const keepPlaying = this.mediaEl ? !this.mediaEl.paused : this.isPlaying;
        if (this.seekTo(0, keepPlaying)) {
          this._showStageOsd('처음 · 0:00');
          flashHud();
        }
        return;
      }
      case 'seek-end': {
        const dur = this.mediaEl && Number.isFinite(this.mediaEl.duration) ? this.mediaEl.duration : this.duration || 0;
        if (dur > 0) {
          const target = Math.max(0, dur - 1);
          const keepPlaying = this.mediaEl ? !this.mediaEl.paused : this.isPlaying;
          if (this.seekTo(target, keepPlaying)) {
            this._showStageOsd(`끝 · ${formatSecondsToTimestamp(target)}`);
            flashHud();
          }
        }
        return;
      }
      case 'frame-step': {
        if (this.stepFrame(action.frames)) {
          const sign = action.frames >= 0 ? '+' : '';
          this._showStageOsd(`${sign}${action.frames} 프레임 · ${formatSecondsToTimestamp(this.currentTime)}`);
          flashHud();
        }
        return;
      }
      case 'volume-delta': {
        const nextVol = this.adjustVolume(action.delta);
        const pct = Math.round(nextVol * 100);
        this._showStageOsd(pct === 0 ? '🔇 0%' : `🔊 ${pct}%`);
        flashHud();
        return;
      }
      case 'toggle-mute': {
        const mutedNow = this.toggleMute(true);
        const curVol = this.mediaEl ? Math.round((this.mediaEl.volume || 0) * 100) : Math.round((this.plugin.settings.volume || 1) * 100);
        this._showStageOsd(mutedNow ? '🔇 음소거' : `🔊 ${curVol}%`);
        flashHud();
        return;
      }
      case 'speed-delta': {
        const nextSpeed = Math.round(Math.max(0.25, Math.min(5, (this.speed || 1) + action.delta)) * 100) / 100;
        this.setSpeed(nextSpeed);
        const shown = this.ytIframe ? Math.min(2, this.speed) : this.speed;
        this._showStageOsd(`${shown.toFixed(2).replace(/\.00$/, '.0')}x`);
        flashHud();
        return;
      }
      case 'speed-reset': {
        this.setSpeed(action.rate || 1);
        this._showStageOsd('1.0x');
        flashHud();
        return;
      }
      case 'sync-live':
        this.syncLiveToEdge();
        this._showStageOsd('● 실시간 동기화');
        return;
      case 'toggle-fullscreen':
        this.toggleFullscreen();
        return;
      case 'toggle-theater':
        this.toggleUpNextCollapsed();
        this._showStageOsd(this.upNextCollapsed ? '영화관 모드' : '기본 보기');
        return;
      case 'next-video':
        this.playNextUpNext();
        return;
      case 'prev-video':
        this.playPrevUpNext();
        return;
      case 'save-playlist':
        this.openSaveToPlaylistForCurrent();
        return;
      case 'create-note':
        if (this.mediaSource && this.mediaSource.url) {
          this.plugin.createMediaNoteAndPlay(this.mediaSource.url);
        }
        return;
      case 'dock-right':
        this.plugin.dockCurrentVideoToRightSidebar();
        return;
      case 'open-external':
        this.openCurrentExternally();
        return;
      case 'toggle-help':
        this.toggleShortcutHelpPopover();
        return;
      default:
        return;
    }
  }

  playNextUpNext() {
    if (this.activePlaylistId && this.mediaSource) {
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.activePlaylistId);
      const curNorm = normalizePlaylistMediaEntry(this.mediaSource);
      const curIdx =
        pl && Array.isArray(pl.items) && curNorm
          ? pl.items.findIndex((x) => x && (x.id === curNorm.id || x.url === curNorm.url))
          : -1;
      if (pl && curIdx >= 0 && curIdx + 1 < pl.items.length) {
        this.playPlaylistItem(pl, pl.items[curIdx + 1]);
        return;
      }
    }
    if (Array.isArray(this._lastUpNextCandidates) && this._lastUpNextCandidates.length > 0) {
      const nextItem = this._lastUpNextCandidates[0];
      if (nextItem) {
        this.activePlaylistId = null;
        this.playFeedItem(nextItem);
        return;
      }
    }
    this._showStageOsd('다음 영상 없음');
  }

  playPrevUpNext() {
    if (this.activePlaylistId && this.mediaSource) {
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.activePlaylistId);
      const curNorm = normalizePlaylistMediaEntry(this.mediaSource);
      const curIdx =
        pl && Array.isArray(pl.items) && curNorm
          ? pl.items.findIndex((x) => x && (x.id === curNorm.id || x.url === curNorm.url))
          : -1;
      if (pl && curIdx > 0) {
        this.playPlaylistItem(pl, pl.items[curIdx - 1]);
        return;
      }
    }
    if (this.canGoBack()) {
      this.goBack();
      return;
    }
    this._showStageOsd('이전 영상 없음');
  }

  toggleUpNextCollapsed() {
    this.upNextCollapsed = !this.upNextCollapsed;
    this.plugin.settings.upNextCollapsed = this.upNextCollapsed;
    this.plugin.scheduleSaveSettings();
    if (this.upNextWrapEl) this.upNextWrapEl.toggleClass('is-collapsed', this.upNextCollapsed);
    if (this.upNextToggleBtn) this.upNextToggleBtn.toggleClass('is-active', !this.upNextCollapsed);
  }

  toggleFullscreen() {
    if (typeof document !== 'undefined' && document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
      return;
    }
    const target = this.stageEl || this.mediaEl || this.ytIframe || this.embedIframe;
    if (target && typeof target.requestFullscreen === 'function') {
      target.requestFullscreen().catch(() => {
        const { remote } = getElectronRemoteSafe();
        const win = remote && typeof remote.getCurrentWindow === 'function' ? remote.getCurrentWindow() : null;
        if (win && typeof win.setFullScreen === 'function') {
          win.setFullScreen(!win.isFullScreen());
        }
      });
    }
  }

  toggleShortcutHelpPopover() {
    if (!this.watchTopbarEl) return;
    if (this._shortcutPopoverEl) {
      this._shortcutPopoverEl.remove();
      this._shortcutPopoverEl = null;
      return;
    }
    const pop = this.watchTopbarEl.createDiv({ cls: 'ms-shortcut-popover' });
    this._shortcutPopoverEl = pop;
    pop.createDiv({ cls: 'ms-shortcut-popover-title', text: 'YouTube 호환 · Media Studio 단축키' });
    const rows = [
      ['Space / K', '재생 · 일시정지'],
      ['← / →', '앞·뒤 ±5초 이동'],
      ['J / L', '앞·뒤 ±10초 (생방송 L: 실시간)'],
      ['↑ / ↓', '볼륨 ±5% 조절'],
      ['0 ~ 9', '영상 0% ~ 90% 위치로 점프'],
      ['Home / End', '처음 / 끝으로 이동 (생방송: 실시간)'],
      [', / .', '이전 / 다음 1프레임 이동 (일시정지)'],
      ['< / > ([ / ])', '배속 ±0.25x (Shift+BS: 1.0x)'],
      ['M', '음소거 토글'],
      ['F / T', '전체화면 / 영화관 모드'],
      ['I', '미니 플레이어 토글 (허브로 작아지기 / 시청 화면 복귀)'],
      ['Shift + N / P', '다음 / 이전 영상'],
      ['/', '상단 검색창 포커스'],
      ['P / N / D / O', '저장 / 노트 / 도킹 / 외부 열기'],
      ['Alt+K / +Shift+V', '타임스탬프 / 프레임 캡처'],
      ['Alt + ← / →', '이전 / 다음 화면 (마우스 앞/뒤)'],
      ['Ctrl + 클릭 (휠)', '영상 · 채널 · 탭 새 탭으로 열기'],
    ];
    for (const [k, desc] of rows) {
      const r = pop.createDiv({ cls: 'ms-shortcut-row' });
      r.createEl('code', { text: k });
      r.createSpan({ text: desc });
    }
  }

  openSaveToPlaylistForCurrent() {
    if (!this.mediaSource) {
      new obsidian.Notice('현재 열려 있는 영상이 없습니다.');
      return;
    }
    const target = Object.assign({}, this.mediaSource, {
      channelTitle:
        this.mediaSource.channelTitle || (this.currentFeedItem && this.currentFeedItem.channelTitle) || '',
      thumbnail: this.mediaSource.thumbnail || (this.currentFeedItem && this.currentFeedItem.thumbnail) || '',
    });
    new PlaylistPickerModal(this.app, this.plugin, target, () => {
      if (this.viewMode === 'hub' && this.hubTab === 'playlists') {
        this._renderSidebarChannels();
        this._renderVideoGrid();
      }
      if (this.viewMode === 'watch' && this.activePlaylistId) {
        this._renderUpNextList();
      }
    }).open();
  }

  syncLiveToEdge() {
    if (this._liveEngine && this._liveEngine.syncToLiveEdge()) {
      new obsidian.Notice('실시간 최신 방송 위치로 동기화했습니다.');
      return;
    }
    if (this.mediaEl && this._vodHlsEngine) {
      try {
        const hls = this._vodHlsEngine.hls;
        if (hls && Number.isFinite(hls.liveSyncPosition) && hls.liveSyncPosition > 0) {
          this.mediaEl.currentTime = hls.liveSyncPosition;
          new obsidian.Notice('실시간 최신 방송 위치로 동기화했습니다.');
          return;
        }
        if (this.mediaEl.seekable && this.mediaEl.seekable.length > 0) {
          const end = this.mediaEl.seekable.end(this.mediaEl.seekable.length - 1);
          this.mediaEl.currentTime = Math.max(0, end - 1.5);
          new obsidian.Notice('실시간 최신 방송 위치로 동기화했습니다.');
        }
      } catch (_err) {
        // ignore
      }
    }
  }

  _closeCardActionMenu() {
    if (this._cardMenuEl) {
      this._cardMenuEl.remove();
      this._cardMenuEl = null;
    }
  }

  _openCardActionMenu(anchorEl, item, isPlaylistTab, selectedPl) {
    this._closeCardActionMenu();
    if (!anchorEl || !item || !this.contentEl) return;

    const menu = document.createElement('div');
    menu.className = 'ms-card-menu';
    this._cardMenuEl = menu;

    const addItem = (iconName, label, onClick, danger) => {
      const btn = menu.createEl('button', { cls: `ms-card-menu-item ${danger ? 'is-danger' : ''}` });
      const ic = btn.createSpan({ cls: 'ms-card-menu-ico' });
      obsidian.setIcon(ic, iconName);
      btn.createSpan({ text: label });
      btn.addEventListener('click', async (evt) => {
        evt.stopPropagation();
        this._closeCardActionMenu();
        await onClick();
      });
    };

    addItem('panel-top', '새 탭에서 재생 (Ctrl+클릭)', async () => {
      if (isPlaylistTab && selectedPl) {
        await this.plugin.openPlaylistItemInNewTab(selectedPl, item);
      } else {
        await this.plugin.openFeedItemInNewTab(item);
      }
    });

    addItem('list-plus', '플레이리스트에 저장', () => {
      new PlaylistPickerModal(this.app, this.plugin, item, () => {
        if (this.hubTab === 'playlists') {
          this._renderSidebarChannels();
          this._renderVideoGrid();
        }
        if (this.viewMode === 'watch') this._renderUpNextList();
      }).open();
    });

    addItem('file-plus-2', '옵시디언 노트 생성', async () => {
      if (!isPlaylistTab) await this.plugin.rssBridge.markItemState(item, { read: true });
      await this.plugin.createMediaNoteAndPlay(item.url);
    });

    if (isPlaylistTab && selectedPl) {
      addItem(
        'trash-2',
        '플레이리스트에서 제거',
        () => {
          if (removeVideoFromPlaylist(this.plugin.settings, selectedPl.id, item.id)) {
            this.plugin.scheduleSaveSettings();
            this._renderSidebarChannels();
            this._renderVideoGrid();
          }
        },
        true
      );
    } else if (item.id && String(item.id).startsWith('recent:')) {
      addItem(
        'x',
        '시청 기록에서 삭제',
        () => {
          this.plugin.removeRecentMediaItem(item._recentRawUrl || item.url);
          this._renderVideoGrid();
        },
        true
      );
    } else if (item.id) {
      addItem(item.read ? 'eye-off' : 'check-circle-2', item.read ? '안 본 영상으로 표시' : '시청 완료 표시', async () => {
        await this.plugin.rssBridge.markItemState(item, { read: !item.read });
        this._renderSidebarChannels();
        if (this.viewMode === 'hub') this._renderVideoGrid();
        else this._renderUpNextList();
      });
    }

    if (item.platform === 'youtube' && (item.aiCategoryId || item.origin === 'ghost_discovery')) {
      addItem('thumbs-up', '이런 영상 더 추천 (로컬 학습)', () => {
        this.plugin.recordGhostFeedback(item, 'like');
        new obsidian.Notice(`👍 '${item.aiCategoryLabel || item.channelTitle}' 선호 강화 (로컬 전용)`);
      });
      addItem(
        'eye-off',
        '관심 없음 (로컬 숨김)',
        () => {
          this.plugin.recordGhostFeedback(item, 'dismiss');
          this._renderVideoGrid();
        },
        true
      );
    }

    if (item.url) {
      addItem('external-link', '브라우저에서 열기', () => {
        window.open(item.url, '_blank');
      });
    }

    document.body.appendChild(menu);
    const rect = anchorEl.getBoundingClientRect();
    const mw = 196;
    const mh = menu.offsetHeight || 156;
    const vw = window.innerWidth || 1280;
    const vh = window.innerHeight || 800;
    // Open rightward from the ⋮ anchor when space permits so left channel names are NEVER obscured!
    const left =
      rect.left + mw <= vw - 12
        ? Math.max(8, rect.left - 4)
        : Math.max(8, Math.min(rect.right - mw, vw - mw - 10));
    const top = rect.bottom + mh + 10 > vh ? Math.max(8, rect.top - mh - 6) : rect.bottom + 4;
    menu.style.left = `${Math.round(left)}px`;
    menu.style.top = `${Math.round(top)}px`;
  }

  _resolveActiveChannelObject() {
    const bridge = this.plugin && this.plugin.rssBridge;
    if (!bridge) return null;
    if (this.currentFeedItem && this.currentFeedItem.channelKey) {
      const hit = bridge.channelByKey.get(this.currentFeedItem.channelKey);
      if (hit) return hit;
    }
    const cid =
      (this.mediaSource && this.mediaSource.channelId) ||
      (this.currentFeedItem && this.currentFeedItem.channelId) ||
      '';
    if (cid && Array.isArray(bridge.channels)) {
      return bridge.channels.find((c) => c && c.channelId === cid) || null;
    }
    return null;
  }

  _renderWatchMetaInfo() {
    if (!this.mediaSource) return;
    const ch = this._resolveActiveChannelObject();
    const isYt = this.mediaSource.kind === 'youtube';
    const isLive = this.mediaSource.kind === 'hls' && !this.mediaSource._isOffline;
    const isOffline = false;
    const plat = isYt ? 'youtube' : this.mediaSource.kind === 'twitch' ? 'twitch' : 'web';

    const rawChName =
      this.mediaSource.channelTitle ||
      (this.currentFeedItem && this.currentFeedItem.channelTitle) ||
      (ch && ch.title) ||
      '';
    const cleanChName = rawChName;

    if (this.watchAvatarWrapEl) {
      this.watchAvatarWrapEl.empty();
      const avatarCache = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
      const avUrl =
        this.mediaSource.channelAvatarUrl ||
        (ch && ch.avatarUrl) ||
        (this.mediaSource.channelId && avatarCache[this.mediaSource.channelId]) ||
        '';
      this._createChannelAvatarEl(this.watchAvatarWrapEl, {
        title: cleanChName || this.mediaSource.title || 'M',
        platform: plat,
        avatarUrl: avUrl,
        isLive,
        size: 'md',
      });
    }

    if (this.badgeEl) {
      const badgeLabel = isLive
        ? '● LIVE'
        : isOffline
          ? '방송 종료'
          : this.mediaSource.platformLabel || this.mediaSource.kind.toUpperCase();
      this.badgeEl.setText(badgeLabel);
      this.badgeEl.toggleClass('is-live', isLive);
      this.badgeEl.toggleClass('is-offline', isOffline);
      this.badgeEl.toggleClass('is-live-stream', Boolean(isLive && !isOffline));
      this.badgeEl.toggleClass('is-youtube', Boolean(isYt));
    }

    if (this.watchChannelNameEl) {
      this.watchChannelNameEl.setText(cleanChName || (isYt ? 'YouTube' : 'Media Studio'));
    }

    if (this.watchChannelMetaEl) {
      const folderText = ch && ch.folder ? formatSidebarFolderLabel(ch.folder) : '';
      const relDate =
        this.currentFeedItem && this.currentFeedItem.pubMs
          ? formatRelativeDateKo(this.currentFeedItem.pubMs, Date.now())
          : '';
      const subParts = [folderText && folderText !== cleanChName ? folderText : '', relDate].filter(Boolean);
      this.watchChannelMetaEl.setText(subParts.join(' · '));
    }

    if (this.titleEl) {
      this.titleEl.setText(this.mediaSource.title || this.mediaSource.url || 'Media Studio');
      this.titleEl.setAttribute('title', this.mediaSource.title || '');
    }
  }

  _renderThumbFallback(thumbWrap, opts) {
    if (!thumbWrap || thumbWrap.querySelector('.ms-thumb-fallback')) return;
    const o = opts || {};
    const fb = thumbWrap.createDiv({ cls: `ms-thumb-fallback ${o.compact ? 'is-compact' : ''}` });
    if (o.avatarUrl) {
      fb.createEl('img', {
        cls: 'ms-thumb-fallback-bg',
        attr: { src: o.avatarUrl, alt: '', 'aria-hidden': 'true' },
      });
    }
    const inner = fb.createDiv({ cls: 'ms-thumb-fallback-inner' });
    this._createChannelAvatarEl(inner, {
      title: o.channelTitle || '?',
      platform: o.platform || 'youtube',
      channelId: o.channelId || '',
      avatarUrl: o.avatarUrl || '',
      isLive: false,
      size: o.compact ? 'sm' : 'md',
    });
    inner.createSpan({
      cls: 'ms-thumb-fallback-label',
      text: o.compact ? (o.adult ? '19+' : '제한') : o.adult ? '19+ 썸네일 제한' : '썸네일 제한',
    });
  }

  _patchVisibleDurations() {
    if (!this.contentEl) return;
    const durCache = (this.plugin.settings && this.plugin.settings.videoDurationCache) || {};
    const thumbs = this.contentEl.querySelectorAll('.ms-card-thumb[data-ms-yt-vid]');
    for (const tw of Array.from(thumbs)) {
      const vid = tw.dataset && tw.dataset.msYtVid;
      if (!vid || !durCache[vid] || tw.querySelector('.ms-thumb-dur')) continue;
      tw.createSpan({
        cls: 'ms-thumb-dur',
        text: formatSecondsToTimestamp(durCache[vid]),
      });
    }
  }

  _patchVisibleAvatarsAndNames() {
    if (!this.contentEl) return;
    const avatarCache = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
    const nodes = this.contentEl.querySelectorAll('.ms-avatar[data-ms-cid]');
    for (const wrap of Array.from(nodes)) {
      const cid = wrap.dataset && wrap.dataset.msCid;
      if (!cid) continue;
      const url = avatarCache[cid];
      if (!url || wrap.querySelector('img.ms-avatar-img')) continue;
      const fallbackSpan = wrap.querySelector('.ms-avatar-initial');
      const img = wrap.createEl('img', {
        cls: 'ms-avatar-img',
        attr: { src: url, alt: '', loading: 'eager', decoding: 'async' },
      });
      if (fallbackSpan) fallbackSpan.style.display = 'none';
      img.addEventListener('error', () => {
        img.remove();
        if (fallbackSpan) fallbackSpan.style.display = '';
      });
    }
  }

  _isMediaActuallyPlaying() {
    if (!this.mediaSource || this.mediaSource._isOffline) return false;
    if (this.isPlaying) return true;
    try {
      if (this.mediaEl && !this.mediaEl.paused && !this.mediaEl.ended) return true;
    } catch (_err) {}
    return false;
  }

  _toggleFloatingMiniplayer() {
    if (!this.mediaSource || this.mediaSource._isOffline) return;
    if (this._shortcutPopoverEl) {
      this._shortcutPopoverEl.remove();
      this._shortcutPopoverEl = null;
    }
    if (this.viewMode === 'watch') {
      if (typeof document !== 'undefined' && document.fullscreenElement) {
        try {
          document.exitFullscreen();
        } catch (_err) {}
      }
      this.showHubMode(false, { forcePip: true });
      return;
    }
    this.navigateToWatchCurrent();
  }

  _silenceHiddenPlayback() {
    if (this._pipActive && this.pipEl && this.pipEl.style.display !== "none") return;
    this._destroyActiveLiveEngine();
    silenceMediaElement(this.mediaEl);
    silenceMediaElement(this.ytIframe);
    silenceMediaElement(this.embedIframe);
    this.isPlaying = false;
    if (this.pipEl) this.pipEl.style.display = "none";
    this._pipActive = false;
    cleanupOrphanMediaStudioPlayers();
  }

  _snapshotPinnedFeedItems() {
    const pinned = new Set();
    try {
      const items = this._getFilteredGridItems() || [];
      for (const it of items) {
        const id = String((it && (it.id || it.videoId)) || "");
        if (id) pinned.add(id);
      }
    } catch (_err) {}
    this._pinnedFeedItemIds = pinned;
  }

  _countPendingNewFeedItems() {
    const pinned = this._pinnedFeedItemIds;
    if (!pinned || pinned.size === 0) return 0;
    let n = 0;
    try {
      const items = this._getFilteredGridItems() || [];
      for (const it of items) {
        const id = String((it && (it.id || it.videoId)) || "");
        if (id && !pinned.has(id)) n += 1;
      }
    } catch (_err) { return 0; }
    return n;
  }

  _offerPendingNewFeedItems() {
    const n = this._countPendingNewFeedItems();
    this._pendingNewItemCount = n;
    const banner = this.newItemsBannerEl;
    if (!banner) return;
    if (n <= 0) {
      banner.style.display = "none";
      banner.setText("");
      return;
    }
    banner.setText("새 영상 " + n.toLocaleString() + "개 · 클릭하면 지금 피드에 반영");
    banner.style.display = "flex";
  }

  _applyPendingNewFeedItems() {
    this._pendingNewItemCount = 0;
    if (this.newItemsBannerEl) {
      this.newItemsBannerEl.style.display = "none";
      this.newItemsBannerEl.setText("");
    }
    if (this.viewMode === "hub") {
      if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
      this._lastHubScrollTop = 0;
      this._renderVideoGrid({ keepScroll: false, scrollTop: 0 });
      this._snapshotPinnedFeedItems();
    }
  }

  _patchVisibleFeedCards() {
    if (!this.videoGridEl || !this.plugin || !this.plugin.rssBridge) return;
    const nowMs = Date.now();
    const cards = this.videoGridEl.querySelectorAll(".ms-video-card[data-ms-item-id]");
    for (const card of Array.from(cards)) {
      const id = card.dataset && card.dataset.msItemId;
      if (!id) continue;
      const item = this.plugin.rssBridge.itemById.get(id);
      if (!item) {
        if (card.classList.contains("is-live")) {
          card.classList.remove("is-live");
          card.classList.add("is-offline");
          const badge = card.querySelector(".ms-thumb-badge");
          if (badge) {
            badge.className = "ms-thumb-badge is-offline";
            badge.textContent = "OFF";
          }
          const dateEl = card.querySelector(".ms-card-date");
          if (dateEl) {
            dateEl.classList.remove("is-live");
            dateEl.setText("종료된 방송");
          }
        }
        continue;
      }
      card.classList.toggle("is-live", Boolean(item.isLive));
      card.classList.toggle("is-offline", Boolean(item.isOfflineLive));
      const titleEl = card.querySelector(".ms-card-title");
      if (titleEl && item.title) titleEl.setText(item.title);
      const badge = card.querySelector(".ms-thumb-badge");
      if (badge && (item.isLive || item.isOfflineLive || item.isShort)) {
        badge.className = "ms-thumb-badge " + (item.isLive ? "is-live" : item.isOfflineLive ? "is-offline" : "is-short");
        badge.textContent = item.isLive
          ? (item.viewerCount > 0 ? "LIVE " + formatCompactCount(item.viewerCount) : "LIVE")
          : (item.isOfflineLive ? "OFF" : "SHORTS");
      }
      const dateEl = card.querySelector(".ms-card-date");
      if (dateEl) {
        dateEl.classList.toggle("is-live", Boolean(item.isLive));
        if (item.isLive) dateEl.setText("생방송 중");
        else if (item.isOfflineLive) dateEl.setText("종료된 방송");
        else if (item.pubMs > 0) dateEl.setText(formatRelativeDateKo(item.pubMs, nowMs));
      }
    }
    this._patchVisibleAvatarsAndNames();
  }

  _patchSidebarLiveIndicators() {
    if (!this.channelListEl || !this.plugin || !this.plugin.rssBridge) return;
    let hasKeys = false;
    for (const row of Array.from(this.channelListEl.querySelectorAll(".ms-ch-row"))) {
      if (row.dataset && row.dataset.msChannelKey) {
        hasKeys = true;
        const ch = this.plugin.rssBridge.channelByKey.get(row.dataset.msChannelKey);
        if (!ch) continue;
        if (ch.isLive) row.classList.add("is-live");
        else row.classList.remove("is-live");
      }
    }
    if (!hasKeys) this._renderSidebarChannels();
  }

  // === Hub Sidebar: Dynamic RSS Folders OR Playlists ===
  _createChannelAvatarEl(parent, opts) {
    const o = opts || {};
    const size = o.size || 'sm'; // 'xs' (20px) | 'sm' (24px sidebar) | 'md' (34px card/watch)
    const visual = computeChannelAvatarVisual(o.title, o.platform);
    const wrap = parent.createDiv({
      cls: `ms-avatar is-${size} ${o.platform === 'twitch' ? 'is-live-stream' : o.platform === 'youtube' ? 'is-youtube' : 'is-other'} ${o.isLive ? 'is-live' : ''}`,
    });
    if (o.channelId) {
      wrap.dataset.msCid = o.channelId;
    }
    wrap.style.background = visual.bgGradient;
    const fallbackSpan = wrap.createSpan({ cls: 'ms-avatar-initial', text: visual.initial });
    if (o.avatarUrl) {
      const img = wrap.createEl('img', {
        cls: 'ms-avatar-img',
        attr: { src: o.avatarUrl, alt: '', loading: 'eager', decoding: 'async' },
      });
      fallbackSpan.style.display = 'none';
      img.addEventListener('error', () => {
        img.remove();
        fallbackSpan.style.display = '';
      });
    }
    return wrap;
  }

  _renderSidebarChannels() {
    if (!this.channelListEl) return;
    this.channelListEl.empty();

    const q = this.channelSearchQuery.trim().toLowerCase();

    if (this.hubTab === 'algo') {
      const sf = this.plugin.smartFeedData;
      const cats = sf && Array.isArray(sf.categories) ? sf.categories : [];
      const audit = (sf && sf.privacy_audit) || {};
      const vloop = (sf && sf.verification_loop) || {};

      const privCard = this.channelListEl.createDiv({ cls: 'ms-ghost-side-card' });
      const privHead = privCard.createDiv({ cls: 'ms-ghost-side-head' });
      const lockIco = privHead.createSpan({ cls: 'ms-btn-ico' });
      obsidian.setIcon(lockIco, 'shield-check');
      privHead.createSpan({ text: '고스트 비밀 모드' });
      privCard.setAttribute('title', buildGhostPrivacyTooltip(audit));
      privCard.createDiv({
        cls: 'ms-ghost-side-meta',
        text: `쿠키 ${Number(audit.cookies_sent || 0)} · Google 무전송 · ${vloop.passed ? '검증 PASS' : '로컬 실행'}`,
      });

      const refreshAlgoBtn = this.channelListEl.createEl('button', {
        cls: `ms-btn ms-cta-btn ms-new-pl-btn ${this._isAlgoRefreshing ? 'is-loading' : ''}`,
        text: this._isAlgoRefreshing ? '스페짱 고스트 탐색 중...' : '↻ 고스트 알고리즘 갱신',
      });
      refreshAlgoBtn.addEventListener('click', () => this._handleRefreshGhostAlgorithm());

      const allRow = this.channelListEl.createDiv({
        cls: `ms-ch-row is-ai-cat-row ${this.selectedAiCategoryId === 'all' ? 'is-selected' : ''}`,
      });
      allRow.createSpan({ cls: 'ms-ai-cat-emoji', text: '✨' });
      allRow.createSpan({ cls: 'ms-ch-name', text: '전체 신규 발굴' });
      allRow.createSpan({
        cls: 'ms-ch-badge',
        text: String(sf && Array.isArray(sf.algorithm_feed) ? sf.algorithm_feed.length : 0),
      });
      allRow.addEventListener('click', () => {
        this._syncCurrentNavSnapshot();
        this.selectedAiCategoryId = 'all';
        this.visibleLimit = PAGE_SIZE;
        this._renderSidebarChannels();
        this._renderVideoGrid();
        this._pushNavSnapshot();
      });

      for (const cat of cats) {
        if (!cat || !cat.id) continue;
        if ((Number(cat.algo_count) || 0) <= 0 && this.selectedAiCategoryId !== cat.id) continue;
        if (q && !`${cat.label} ${cat.description || ''}`.toLowerCase().includes(q)) continue;
        const row = this.channelListEl.createDiv({
          cls: `ms-ch-row is-ai-cat-row ${this.selectedAiCategoryId === cat.id ? 'is-selected' : ''}`,
        });
        row.createSpan({ cls: 'ms-ai-cat-emoji', text: cat.emoji || '✨' });
        row.createSpan({ cls: 'ms-ch-name', text: cat.label || cat.id });
        if (cat.is_emerging) {
          row.createSpan({ cls: 'ms-ai-em-dot', attr: { title: '최근 급상승 취향' }, text: 'HOT' });
        }
        row.createSpan({ cls: 'ms-ch-badge', text: String(Number(cat.algo_count) || 0) });
        row.addEventListener('click', () => {
          this._syncCurrentNavSnapshot();
          this.selectedAiCategoryId = cat.id;
          this.visibleLimit = PAGE_SIZE;
          this._renderSidebarChannels();
          this._renderVideoGrid();
          if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
          this._pushNavSnapshot();
        });
      }
      return;
    }

    if (this.hubTab === 'playlists') {
      ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
      const playlists = this.plugin.settings.playlists || [];
      if (!this.selectedPlaylistId || !playlists.some((p) => p.id === this.selectedPlaylistId)) {
        this.selectedPlaylistId = playlists[0] ? playlists[0].id : null;
      }

      const newPlBtn = this.channelListEl.createEl('button', {
        cls: 'ms-btn ms-cta-btn ms-new-pl-btn',
      });
      const plusIco = newPlBtn.createSpan({ cls: 'ms-btn-ico' });
      obsidian.setIcon(plusIco, 'plus');
      newPlBtn.createSpan({ text: '새 플레이리스트 만들기' });
      newPlBtn.addEventListener('click', () => {
        new PlaylistPromptModal(this.app, '새 플레이리스트 만들기', '', '생성', (name) => {
          const pl = createPlaylist(this.plugin.settings, name);
          if (pl) {
            this._syncCurrentNavSnapshot();
            this.selectedPlaylistId = pl.id;
            this.plugin.scheduleSaveSettings();
            this._renderSidebarChannels();
            this._renderVideoGrid();
            this._pushNavSnapshot();
          }
        }).open();
      });

      const filteredPls = playlists.filter((p) => !q || p.name.toLowerCase().includes(q));
      for (const pl of filteredPls) {
        const row = this.channelListEl.createDiv({
          cls: `ms-ch-row is-playlist-row ${this.selectedPlaylistId === pl.id ? 'is-selected' : ''}`,
        });
        const plIco = row.createSpan({ cls: 'ms-row-lead-ico is-playlist' });
        obsidian.setIcon(plIco, 'list-video');
        row.createSpan({ cls: 'ms-ch-name', text: pl.name });

        const acts = row.createDiv({ cls: 'ms-ch-row-actions' });
        const renBtn = acts.createEl('button', { cls: 'ms-row-icon-btn' });
        obsidian.setIcon(renBtn, 'pencil');
        renBtn.setAttribute('title', '이름 변경');
        renBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          new PlaylistPromptModal(this.app, '플레이리스트 이름 변경', pl.name, '변경', (newName) => {
            if (renamePlaylist(this.plugin.settings, pl.id, newName)) {
              this.plugin.scheduleSaveSettings();
              this._renderSidebarChannels();
              this._renderVideoGrid();
            }
          }).open();
        });

        const delBtn = acts.createEl('button', { cls: 'ms-row-icon-btn' });
        obsidian.setIcon(delBtn, 'trash-2');
        delBtn.setAttribute('title', '플레이리스트 삭제');
        delBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          deletePlaylist(this.plugin.settings, pl.id);
          if (this.selectedPlaylistId === pl.id) {
            this.selectedPlaylistId = this.plugin.settings.playlists[0] ? this.plugin.settings.playlists[0].id : null;
          }
          if (this.activePlaylistId === pl.id) this.activePlaylistId = null;
          this.plugin.scheduleSaveSettings();
          new obsidian.Notice(`'${pl.name}' 플레이리스트 삭제됨`);
          this._renderSidebarChannels();
          this._renderVideoGrid();
        });

        row.createSpan({ cls: 'ms-ch-badge', text: String(pl.items.length) });
        row.addEventListener('click', () => {
          this._syncCurrentNavSnapshot();
          this.selectedPlaylistId = pl.id;
          this.visibleLimit = PAGE_SIZE;
          this._lastHubScrollTop = 0;
          this.showHubMode(true);
          this._renderSidebarChannels();
          this._renderVideoGrid();
          if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
          this._pushNavSnapshot();
        });
      }
      return;
    }

    const bridge = this.plugin.rssBridge;
    const allChannels = bridge.channels || [];
    const visibleChannels = allChannels.filter((ch) => {
      if (this.hubTab === 'youtube' && ch.platform !== 'youtube') return false;
      if (q) {
        return `${ch.title} ${ch.folder}`.toLowerCase().includes(q);
      }
      return true;
    });

    const allRow = this.channelListEl.createDiv({
      cls: `ms-ch-row is-all-row ${this.selectedFolder === 'all' && !this.selectedChannelKey ? 'is-selected' : ''}`,
    });
    const allIco = allRow.createSpan({ cls: 'ms-row-lead-ico' });
    obsidian.setIcon(allIco, 'layers');
    allRow.createSpan({ cls: 'ms-ch-name', text: '전체 구독' });
    allRow.createSpan({ cls: 'ms-ch-badge', text: String(visibleChannels.length) });
    allRow.addEventListener('click', () => {
      this._syncCurrentNavSnapshot();
      this.selectedFolder = 'all';
      this.selectedChannelKey = null;
      this.visibleLimit = PAGE_SIZE;
      this._lastHubScrollTop = 0;
      this.showHubMode(true);
      this._renderSidebarChannels();
      this._renderVideoGrid();
      if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
      this._pushNavSnapshot();
    });

    // Live channels pinned at top
    const liveChannels = visibleChannels.filter((c) => c.isLive);
    if (liveChannels.length > 0) {
      const liveHead = this.channelListEl.createDiv({ cls: 'ms-side-group-head is-live-head' });
      liveHead.createSpan({ cls: 'ms-live-beacon-dot' });
      liveHead.createSpan({ cls: 'ms-folder-title', text: 'LIVE NOW' });
      liveHead.createSpan({ cls: 'ms-ch-badge is-live', text: String(liveChannels.length) });
      for (const ch of liveChannels) {
        const row = this.channelListEl.createDiv({
          cls: `ms-ch-row is-live ${this.selectedChannelKey === ch.key ? 'is-selected' : ''}`,
        });
        this._createChannelAvatarEl(row, {
          title: ch.title,
          platform: ch.platform,
          avatarUrl: ch.avatarUrl,
          isLive: true,
          size: 'sm',
        });
        const nameCol = row.createDiv({ cls: 'ms-ch-live-col' });
        nameCol.createSpan({ cls: 'ms-ch-name', text: ch.title });
        if (ch.liveTitle) {
          nameCol.createSpan({ cls: 'ms-ch-live-sub', text: ch.liveTitle.replace(/^\[LIVE\]\s*/i, '') });
        }
        row.createSpan({
          cls: 'ms-ch-viewer-pill',
          text: ch.viewerCount > 0 ? formatCompactCount(ch.viewerCount) : 'LIVE',
        });
        const buildLiveItem = () => {
          const existingLiveItem = (this.plugin.rssBridge.items || []).find(
            (it) => it && it.isLive && (it.channelId === ch.channelId || it.channelKey === ch.key)
          );
          return (
            existingLiveItem || {
              id: `live:${ch.channelId || ch.key}`,
              guid: `live:${ch.channelId || ch.key}`,
              platform: ch.platform || 'youtube',
              subkind: 'live',
              videoId: ch.channelId || '',
              url: ch.siteUrl || ch.url || '',
              title: ch.liveTitle
                ? ch.liveTitle.startsWith('[LIVE]')
                  ? ch.liveTitle
                  : `[LIVE] ${ch.liveTitle}`
                : `[LIVE] ${ch.title}`,
              channelKey: ch.key,
              channelTitle: ch.title,
              channelId: ch.channelId,
              folder: ch.folder || ch.platform || 'live',
              feedUrl: ch.url || '',
              thumbnail: '',
              isLive: true,
            }
          );
        };
        this._bindNewTabClick(
          row,
          () => {
            this.activePlaylistId = null;
            this.playFeedItem(buildLiveItem());
          },
          () => {
            this.plugin.openFeedItemInNewTab(buildLiveItem());
          }
        );
      }
    }

    const folderMap = new Map();
    for (const ch of visibleChannels) {
      const fl = ch.folder || ch.platform;
      if (!folderMap.has(fl)) folderMap.set(fl, []);
      folderMap.get(fl).push(ch);
    }

    const sortedFolders = Array.from(folderMap.keys()).sort((a, b) => a.localeCompare(b, 'ko'));

    for (const folderName of sortedFolders) {
      const chList = folderMap.get(folderName);
      const isCollapsed = !q && this._collapsedFolders.has(folderName);
      const displayFolder = formatSidebarFolderLabel(folderName);

      const fHead = this.channelListEl.createDiv({
        cls: `ms-side-group-head is-yt-grp ${this.selectedFolder === folderName && !this.selectedChannelKey ? 'is-selected' : ''}`,
      });
      const toggleSpan = fHead.createSpan({ cls: 'ms-folder-caret' });
      obsidian.setIcon(toggleSpan, isCollapsed ? 'chevron-right' : 'chevron-down');
      toggleSpan.addEventListener('click', (evt) => {
        evt.stopPropagation();
        if (this._collapsedFolders.has(folderName)) this._collapsedFolders.delete(folderName);
        else this._collapsedFolders.add(folderName);
        this._renderSidebarChannels();
      });

      const titleSpan = fHead.createSpan({ cls: 'ms-folder-title', text: displayFolder });
      titleSpan.setAttribute('title', `${displayFolder} · ${chList.length}개 채널`);
      fHead.createSpan({ cls: 'ms-folder-count', text: String(chList.length) });
      this._bindNewTabClick(
        fHead,
        () => {
          this._syncCurrentNavSnapshot();
          this.selectedFolder = folderName;
          this.selectedChannelKey = null;
          this.visibleLimit = PAGE_SIZE;
          this._lastHubScrollTop = 0;
          this.showHubMode(true);
          this._renderSidebarChannels();
          this._renderVideoGrid();
          if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
          this._pushNavSnapshot();
        },
        () => {
          this.plugin.openHubInNewTab({ hubTab: this.hubTab || 'all', selectedFolder: folderName, selectedChannelKey: null });
        }
      );

      if (isCollapsed) continue;

      for (const ch of chList) {
        if (ch.platform === 'youtube' && isRawYouTubeChannelId(ch.title)) continue;
        const row = this.channelListEl.createDiv({
          cls: `ms-ch-row ${ch.platform === 'twitch' ? 'is-live-stream' : 'is-youtube'} ${ch.isLive ? 'is-live' : ''} ${this.selectedChannelKey === ch.key ? 'is-selected' : ''}`,
        });
        this._createChannelAvatarEl(row, {
          title: ch.title,
          platform: ch.platform,
          channelId: ch.channelId || ch.key,
          avatarUrl: ch.avatarUrl,
          isLive: ch.isLive,
          size: 'sm',
        });
        const displayTitle = ch.title;
        const nameEl = row.createSpan({ cls: 'ms-ch-name', text: displayTitle || ch.title });
        nameEl.setAttribute('title', `${ch.title} (${displayFolder})`);
        if (ch.isLive) {
          row.createSpan({
            cls: 'ms-ch-viewer-pill',
            text: ch.viewerCount > 0 ? `● ${formatCompactCount(ch.viewerCount)}` : '● LIVE',
          });
        } else if (ch.unreadCount > 0) {
          row.createSpan({ cls: 'ms-ch-badge is-hover-only', text: String(ch.unreadCount) });
        }

        this._bindNewTabClick(
          row,
          async () => {
            this._syncCurrentNavSnapshot();
            this.selectedChannelKey = ch.key;
            this.selectedFolder = 'all';
            this.visibleLimit = PAGE_SIZE;
            this._lastHubScrollTop = 0;
            this.showHubMode(true);
            this._renderSidebarChannels();
            this._renderVideoGrid();
            if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
            this._pushNavSnapshot();

            this.setStatusText(`${ch.title} 최신 피드 확인 중...`);
            const fetched = await this.plugin.rssBridge.refreshSingleChannelLive(ch);
            this.setStatusText(`${ch.title} · 최신 ${fetched}건`);
            this._renderSidebarChannels();
            if (this.viewMode === 'hub') this._renderVideoGrid();
          },
          () => {
            this.plugin.openHubInNewTab({
              hubTab: this.hubTab || 'all',
              selectedFolder: 'all',
              selectedChannelKey: ch.key,
              refreshChannel: ch,
            });
          }
        );
      }
    }

    if (visibleChannels.length === 0) {
      this.channelListEl.createDiv({
        cls: 'ms-empty-note',
        text: '표시할 RSS 구독 채널이 없습니다.',
      });
    } else {
      // Priority-1 hydration for top visible YouTube sidebar channels (persisted to channelAvatarCache)
      const topSideYtIds = [];
      for (const folderName of sortedFolders) {
        const chList = folderMap.get(folderName) || [];
        for (const ch of chList) {
          const fetchKey = ch && (ch.channelId || ch.key);
          if (ch && ch.platform === 'youtube' && fetchKey && !ch.avatarUrl) {
            topSideYtIds.push(fetchKey);
            if (topSideYtIds.length >= 32) break;
          }
        }
        if (topSideYtIds.length >= 32) break;
      }
      if (
        topSideYtIds.length > 0 &&
        this.plugin.rssBridge &&
        typeof this.plugin.rssBridge.prefetchYouTubeChannelMetadata === 'function'
      ) {
        this.plugin.rssBridge
          .prefetchYouTubeChannelMetadata(topSideYtIds, () => {
            this._patchVisibleAvatarsAndNames();
          })
          .catch(() => {});
      }
    }
  }

  async _handleRefreshGhostAlgorithm() {
    if (this._isAlgoRefreshing) return;
    this._isAlgoRefreshing = true;
    this._renderSidebarChannels();
    this._renderAiCategoryBar();
    new obsidian.Notice('🔒 스페짱 AI 고스트 알고리즘 탐색을 백그라운드에서 시작합니다 (Google 쿠키 0)...');
    try {
      const ok = await this.plugin.triggerGhostRecommenderRefresh();
      await this.plugin.loadSmartFeed(true);
      if (ok) {
        new obsidian.Notice('✨ 스페짱 AI 카테고리 & 고스트 알고리즘 추천 갱신 완료!');
      } else {
        new obsidian.Notice('고스트 알고리즘 갱신에 실패했습니다. 기존 캐시 피드를 유지합니다.');
      }
    } finally {
      this._isAlgoRefreshing = false;
      if (this.viewMode === 'hub') {
        this._renderSidebarChannels();
        this._renderVideoGrid();
      }
    }
  }

  _renderAiCategoryBar() {
    if (!this.aiCategoryBarEl) return;
    this.aiCategoryBarEl.empty();

    const sf = this.plugin.smartFeedData;
    const hasSmart = Boolean(sf && Array.isArray(sf.smart_feed) && sf.smart_feed.length > 0);
    const hasAlgo = Boolean(sf && Array.isArray(sf.algorithm_feed) && sf.algorithm_feed.length > 0);
    const isYtTab = this.hubTab === 'youtube' && !this.selectedChannelKey && this.selectedFolder === 'all';
    const isAlgoTab = this.hubTab === 'algo';

    if (!isAlgoTab && !(isYtTab && hasSmart)) {
      this.aiCategoryBarEl.style.display = 'none';
      return;
    }

    this.aiCategoryBarEl.style.display = 'flex';
    const pillsWrap = this.aiCategoryBarEl.createDiv({ cls: 'ms-ai-cat-pills' });

    if (isYtTab) {
      const smartBtn = pillsWrap.createEl('button', {
        cls: `ms-btn ms-ai-pill is-mode-pill ${this.ytSmartMode ? 'is-active' : ''}`,
        text: '✨ 스페짱 추천',
      });
      smartBtn.addEventListener('click', () => {
        this._syncCurrentNavSnapshot();
        this.ytSmartMode = true;
        this.selectedAiCategoryId = 'all';
        this.visibleLimit = PAGE_SIZE;
        this._renderVideoGrid();
        this._pushNavSnapshot();
      });

      const subBtn = pillsWrap.createEl('button', {
        cls: `ms-btn ms-ai-pill is-mode-pill ${!this.ytSmartMode ? 'is-active' : ''}`,
        text: '구독 최신피드',
      });
      subBtn.addEventListener('click', () => {
        this._syncCurrentNavSnapshot();
        this.ytSmartMode = false;
        this.visibleLimit = PAGE_SIZE;
        this._renderVideoGrid();
        this._pushNavSnapshot();
      });

      if (this.ytSmartMode && sf && Array.isArray(sf.categories)) {
        const allCatBtn = pillsWrap.createEl('button', {
          cls: `ms-btn ms-ai-pill ${this.selectedAiCategoryId === 'all' ? 'is-active' : ''}`,
          text: '전체 카테고리',
        });
        allCatBtn.addEventListener('click', () => {
          this.selectedAiCategoryId = 'all';
          this.visibleLimit = PAGE_SIZE;
          this._renderVideoGrid();
        });
        for (const cat of sf.categories) {
          if (!cat || !cat.id || Number(cat.smart_count || 0) <= 0) continue;
          const b = pillsWrap.createEl('button', {
            cls: `ms-btn ms-ai-pill ${cat.is_emerging ? 'is-emerging' : ''} ${this.selectedAiCategoryId === cat.id ? 'is-active' : ''}`,
            text: `${cat.emoji || '✨'} ${cat.label} (${cat.smart_count})`,
          });
          if (cat.description) b.setAttribute('title', cat.description);
          b.addEventListener('click', () => {
            this.selectedAiCategoryId = cat.id;
            this.visibleLimit = PAGE_SIZE;
            this._renderVideoGrid();
          });
        }
      }
      return;
    }

    const audit = (sf && sf.privacy_audit) || {};
    const ghostPill = pillsWrap.createSpan({
      cls: 'ms-ghost-badge-pill',
      text: '🔒 고스트 비밀 · Google 무전송',
    });
    ghostPill.setAttribute('title', buildGhostPrivacyTooltip(audit));

    const mkAlgoToggle = (label, active, onClick) => {
      const b = pillsWrap.createEl('button', {
        cls: `ms-btn ms-ai-pill is-algo-toggle ${active ? 'is-active' : ''}`,
        text: label,
      });
      b.addEventListener('click', onClick);
      return b;
    };

    mkAlgoToggle('신규 채널만', this.algoNewChannelOnly, () => {
      this.algoNewChannelOnly = !this.algoNewChannelOnly;
      this.visibleLimit = PAGE_SIZE;
      this._renderVideoGrid();
    });
    mkAlgoToggle('급상승 취향만', this.algoEmergingOnly, () => {
      this.algoEmergingOnly = !this.algoEmergingOnly;
      this.visibleLimit = PAGE_SIZE;
      this._renderVideoGrid();
    });

    if (hasAlgo && Array.isArray(sf.categories)) {
      const allBtn = pillsWrap.createEl('button', {
        cls: `ms-btn ms-ai-pill ${this.selectedAiCategoryId === 'all' ? 'is-active' : ''}`,
        text: '전체 발굴',
      });
      allBtn.addEventListener('click', () => {
        this.selectedAiCategoryId = 'all';
        this.visibleLimit = PAGE_SIZE;
        this._renderSidebarChannels();
        this._renderVideoGrid();
      });
      for (const cat of sf.categories) {
        if (!cat || !cat.id || Number(cat.algo_count || 0) <= 0) continue;
        const b = pillsWrap.createEl('button', {
          cls: `ms-btn ms-ai-pill ${cat.is_emerging ? 'is-emerging' : ''} ${this.selectedAiCategoryId === cat.id ? 'is-active' : ''}`,
          text: `${cat.emoji || '✨'} ${cat.label} (${cat.algo_count})`,
        });
        if (cat.description) b.setAttribute('title', cat.description);
        b.addEventListener('click', () => {
          this.selectedAiCategoryId = cat.id;
          this.visibleLimit = PAGE_SIZE;
          this._renderSidebarChannels();
          this._renderVideoGrid();
        });
      }
    }
  }

  // === Hub Video Card Grid ===
  _getFilteredGridItems() {
    if (this.hubTab === 'algo') {
      return filterSmartAlgorithmItems(this.plugin.smartFeedData, {
        mode: 'algorithm',
        categoryId: this.selectedAiCategoryId,
        newChannelOnly: this.algoNewChannelOnly,
        emergingOnly: this.algoEmergingOnly,
        hideShorts: this.hideShorts,
        query: this.searchQuery,
        dismissedIds: this.plugin._localDismissedIds,
      });
    }

    if (
      this.hubTab === 'youtube' &&
      this.ytSmartMode &&
      !this.selectedChannelKey &&
      this.selectedFolder === 'all' &&
      this.plugin.smartFeedData &&
      Array.isArray(this.plugin.smartFeedData.smart_feed) &&
      this.plugin.smartFeedData.smart_feed.length > 0
    ) {
      return filterSmartAlgorithmItems(this.plugin.smartFeedData, {
        mode: 'smart',
        categoryId: this.selectedAiCategoryId,
        hideShorts: this.hideShorts,
        query: this.searchQuery,
        dismissedIds: this.plugin._localDismissedIds,
      });
    }

    if (this.hubTab === 'playlists') {
      ensurePlaylistsInitialized(this.plugin.settings, this.plugin.rssBridge.items);
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId);
      if (!pl || !Array.isArray(pl.items)) return [];
      const q = this.searchQuery.trim();
      return pl.items
        .filter((it) => !q || msItemMatchesSearch(it, q))
        .map((it) => ({
          id: it.id,
          guid: it.url,
          platform: it.platform || (it.kind === 'youtube' ? 'youtube' : 'web'),
          subkind: it.kind,
          videoId: it.videoId || it.videoNo || it.channelId || '',
          videoNo: it.videoNo || '',
          clipUid: it.clipUid || '',
          channelId: it.channelId || '',
          channelKey: '',
          channelTitle: it.channelTitle || (it.kind === 'youtube' ? 'YouTube' : 'Media'),
          folder: 'playlist',
          feedUrl: '',
          title: it.title || it.url,
          url: it.url,
          thumbnail: fixThumbnailUrl(it.thumbnail, it.platform, it.kind === 'youtube' ? it.videoId : ''),
          pubMs: Number(it.addedAtMs) || 0,
          durationSec: Number(it.durationSec) || 0,
          viewerCount: 0,
          isLive: it.kind === 'hls',
          isShort: false,
          read: false,
          starred: false,
        }));
    }

    if (this.hubTab === 'recent') {
      const recents = (this.plugin.settings.recentMedia || []).filter((x) => x && x.kind !== 'local');
      const avatarCache = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
      const q = this.searchQuery.trim();
      const mapped = recents.map((r) => normalizeRecentMediaEntry(r, this.plugin.rssBridge, avatarCache));
      return dedupeRecentMediaItems(mapped).filter((it) => !q || msItemMatchesSearch(it, q));
    }

    const localItems = filterAndSortFeedVideos(
      this.plugin.rssBridge.items,
      {
        platform: this.hubTab === 'youtube' ? 'youtube' : 'all',
        folder: this.selectedFolder,
        channelKey: this.selectedChannelKey,
        query: this.searchQuery,
        unreadOnly: this.unreadOnly,
        liveOnly: this.liveOnly,
        hideShorts: this.hideShorts,
        daysLimit: this.daysLimit,
        sortBy: this.sortBy || 'newest',
      },
      Date.now()
    );
    return this._mergeRemoteSearchItems(localItems);
  }

  _mergeRemoteSearchItems(localItems) {
    const q = String(this.searchQuery || '').trim();
    const base = Array.isArray(localItems) ? localItems.slice() : [];
    if (!q || (this.hubTab !== 'all' && this.hubTab !== 'youtube' && this.hubTab !== 'algo')) {
      return base;
    }
    if (this._remoteSearchQuery === q && Array.isArray(this._remoteSearchItems) && this._remoteSearchItems.length > 0) {
      const dismissed = this.plugin && this.plugin._localDismissedIds;
      const seen = new Set(base.map((it) => String((it && (it.videoId || it.id)) || '')));
      for (const raw of this._remoteSearchItems) {
        const it = normalizeGhostSmartItem(raw, dismissed);
        if (!it || seen.has(String(it.videoId || ''))) continue;
        if (this.hideShorts && it.isShort) continue;
        seen.add(String(it.videoId || ''));
        it.origin = it.origin || 'youtube_search';
        base.push(it);
      }
    }
    base.sort((a, b) => {
      const aShort = Boolean(a && a.isShort);
      const bShort = Boolean(b && b.isShort);
      if (aShort !== bShort) return aShort ? 1 : -1;
      return (Number(b && b.pubMs) || 0) - (Number(a && a.pubMs) || 0);
    });
    return base;
  }

  _scheduleRemoteYoutubeSearch(rawQuery) {
    const q = String(rawQuery || '').trim();
    if (this._remoteSearchTimer) {
      window.clearTimeout(this._remoteSearchTimer);
      this._remoteSearchTimer = null;
    }
    if (!q || q.length < 2 || parseOnlineVideoPlatform(q) || parseMediaTimestampLink(q)) {
      this._remoteSearchQuery = '';
      this._remoteSearchItems = [];
      return;
    }
    if (this.hubTab !== 'all' && this.hubTab !== 'youtube' && this.hubTab !== 'algo') return;
    this._remoteSearchTimer = window.setTimeout(() => {
      this._remoteSearchTimer = null;
      this._runRemoteYoutubeSearch(q);
    }, 380);
  }

  async _runRemoteYoutubeSearch(query) {
    const q = String(query || '').trim();
    if (!q || this.searchQuery.trim() !== q) return;
    const local = this._getLocalSearchCount(q);
    if (local.nonShort >= 3 && local.total >= 8) return;
    try {
      const items = await this.plugin.searchYouTubeAnonymous(q, 12);
      if (this.searchQuery.trim() !== q) return;
      this._remoteSearchQuery = q;
      this._remoteSearchItems = Array.isArray(items) ? items : [];
      if (this.viewMode === 'hub') this._renderVideoGrid();
    } catch (_err) {
      // keep local results
    }
  }

  _getLocalSearchCount(query) {
    const items = filterAndSortFeedVideos(
      (this.plugin.rssBridge && this.plugin.rssBridge.items) || [],
      {
        platform: this.hubTab === 'youtube' ? 'youtube' : 'all',
        folder: this.selectedFolder,
        channelKey: this.selectedChannelKey,
        query,
        hideShorts: false,
        daysLimit: 0,
        sortBy: 'newest',
      },
      Date.now()
    );
    const total = items.length;
    const nonShort = items.filter((it) => it && !it.isShort).length;
    return { total, nonShort };
  }

  _renderVideoGrid(opts) {
    if (!this.videoGridEl || !this.loadMoreWrapEl) return;
    const keepScroll = !opts || opts.keepScroll !== false;
    const savedScroll = this.gridScrollEl ? this.gridScrollEl.scrollTop : 0;
    this._closeCardActionMenu();
    this.videoGridEl.empty();
    this.loadMoreWrapEl.empty();

    const isPlaylistTab = this.hubTab === 'playlists';
    const isAlgoTab = this.hubTab === 'algo';
    const isYtSmartActive =
      this.hubTab === 'youtube' &&
      this.ytSmartMode &&
      !this.selectedChannelKey &&
      this.selectedFolder === 'all' &&
      Boolean(this.plugin.smartFeedData && Array.isArray(this.plugin.smartFeedData.smart_feed) && this.plugin.smartFeedData.smart_feed.length > 0);
    const isAiCuratedView = isAlgoTab || isYtSmartActive;
    const isMixedPlatformTab = this.hubTab === 'all' || this.hubTab === 'playlists' || this.hubTab === 'recent';
    this._renderAiCategoryBar();
    const items = this._mergeRemoteSearchItems(this._getFilteredGridItems());

    if (this._feedChipElements) {
      for (const chipEl of this._feedChipElements) {
        const isShortsChip = String(chipEl.textContent || '').includes('Shorts');
        if (isPlaylistTab || this.hubTab === 'recent') {
          chipEl.style.display = 'none';
        } else if (isAiCuratedView) {
          chipEl.style.display = isShortsChip ? '' : 'none';
        } else {
          chipEl.style.display = '';
        }
      }
    }
    if (this.sortSelectEl) {
      this.sortSelectEl.style.display = isPlaylistTab || this.hubTab === 'recent' || isAiCuratedView ? 'none' : '';
    }
    if (this.clearRecentBtn) {
      this.clearRecentBtn.style.display = this.hubTab === 'recent' && items.length > 0 ? '' : 'none';
    }
    if (this.playAllPlaylistBtn) {
      this.playAllPlaylistBtn.style.display = isPlaylistTab && items.length > 0 ? '' : 'none';
    }

    if (this.activeScopeLabelEl) {
      if (isAlgoTab) {
        const sf = this.plugin.smartFeedData;
        const catObj =
          this.selectedAiCategoryId !== 'all' && sf && Array.isArray(sf.categories)
            ? sf.categories.find((c) => c && c.id === this.selectedAiCategoryId)
            : null;
        this.activeScopeLabelEl.setText(
          catObj
            ? `${catObj.emoji || '✨'} 고스트 알고리즘 · ${catObj.label} (${items.length})`
            : `✨ 유튜브 고스트 알고리즘 모드 (${items.length})`
        );
      } else if (isYtSmartActive) {
        const sf = this.plugin.smartFeedData;
        const catObj =
          this.selectedAiCategoryId !== 'all' && sf && Array.isArray(sf.categories)
            ? sf.categories.find((c) => c && c.id === this.selectedAiCategoryId)
            : null;
        this.activeScopeLabelEl.setText(
          catObj
            ? `${catObj.emoji || '✨'} 스페짱 추천 · ${catObj.label} (${items.length})`
            : `✨ 스페짱 YouTube 추천 (${items.length})`
        );
      } else if (isPlaylistTab) {
        const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId);
        this.activeScopeLabelEl.setText(`${pl ? pl.name : '플레이리스트'} (${items.length})`);
      } else if (this.selectedChannelKey) {
        const ch = this.plugin.rssBridge.channelByKey.get(this.selectedChannelKey);
        const cleanLabel = ch ? ch.title : '채널';
        this.activeScopeLabelEl.setText(`${cleanLabel} (${items.length})`);
      } else if (this.selectedFolder !== 'all') {
        this.activeScopeLabelEl.setText(`${formatSidebarFolderLabel(this.selectedFolder)} (${items.length})`);
      } else if (this.hubTab === 'recent') {
        this.activeScopeLabelEl.setText(`최근 시청 기록 (${items.length})`);
      } else {
        const tabLabel =
          this.hubTab === 'youtube' ? 'YouTube 구독' : '전체 구독 피드';
        this.activeScopeLabelEl.setText(`${tabLabel} (${items.length.toLocaleString()})`);
      }
    }

    if (items.length === 0) {
      const empty = this.videoGridEl.createDiv({ cls: 'ms-grid-empty' });
      empty.createDiv({
        text: isPlaylistTab
          ? '이 플레이리스트에 저장된 영상이 없습니다. 영상 카드의 ⋮ 메뉴 또는 시청 화면 [+ 저장] 버튼(P)으로 추가해보세요.'
          : '조건에 맞는 영상이 없습니다.',
      });
      if (!isPlaylistTab && this.selectedChannelKey) {
        const btn = empty.createEl('button', { cls: 'ms-btn is-active', text: '이 채널 실시간 RSS 불러오기' });
        btn.addEventListener('click', () => this._handleRefreshVisibleFeeds());
      }
      if (keepScroll && this.gridScrollEl) this.gridScrollEl.scrollTop = savedScroll;
      return;
    }

    const slice = items.slice(0, this.visibleLimit);
    const nowMs = Date.now();
    const selectedPl = isPlaylistTab
      ? (this.plugin.settings.playlists || []).find((p) => p.id === this.selectedPlaylistId)
      : null;

    // Trigger non-blocking real YouTube avatar hydration (patch in-place — zero grid wipe!)
    const missingYtIds = slice
      .filter((it) => it && it.platform === 'youtube' && it.channelId)
      .map((it) => it.channelId);
    if (missingYtIds.length > 0 && this.plugin.rssBridge && typeof this.plugin.rssBridge.prefetchYouTubeChannelMetadata === 'function') {
      this.plugin.rssBridge
        .prefetchYouTubeChannelMetadata(missingYtIds, () => {
          this._patchVisibleAvatarsAndNames();
        })
        .catch(() => {});
    }

    const miniYtSvg =
      '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" aria-hidden="true">' +
      '<rect x="2" y="5" width="20" height="14" rx="4" fill="#ff2b4a"/>' +
      '<path d="M10 9L15.5 12L10 15V9Z" fill="#ffffff"/></svg>';

    // Trigger non-blocking YouTube duration hydration (in-place badge patch — zero grid wipe!)
    const ytSliceForDur = slice.filter((it) => it && it.platform === 'youtube' && !it.isShort && it.videoId);
    if (
      ytSliceForDur.length > 0 &&
      this.plugin.rssBridge &&
      typeof this.plugin.rssBridge.prefetchYouTubeDurations === 'function'
    ) {
      this.plugin.rssBridge
        .prefetchYouTubeDurations(ytSliceForDur, () => {
          this._patchVisibleDurations();
        })
        .catch(() => {});
    }

    const durCache = (this.plugin.settings && this.plugin.settings.videoDurationCache) || {};
    const avatarCacheGlobal = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};

    let cardIdx = 0;
    for (const item of slice) {
      const loadMode = cardIdx < 16 ? 'eager' : 'lazy';
      cardIdx += 1;
      const platCls = item.platform === 'twitch' ? 'is-live-stream' : item.platform === 'youtube' ? 'is-youtube' : 'is-web';
      const chObj = item.channelKey ? this.plugin.rssBridge.channelByKey.get(item.channelKey) : null;
      const resolvedAvatarUrl =
        (chObj && chObj.avatarUrl) || (item.channelId && avatarCacheGlobal[item.channelId]) || '';

      const card = this.videoGridEl.createDiv({
        cls: `ms-video-card ${platCls} ${item.read ? 'is-read' : ''} ${item.isLive ? 'is-live' : ''} ${item.isOfflineLive ? 'is-offline' : ''}`,
      });
      if (item.id) card.dataset.msItemId = String(item.id);
      if (item.channelKey) card.dataset.msChannelKey = String(item.channelKey);

      const thumbWrap = card.createDiv({
        cls: `ms-card-thumb ${item.isShort ? 'is-short-thumb' : ''}`,
      });
      if (item.platform === 'youtube' && !item.isShort && item.videoId) {
        thumbWrap.dataset.msYtVid = item.videoId;
      }

      if (item.thumbnail) {
        if (item.isShort) {
          const bgImg = thumbWrap.createEl('img', {
            cls: 'ms-short-bg',
            attr: { src: item.thumbnail, alt: '', loading: loadMode, decoding: 'async', 'aria-hidden': 'true' },
          });
          const fgImg = thumbWrap.createEl('img', {
            cls: 'ms-short-fg',
            attr: { src: item.thumbnail, alt: item.title, loading: loadMode, decoding: 'async' },
          });
          const fallbackShort = () => {
            if (item.platform === 'youtube' && item.videoId && !fgImg.dataset.fallback) {
              fgImg.dataset.fallback = '1';
              const fb = `https://i.ytimg.com/vi/${item.videoId}/mqdefault.jpg`;
              fgImg.src = fb;
              bgImg.src = fb;
              fgImg.addClass('is-landscape-fallback');
            } else {
              fgImg.style.display = 'none';
              bgImg.style.display = 'none';
              this._renderThumbFallback(thumbWrap, {
                avatarUrl: resolvedAvatarUrl,
                channelTitle: item.channelTitle,
                channelId: item.channelId,
                platform: item.platform,
                adult: item.adult,
              });
            }
          };
          fgImg.addEventListener('error', fallbackShort);
          fgImg.addEventListener('load', () => {
            if (fgImg.naturalWidth <= 120) fallbackShort();
          });
        } else {
          const img = thumbWrap.createEl('img', {
            attr: { src: item.thumbnail, alt: item.title, loading: loadMode, decoding: 'async' },
          });
          const fallbackNormal = () => {
            if (item.platform === 'youtube' && item.videoId && !img.dataset.fallback) {
              img.dataset.fallback = '1';
              img.src = `https://i.ytimg.com/vi/${item.videoId}/mqdefault.jpg`;
            } else {
              img.style.display = 'none';
              this._renderThumbFallback(thumbWrap, {
                avatarUrl: resolvedAvatarUrl,
                channelTitle: item.channelTitle,
                channelId: item.channelId,
                platform: item.platform,
                adult: item.adult,
              });
            }
          };
          img.addEventListener('error', fallbackNormal);
          img.addEventListener('load', () => {
            if (item.platform === 'youtube' && img.naturalWidth <= 120) fallbackNormal();
          });
        }
      } else {
        this._renderThumbFallback(thumbWrap, {
          avatarUrl: resolvedAvatarUrl,
          channelTitle: item.channelTitle,
          channelId: item.channelId,
          platform: item.platform,
          adult: item.adult,
        });
      }

      // Subtle cinema bottom vignette for crisp badge readability
      thumbWrap.createDiv({ cls: 'ms-thumb-scrim', attr: { 'aria-hidden': 'true' } });

      // ONLY show top-left badge when genuinely LIVE, OFFLINE-LIVE, SHORTS, or Ghost AI New/Emerging discovery
      if (item.isLive || item.isOfflineLive || item.isShort) {
        const pBadge = thumbWrap.createSpan({
          cls: `ms-thumb-badge ${item.isLive ? 'is-live' : item.isOfflineLive ? 'is-offline' : 'is-short'}`,
        });
        if (item.isLive) pBadge.createSpan({ cls: 'ms-thumb-badge-dot' });
        pBadge.createSpan({
          text: item.isLive
            ? item.viewerCount > 0
              ? `LIVE ${formatCompactCount(item.viewerCount)}`
              : 'LIVE'
            : item.isOfflineLive
              ? '방송 종료'
              : 'SHORTS',
        });
        pBadge.setAttribute('aria-hidden', 'true');
      } else if (isAiCuratedView && (item.isNewChannel || item.isEmergingTaste)) {
        const aiBadge = thumbWrap.createSpan({
          cls: `ms-thumb-badge ${item.isEmergingTaste ? 'is-ai-hot' : 'is-ai-new'}`,
          text: item.isNewChannel ? (item.isEmergingTaste ? '🔥 NEW 발굴' : '✨ NEW 채널') : '🔥 급상승 취향',
        });
        aiBadge.setAttribute('aria-hidden', 'true');
      }

      // Restrained Hover Quick-Action Overlay Pills (top-right — plus × remove button on Recent/AI tabs)
      const overlayActs = thumbWrap.createDiv({ cls: 'ms-thumb-hover-actions' });

      if (isAiCuratedView && item.videoId) {
        const likeBtn = overlayActs.createEl('button', { cls: 'ms-thumb-act-btn' });
        obsidian.setIcon(likeBtn, 'thumbs-up');
        likeBtn.setAttribute('title', '이런 영상 더 추천 (100% 로컬 스페짱 학습 · Google 무전송)');
        likeBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          this.plugin.recordGhostFeedback(item, 'like');
          new obsidian.Notice(`👍 '${item.aiCategoryLabel || item.channelTitle}' 취향 가중치 반영 (로컬 전용)`);
        });

        const dismissBtn = overlayActs.createEl('button', { cls: 'ms-thumb-act-btn is-danger' });
        obsidian.setIcon(dismissBtn, 'x');
        dismissBtn.setAttribute('title', '관심 없음 (100% 로컬 숨김 · Google 무전송)');
        dismissBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          this.plugin.recordGhostFeedback(item, 'dismiss');
          this._renderVideoGrid();
        });
      }

      if (this.hubTab === 'recent') {
        const rmRecentBtn = overlayActs.createEl('button', { cls: 'ms-thumb-act-btn is-danger' });
        obsidian.setIcon(rmRecentBtn, 'x');
        rmRecentBtn.setAttribute('title', '시청 기록에서 삭제');
        rmRecentBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          this.plugin.removeRecentMediaItem(item._recentRawUrl || item.url);
          this._renderVideoGrid();
        });
      }

      const savePlBtn = overlayActs.createEl('button', { cls: 'ms-thumb-act-btn' });
      obsidian.setIcon(savePlBtn, 'list-plus');
      savePlBtn.setAttribute('title', '플레이리스트에 저장');
      savePlBtn.addEventListener('click', (evt) => {
        evt.stopPropagation();
        new PlaylistPickerModal(this.app, this.plugin, item, () => {
          if (this.hubTab === 'playlists') {
            this._renderSidebarChannels();
            this._renderVideoGrid();
          }
        }).open();
      });

      const noteBtn = overlayActs.createEl('button', { cls: 'ms-thumb-act-btn' });
      obsidian.setIcon(noteBtn, 'file-plus-2');
      noteBtn.setAttribute('title', '노트 생성 + 재생');
      noteBtn.addEventListener('click', async (evt) => {
        evt.stopPropagation();
        if (!isPlaylistTab) await this.plugin.rssBridge.markItemState(item, { read: true });
        await this.plugin.createMediaNoteAndPlay(item.url);
      });

      const resolvedDur =
        item.durationSec > 0 ? item.durationSec : item.platform === 'youtube' && item.videoId ? durCache[item.videoId] || 0 : 0;
      if (resolvedDur > 0 && !item.isLive && !item.isShort) {
        thumbWrap.createSpan({
          cls: 'ms-thumb-dur',
          text: formatSecondsToTimestamp(resolvedDur),
        });
      }

      // Clean single 3px flush bottom progress bar (NO green time-resume capsule clutter!)
      const saveKey = item.platform === 'youtube' ? `yt:${item.videoId}` : '';
      const savedSec = saveKey ? this.plugin.settings.savedPositions[saveKey] || 0 : 0;
      if (savedSec >= 3) {
        const progBar = thumbWrap.createDiv({ cls: 'ms-thumb-prog' });
        const pct = resolvedDur > 0 ? Math.min(100, Math.round((savedSec / resolvedDur) * 100)) : 35;
        progBar.createDiv({ cls: `ms-thumb-prog-fill ${platCls}` }).style.width = `${pct}%`;
      }

      // Commercial 3-Slot Card Footer: 34px Circular Avatar + Title/Meta + ⋮ Kebab Menu
      const body = card.createDiv({ cls: 'ms-card-body' });

      const avatarEl = this._createChannelAvatarEl(body, {
        title: item.channelTitle,
        platform: item.platform,
        channelId: item.channelId,
        avatarUrl: resolvedAvatarUrl,
        isLive: item.isLive,
        size: 'md',
      });
      avatarEl.addClass('ms-card-avatar');
      avatarEl.setAttribute('title', `${item.channelTitle} 채널 보기 (Ctrl+클릭: 새 탭)`);
      this._bindNewTabClick(
        avatarEl,
        (evt) => {
          evt.stopPropagation();
          if (item.channelKey) {
            this._syncCurrentNavSnapshot();
            this.selectedChannelKey = item.channelKey;
            this.selectedFolder = 'all';
            this.visibleLimit = PAGE_SIZE;
            this._lastHubScrollTop = 0;
            this._renderSidebarChannels();
            this._renderVideoGrid();
            if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
            this._pushNavSnapshot();
          }
        },
        () => {
          if (item.channelKey) {
            this.plugin.openHubInNewTab({
              hubTab: this.hubTab || 'all',
              selectedFolder: 'all',
              selectedChannelKey: item.channelKey,
            });
          }
        }
      );

      const infoCol = body.createDiv({ cls: 'ms-card-info' });
      const titleEl = infoCol.createDiv({ cls: 'ms-card-title', text: item.title });
      titleEl.setAttribute('title', item.title);

      const metaCol = infoCol.createDiv({ cls: 'ms-card-meta-col' });
      const chRow = metaCol.createDiv({ cls: 'ms-card-channel-row' });
      if (isMixedPlatformTab && item.platform === 'youtube') {
        const miniPlat = chRow.createSpan({ cls: `ms-meta-plat-ico ${platCls}` });
        miniPlat.innerHTML = miniYtSvg;
      }
      const displayChTitle = item.channelTitle;
      const chSpan = chRow.createSpan({ cls: 'ms-card-channel', text: displayChTitle || item.channelTitle });
      chSpan.setAttribute('title', `${displayChTitle || item.channelTitle} (Ctrl+클릭: 새 탭)`);
      this._bindNewTabClick(
        chSpan,
        (evt) => {
          evt.stopPropagation();
          if (item.channelKey) {
            this._syncCurrentNavSnapshot();
            this.selectedChannelKey = item.channelKey;
            this.selectedFolder = 'all';
            this.visibleLimit = PAGE_SIZE;
            this._lastHubScrollTop = 0;
            this._renderSidebarChannels();
            this._renderVideoGrid();
            if (this.gridScrollEl) this.gridScrollEl.scrollTop = 0;
            this._pushNavSnapshot();
          }
        },
        () => {
          if (item.channelKey) {
            this.plugin.openHubInNewTab({
              hubTab: this.hubTab || 'all',
              selectedFolder: 'all',
              selectedChannelKey: item.channelKey,
            });
          }
        }
      );

      const subMetaRow = metaCol.createDiv({ cls: 'ms-card-meta' });
      let dateStr = '';
      if (item.isLive) {
        dateStr = '생방송 중';
      } else if (item.isOfflineLive) {
        dateStr = '종료된 방송';
      } else if (item.origin === 'ghost_discovery') {
        const vc = Number(item.viewCount) || 0;
        const viewTxt =
          vc >= 10000
            ? `조회수 ${(vc / 10000).toFixed(vc >= 100000 ? 0 : 1)}만회`
            : vc >= 1000
              ? `조회수 ${(vc / 1000).toFixed(1)}천회`
              : vc > 0
                ? `조회수 ${vc}회`
                : '고스트 발굴';
        const relTxt = item.pubMs > 0 ? formatRelativeDateKo(item.pubMs, nowMs) : '';
        dateStr = relTxt ? `${viewTxt} · ${relTxt}` : viewTxt;
      } else {
        dateStr = formatRelativeDateKo(item.pubMs, nowMs);
      }
      if (dateStr) {
        subMetaRow.createSpan({ cls: `ms-card-date ${item.isLive ? 'is-live' : ''}`, text: dateStr });
      }
      if (item.read && !isPlaylistTab && this.hubTab !== 'recent') {
        if (dateStr) subMetaRow.createSpan({ cls: 'ms-meta-sep', text: '·' });
        subMetaRow.createSpan({ cls: 'ms-card-watched-muted', text: '시청함' });
      }
      if (isAiCuratedView && item.aiReason) {
        const aiSubRow = metaCol.createDiv({ cls: 'ms-card-ai-reason' });
        aiSubRow.createSpan({
          cls: 'ms-card-ai-cat-tag',
          text: `${item.aiCategoryEmoji || '✨'} ${item.aiCategoryLabel || 'AI'}`,
        });
        aiSubRow.createSpan({ cls: 'ms-card-ai-reason-txt', text: item.aiReason });
      }

      // Video Card ⋮ More Action Button (opens dark popover menu)
      const moreBtn = body.createEl('button', { cls: 'ms-card-more-btn' });
      obsidian.setIcon(moreBtn, 'more-vertical');
      moreBtn.setAttribute('title', '더보기 옵션');
      moreBtn.addEventListener('click', (evt) => {
        evt.stopPropagation();
        this._openCardActionMenu(moreBtn, item, isPlaylistTab, selectedPl);
      });

      this._bindNewTabClick(
        card,
        async () => {
          if (isPlaylistTab && selectedPl) {
            await this.playPlaylistItem(selectedPl, item);
          } else {
            this.activePlaylistId = null;
            await this.playFeedItem(item);
          }
        },
        async () => {
          if (isPlaylistTab && selectedPl) {
            await this.plugin.openPlaylistItemInNewTab(selectedPl, item);
          } else {
            await this.plugin.openFeedItemInNewTab(item);
          }
        }
      );
    }

    if (items.length > this.visibleLimit) {
      const remain = items.length - this.visibleLimit;
      const moreBtn = this.loadMoreWrapEl.createEl('button', {
        cls: 'ms-btn',
        text: `더 보기 (${Math.min(PAGE_SIZE, remain)}개 더 불러오기 · 남은 영상 ${remain.toLocaleString()}개)`,
      });
      moreBtn.addEventListener('click', () => {
        this.visibleLimit += PAGE_SIZE;
        this._renderVideoGrid({ keepScroll: true });
      });
    }
    if (keepScroll && this.gridScrollEl) this.gridScrollEl.scrollTop = savedScroll;
    else if (this.gridScrollEl && opts && opts.scrollTop === 0) this.gridScrollEl.scrollTop = 0;
  }

  async playFeedItem(item) {
    if (!item || !item.url) return;
    this.currentFeedItem = item;
    await this.plugin.rssBridge.markItemState(item, { read: true });
    const platform = parseOnlineVideoPlatform(item.url);
    if (!platform) return;
    platform.title = item.title || platform.title;
    platform.channelTitle = item.channelTitle || '';
    platform.channelId = item.channelId || platform.channelId || '';
    platform.thumbnail = item.thumbnail || '';
    this.plugin.appendLocalWatchEvent(platform, item).catch(() => {});
    if (item.origin === 'ghost_discovery' || item.aiCategoryId) {
      this.plugin.recordGhostFeedback(item, 'watch');
    }
    await this.loadMedia(platform, -1, true);
    this._renderSidebarChannels();
  }

  async playPlaylistItem(playlist, item) {
    if (!playlist || !item || !item.url) return;
    this.activePlaylistId = playlist.id;
    const platform = parseOnlineVideoPlatform(item.url);
    if (!platform) return;
    platform.title = item.title || platform.title;
    platform.channelTitle = item.channelTitle || '';
    platform.channelId = item.channelId || platform.channelId || '';
    platform.thumbnail = item.thumbnail || '';
    await this.loadMedia(platform, -1, true);
  }

  _onMediaEnded() {
    if (!this.activePlaylistId || !this.mediaSource) return;
    const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.activePlaylistId);
    if (!pl || !Array.isArray(pl.items) || pl.items.length === 0) return;
    const curNorm = normalizePlaylistMediaEntry(this.mediaSource);
    const curIdx = pl.items.findIndex((x) => x && curNorm && (x.id === curNorm.id || x.url === curNorm.url));
    if (curIdx >= 0 && curIdx + 1 < pl.items.length) {
      this.playPlaylistItem(pl, pl.items[curIdx + 1]);
    }
  }

  _renderUpNextList() {
    if (!this.upNextWrapEl) return;
    this.upNextWrapEl.empty();

    // Mode A: Active Playlist Queue
    if (this.activePlaylistId && this.mediaSource) {
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.activePlaylistId);
      const curNorm = normalizePlaylistMediaEntry(this.mediaSource);
      const curIdx =
        pl && Array.isArray(pl.items) && curNorm
          ? pl.items.findIndex((x) => x && (x.id === curNorm.id || x.url === curNorm.url))
          : -1;
      if (pl && curIdx >= 0) {
        const header = this.upNextWrapEl.createDiv({ cls: 'ms-upnext-head' });
        header.createSpan({
          cls: 'ms-upnext-head-label',
          text: `플레이리스트: ${pl.name} (${curIdx + 1} / ${pl.items.length})`,
        });
        const exitPlBtn = header.createEl('button', { cls: 'ms-btn ms-card-mini-btn', text: '해제' });
        exitPlBtn.addEventListener('click', () => {
          this.activePlaylistId = null;
          this._renderUpNextList();
        });

        const listEl = this.upNextWrapEl.createDiv({ cls: 'ms-upnext-list' });
        let activeRowEl = null;
        pl.items.forEach((pItem, idx) => {
          const isNow = idx === curIdx;
          const row = listEl.createDiv({ cls: `ms-upnext-row ${isNow ? 'is-playing-now' : ''}` });
          if (isNow) activeRowEl = row;
          const thumb = row.createDiv({ cls: 'ms-upnext-thumb' });
          if (pItem.thumbnail) {
            thumb.createEl('img', { attr: { src: pItem.thumbnail, alt: '', loading: 'lazy' } });
          }
          if (isNow) {
            thumb.createSpan({ cls: 'ms-thumb-badge is-live', text: '▶ 재생중' });
          }
          const info = row.createDiv({ cls: 'ms-upnext-info' });
          info.createDiv({ cls: 'ms-upnext-title', text: pItem.title });
          info.createDiv({ cls: 'ms-upnext-meta', text: pItem.channelTitle || pItem.platform });
          this._bindNewTabClick(
            row,
            () => this.playPlaylistItem(pl, pItem),
            () => this.plugin.openPlaylistItemInNewTab(pl, pItem)
          );
        });
        if (
          activeRowEl &&
          typeof activeRowEl.scrollIntoView === 'function' &&
          typeof window !== 'undefined' &&
          typeof window.requestAnimationFrame === 'function'
        ) {
          window.requestAnimationFrame(() => activeRowEl.scrollIntoView({ block: 'nearest' }));
        }
        return;
      }
    }

    // Mode B: Synced Channel / Platform Up-Next List (with streamer avatar + current video highlight + ⋮ menu)
    const header = this.upNextWrapEl.createDiv({ cls: 'ms-upnext-head' });
    const chKey = this.currentFeedItem && this.currentFeedItem.channelKey;
    const chObj = this._resolveActiveChannelObject();
    const rawChTitle =
      (this.currentFeedItem && this.currentFeedItem.channelTitle) ||
      (this.mediaSource && this.mediaSource.channelTitle) ||
      (chObj && chObj.title) ||
      '';
    const cleanHeadCh = rawChTitle.trim();
    const avatarCache = (this.plugin.settings && this.plugin.settings.channelAvatarCache) || {};
    const headAvUrl =
      (chObj && chObj.avatarUrl) ||
      (this.mediaSource && this.mediaSource.channelId && avatarCache[this.mediaSource.channelId]) ||
      '';
    if (chKey && cleanHeadCh) {
      this._createChannelAvatarEl(header, {
        title: cleanHeadCh,
        platform: chObj ? chObj.platform : 'youtube',
        avatarUrl: headAvUrl,
        isLive: Boolean(chObj && chObj.isLive),
        size: 'sm',
      });
    }
    const label = chKey && cleanHeadCh ? `${cleanHeadCh} · 관련 영상` : '구독 피드 최신 영상';
    header.createSpan({ cls: 'ms-upnext-head-label', text: label });

    const curIdentity = computeMediaIdentityKey(this.mediaSource);
    const allFiltered = filterAndSortFeedVideos(
      this.plugin.rssBridge.items,
      {
        channelKey: chKey || null,
        platform: !chKey && this.mediaSource && this.mediaSource.kind === 'youtube' ? 'youtube' : 'all',
        hideShorts: this.hideShorts,
      },
      Date.now()
    );

    const isItemCurrent = (it) => {
      if (!this.mediaSource || !it) return false;
      if (it.url && it.url === this.mediaSource.url) return true;
      const parsedIt = parseOnlineVideoPlatform(it.url);
      return Boolean(parsedIt && curIdentity && computeMediaIdentityKey(parsedIt) === curIdentity);
    };

    const currentMatch = allFiltered.find(isItemCurrent) || null;
    const others = allFiltered.filter((it) => !isItemCurrent(it)).slice(0, 18);
    this._lastUpNextCandidates = others;
    const candidates = currentMatch ? [currentMatch, ...others] : others;

    const listEl = this.upNextWrapEl.createDiv({ cls: 'ms-upnext-list' });
    if (candidates.length === 0) {
      listEl.createDiv({ cls: 'ms-empty-note', text: '표시할 추천/다음 영상이 없습니다.' });
      return;
    }

    const nowMs = Date.now();
    for (const item of candidates) {
      const isNow = isItemCurrent(item);
      const row = listEl.createDiv({
        cls: `ms-upnext-row ${isNow ? 'is-playing-now' : ''} ${item.read && !isNow ? 'is-read' : ''}`,
      });
      const thumb = row.createDiv({ cls: 'ms-upnext-thumb' });
      const rowCh = item.channelKey ? this.plugin.rssBridge.channelByKey.get(item.channelKey) : null;
      const rowAvUrl = (rowCh && rowCh.avatarUrl) || (item.channelId && avatarCache[item.channelId]) || headAvUrl || '';
      if (item.thumbnail) {
        const tImg = thumb.createEl('img', { attr: { src: item.thumbnail, alt: '', loading: 'lazy' } });
        tImg.addEventListener('error', () => {
          if (item.platform === 'youtube' && item.videoId && !tImg.dataset.fallback) {
            tImg.dataset.fallback = '1';
            tImg.src = `https://i.ytimg.com/vi/${item.videoId}/mqdefault.jpg`;
          } else {
            tImg.style.display = 'none';
            this._renderThumbFallback(thumb, {
              avatarUrl: rowAvUrl,
              channelTitle: item.channelTitle,
              channelId: item.channelId,
              platform: item.platform,
              adult: item.adult,
              compact: true,
            });
          }
        });
      } else {
        this._renderThumbFallback(thumb, {
          avatarUrl: rowAvUrl,
          channelTitle: item.channelTitle,
          channelId: item.channelId,
          platform: item.platform,
          adult: item.adult,
          compact: true,
        });
      }
      if (isNow) {
        thumb.createSpan({ cls: 'ms-thumb-badge is-playing-badge', text: '▶ 재생 중' });
      } else if (item.isLive) {
        thumb.createSpan({ cls: 'ms-thumb-badge is-live', text: 'LIVE' });
      } else if (item.durationSec > 0) {
        thumb.createSpan({ cls: 'ms-thumb-dur', text: formatSecondsToTimestamp(item.durationSec) });
      }
      const info = row.createDiv({ cls: 'ms-upnext-info' });
      info.createDiv({ cls: 'ms-upnext-title', text: item.title });
      const cleanCh = item.channelTitle;
      info.createDiv({
        cls: 'ms-upnext-meta',
        text: isNow
          ? `${cleanCh || item.channelTitle} · 현재 재생 중`
          : `${cleanCh || item.channelTitle} · ${item.isLive ? '생방송' : formatRelativeDateKo(item.pubMs, nowMs)}`,
      });
      const rowMoreBtn = row.createEl('button', { cls: 'ms-card-more-btn ms-upnext-more-btn' });
      obsidian.setIcon(rowMoreBtn, 'more-vertical');
      rowMoreBtn.setAttribute('title', '옵션');
      rowMoreBtn.addEventListener('click', (evt) => {
        evt.stopPropagation();
        this._openCardActionMenu(rowMoreBtn, item, false, null);
      });
      this._bindNewTabClick(
        row,
        () => {
          if (isNow) return;
          this.activePlaylistId = null;
          this.playFeedItem(item);
        },
        () => {
          this.plugin.openFeedItemInNewTab(item);
        }
      );
    }
  }

  async _handleRefreshVisibleFeeds() {
    if (this._isRefreshing) return;
    this._isRefreshing = true;
    try {
      if (this.selectedChannelKey) {
        const ch = this.plugin.rssBridge.channelByKey.get(this.selectedChannelKey);
        if (ch) {
          this.setStatusText(`${ch.title} 실시간 RSS 새로고침 중...`);
          const n = await this.plugin.rssBridge.refreshSingleChannelLive(ch, { quiet: true, preserveLiveOnError: true });
          this.setStatusText(`${ch.title} 갱신 완료 (${n}건)`);
          new obsidian.Notice(`${ch.title} 피드 새로고침 완료`);
        }
      } else {
        const targets = this.plugin.rssBridge.channels.filter((c) => {
          if (this.hubTab === 'youtube' && c.platform !== 'youtube') return false;
          if (this.selectedFolder !== 'all' && c.folder !== this.selectedFolder) return false;
          return true;
        });
        const cap = Math.min(25, targets.length);
        this.setStatusText(`실시간 RSS 새로고침 중 (0/${cap})...`);
        const updated = await this.plugin.rssBridge.refreshChannelsBatch(targets, cap, (done, total) => {
          this.setStatusText(`실시간 RSS 새로고침 중 (${done}/${total})...`);
        });
        this.setStatusText(`피드 ${cap}개 채널 갱신 완료 (${updated}개 항목 동기화)`);
        new obsidian.Notice(`RSS 피드 ${cap}개 채널 새로고침 완료`);
      }
      this._patchSidebarLiveIndicators();
      this._patchVisibleFeedCards();
      this._offerPendingNewFeedItems();
    } finally {
      this._isRefreshing = false;
    }
  }

  // === Player Stage & Media Mounting (YouTube · HLS · MP4/Web · Embed) ===
  _destroyActiveLiveEngine() {
    this._flashHudFn = null;
    if (this._hudHideTimer) {
      window.clearTimeout(this._hudHideTimer);
      this._hudHideTimer = null;
    }
    if (this._liveEngine) {
      this._liveEngine.destroy();
      this._liveEngine = null;
    }
    if (this._vodHlsEngine) {
      this._vodHlsEngine.destroy();
      this._vodHlsEngine = null;
    }
    if (this.mediaEl && this.mediaEl.tagName === 'VIDEO') {
      try {
        this.mediaEl.pause();
        this.mediaEl.removeAttribute('src');
        this.mediaEl.load();
      } catch (_err) {
        // ignore
      }
    }
  }

  _renderEmptyStage() {
    this.stageEl.empty();
    const empty = this.stageEl.createDiv({ cls: 'ms-empty-stage' });
    empty.createDiv({
      text: '피드 홈에서 구독 영상을 선택하거나 상단에 YouTube / Twitch / Vimeo / HLS / 영상 URL을 입력하세요.',
    });
    const btn = empty.createEl('button', { cls: 'mod-cta', text: '구독 피드 홈 보기' });
    btn.addEventListener('click', () => this.navigateToHub());
  }

  _bindStageDragDrop() {
    if (!this.stageEl) return;
    this.stageEl.addEventListener('dragover', (evt) => {
      evt.preventDefault();
      this.stageEl.addClass('is-dragover');
    });
    this.stageEl.addEventListener('dragleave', () => {
      this.stageEl.removeClass('is-dragover');
    });
    this.stageEl.addEventListener('drop', async (evt) => {
      evt.preventDefault();
      this.stageEl.removeClass('is-dragover');
      const rawText =
        (evt.dataTransfer && (evt.dataTransfer.getData('text/uri-list') || evt.dataTransfer.getData('text/plain'))) ||
        '';
      const cleaned = rawText.trim().split('\n')[0].trim();
      if (cleaned) {
        const tsParsed = parseMediaTimestampLink(cleaned);
        if (tsParsed) {
          await this.plugin.openMediaFromRaw(tsParsed.rawUrl || cleaned, tsParsed.seconds, tsParsed.endSeconds);
        } else {
          await this.plugin.openMediaFromRaw(cleaned, -1);
        }
      }
    });
  }

  openCurrentExternally() {
    if (!this.mediaSource) return;
    const t = Math.floor(this.currentTime || 0);
    if (this.mediaSource.kind === 'youtube' && this.mediaSource.videoId) {
      window.open(`https://youtu.be/${this.mediaSource.videoId}?t=${t}`, '_blank');
    } else if (this.mediaSource.url) {
      window.open(this.mediaSource.url, '_blank');
    }
  }

  _syncCurrentChannelContext(source) {
    const resolved = resolveMediaChannelContext(source, this.currentFeedItem, this.plugin.rssBridge);
    this.currentFeedItem = resolved.feedItem;
    if (resolved.channel && !source.channelTitle) {
      source.channelTitle = resolved.channel.title;
    }
    if (this.activePlaylistId) {
      const pl = (this.plugin.settings.playlists || []).find((p) => p.id === this.activePlaylistId);
      if (!pl || !isVideoInPlaylist(pl, source)) {
        this.activePlaylistId = null;
      }
    }
  }

  async loadMedia(source, startSeconds, autoPlay, endSeconds) {
    // Capture current hub scroll or previous video position BEFORE transitioning!
    this._syncCurrentNavSnapshot();
    this._saveCurrentPosition(true);
    this._destroyActiveLiveEngine();

    this.mediaSource = Object.assign({}, source);
    this._syncCurrentChannelContext(this.mediaSource);

    this.mediaEl = null;
    this.ytIframe = null;
    this.embedIframe = null;
    this.ytHandshakeReady = false;
    this._ytUseNoCookie = Boolean(this.plugin.settings.preferNoCookieYoutube);
    this._ytFallbackTried = false;
    this._ytSpeedNoticeShown = false;
    this._ytPendingOps = null;
    this._lastYtState = -1;
    this._stageOverlayEl = null;
    this._streamTracks = [];
    this.currentTime = 0;
    this.duration = 0;
    this.isPlaying = false;

    if (!this.stageEl) this.renderRootShell();
    this._closeCardActionMenu();
    this.showWatchMode(true);

    const isLive = this.mediaSource.kind === 'hls';
    this.mediaSource._isOffline = false;
    this._renderWatchMetaInfo();
    if (this.liveSyncBtn) this.liveSyncBtn.style.display = isLive ? '' : 'none';
    if (this.qualitySelectEl) this.qualitySelectEl.style.display = 'none';
    this.stageEl.empty();
    this.stageEl.addClass('is-video');

    const key = this._getMediaKey();
    const savedPos = !isLive && this.plugin.settings.rememberPosition ? this.plugin.settings.savedPositions[key] : 0;
    const initialSeek = isLive
      ? 0
      : Number.isFinite(startSeconds) && startSeconds >= 0
        ? startSeconds
        : computeResumeSeconds(savedPos, 0, this.plugin.settings.nearEndResetSeconds);

    // Push destination onto Navigation History Stack
    this._pushNavSnapshot();

    if (this.mediaSource.kind === 'youtube' && this.mediaSource.videoId) {
      this._mountYouTubeIframe(this.mediaSource.videoId, initialSeek, autoPlay !== false, endSeconds);
    } else if (this.mediaSource.kind === 'hls' && this.mediaSource.url) {
      this._mountHlsStream(this.mediaSource.url, initialSeek, autoPlay !== false);
    } else if (this.mediaSource.kind === 'url') {
      this._mountNativeVideo(this.mediaSource.url, initialSeek, autoPlay !== false, savedPos, startSeconds);
    } else {
      this._mountGenericIframe(
        buildPlatformEmbedUrl(this.mediaSource, initialSeek, autoPlay !== false, this._ytUseNoCookie, endSeconds),
        initialSeek
      );
    }

    this.plugin.rememberRecentMedia(this.mediaSource);
    this._renderUpNextList();
    if (typeof this.leaf.updateHeader === 'function') this.leaf.updateHeader();
  }

  _attachStagePosterAndLoader(videoEl, posterUrl, labelText) {
    if (posterUrl && videoEl) {
      videoEl.poster = posterUrl;
    }
    const existing = this.stageEl && this.stageEl.querySelector('.ms-stage-loading');
    if (existing) existing.remove();
    if (!this.stageEl) return;

    const loader = this.stageEl.createDiv({ cls: 'ms-stage-loading' });
    if (posterUrl) {
      loader.createEl('img', { cls: 'ms-stage-loading-bg', attr: { src: posterUrl, alt: '' } });
    }
    const inner = loader.createDiv({ cls: 'ms-stage-loading-inner' });
    inner.createDiv({ cls: 'ms-spinner' });
    inner.createDiv({ cls: 'ms-stage-loading-text', text: labelText || '스트림 준비 중...' });

    const hide = () => {
      if (loader && loader.parentNode) loader.remove();
    };
    if (videoEl) {
      videoEl.addEventListener('loadeddata', hide, { once: true });
      videoEl.addEventListener('playing', hide, { once: true });
      videoEl.addEventListener('canplay', hide, { once: true });
      videoEl.addEventListener('error', hide, { once: true });
    }
    window.setTimeout(() => {
      if (videoEl && videoEl.readyState >= 2) hide();
    }, 1500);
  }

  _attachPlayerHud(videoEl, isLive) {
    if (!videoEl || !this.stageEl) return;
    if (this._hudHideTimer) {
      window.clearTimeout(this._hudHideTimer);
      this._hudHideTimer = null;
    }
    const oldHud = this.stageEl.querySelector('.ms-player-hud');
    if (oldHud) oldHud.remove();

    videoEl.controls = false;
    videoEl.addEventListener('click', () => {
      if (this.contentEl && typeof this.contentEl.focus === 'function') {
        try {
          this.contentEl.focus({ preventScroll: true });
        } catch (_err) {
          // ignore
        }
      }
      this.togglePlayPause();
    });
    videoEl.addEventListener('dblclick', () => this.toggleFullscreen());

    const hud = this.stageEl.createDiv({ cls: 'ms-player-hud' });
    const stage = this.stageEl;

    const showHud = (pinOpen) => {
      stage.addClass('is-hud-visible');
      if (this._hudHideTimer) {
        window.clearTimeout(this._hudHideTimer);
        this._hudHideTimer = null;
      }
      if (!pinOpen && !videoEl.paused) {
        this._hudHideTimer = window.setTimeout(() => {
          if (videoEl && !videoEl.paused) stage.removeClass('is-hud-visible');
        }, 2600);
      }
    };
    this._flashHudFn = () => showHud(false);

    stage.onmousemove = () => showHud(false);
    stage.onmouseenter = () => showHud(false);
    stage.onmouseleave = () => {
      if (!videoEl.paused) stage.removeClass('is-hud-visible');
    };
    showHud(false);

    // Seek timeline bar (draggable for VOD/native; live edge indicator for live)
    let fillEl = null;
    let bufEl = null;
    let knobEl = null;
    if (!isLive) {
      const trackWrap = hud.createDiv({ cls: 'ms-hud-scrub-hit' });
      const track = trackWrap.createDiv({ cls: 'ms-hud-track' });
      bufEl = track.createDiv({ cls: 'ms-hud-buffered' });
      fillEl = track.createDiv({ cls: 'ms-hud-filled' });
      knobEl = fillEl.createSpan({ cls: 'ms-hud-knob' });

      const seekAtClientX = (clientX) => {
        const dur = Number(videoEl.duration) || this.duration || 0;
        if (dur <= 0) return;
        const rect = track.getBoundingClientRect();
        if (rect.width <= 0) return;
        const pct = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
        videoEl.currentTime = pct * dur;
        this.currentTime = videoEl.currentTime;
        syncHud();
      };

      let dragging = false;
      trackWrap.addEventListener('pointerdown', (evt) => {
        evt.stopPropagation();
        dragging = true;
        if (typeof trackWrap.setPointerCapture === 'function') {
          try {
            trackWrap.setPointerCapture(evt.pointerId);
          } catch (_err) {
            // ignore
          }
        }
        seekAtClientX(evt.clientX);
        showHud(true);
      });
      trackWrap.addEventListener('pointermove', (evt) => {
        if (!dragging) return;
        evt.stopPropagation();
        seekAtClientX(evt.clientX);
      });
      const stopDrag = () => {
        if (!dragging) return;
        dragging = false;
        showHud(false);
      };
      trackWrap.addEventListener('pointerup', stopDrag);
      trackWrap.addEventListener('pointercancel', stopDrag);
    }

    const barRow = hud.createDiv({ cls: 'ms-hud-row' });
    const leftGrp = barRow.createDiv({ cls: 'ms-hud-group' });

    const playBtn = leftGrp.createEl('button', { cls: 'ms-hud-btn' });
    obsidian.setIcon(playBtn, videoEl.paused ? 'play' : 'pause');
    playBtn.setAttribute('title', '재생 / 일시정지 (Space)');
    playBtn.addEventListener('click', (evt) => {
      evt.stopPropagation();
      playBtn.blur();
      this.togglePlayPause();
    });

    const muteBtn = leftGrp.createEl('button', { cls: 'ms-hud-btn' });
    obsidian.setIcon(muteBtn, videoEl.muted || videoEl.volume === 0 ? 'volume-x' : 'volume-2');
    muteBtn.setAttribute('title', '음소거 토글 (M)');
    muteBtn.addEventListener('click', (evt) => {
      evt.stopPropagation();
      muteBtn.blur();
      this.toggleMute();
    });

    const volSlider = leftGrp.createEl('input', {
      type: 'range',
      cls: 'ms-hud-vol',
      attr: { min: '0', max: '1', step: '0.02', value: String(videoEl.muted ? 0 : videoEl.volume) },
    });
    volSlider.addEventListener('click', (evt) => evt.stopPropagation());
    volSlider.addEventListener('input', (evt) => {
      evt.stopPropagation();
      const v = parseFloat(volSlider.value);
      if (Number.isFinite(v)) {
        videoEl.volume = v;
        videoEl.muted = v === 0;
        this.plugin.settings.volume = v;
        this.plugin.settings.muted = v === 0;
      }
    });
    volSlider.addEventListener('pointerup', () => volSlider.blur());
    volSlider.addEventListener('change', () => {
      volSlider.blur();
      this.plugin.scheduleSaveSettings();
    });

    const timeEl = leftGrp.createSpan({ cls: 'ms-hud-time', text: isLive ? '● LIVE' : '00:00 / 00:00' });
    if (isLive) {
      timeEl.addClass('is-live');
      timeEl.addEventListener('click', (evt) => {
        evt.stopPropagation();
        this.syncLiveToEdge();
      });
    }

    const rightGrp = barRow.createDiv({ cls: 'ms-hud-group' });
    let speedBtn = null;
    if (!isLive) {
      speedBtn = rightGrp.createEl('button', {
        cls: 'ms-hud-pill-btn',
        text: `${(this.speed || 1).toFixed(2).replace(/\.00$/, '.0')}x`,
      });
      speedBtn.setAttribute('title', '재생 배속 전환 (< / > 또는 [ / ])');
      speedBtn.addEventListener('click', (evt) => {
        evt.stopPropagation();
        speedBtn.blur();
        const presets = [1, 1.25, 1.5, 1.75, 2];
        const idx = presets.findIndex((p) => Math.abs(p - (this.speed || 1)) < 0.05);
        const next = presets[(idx + 1) % presets.length];
        this.plugin.setSpeedAny(next);
        speedBtn.setText(`${next.toFixed(2).replace(/\.00$/, '.0')}x`);
      });
    }

    const miniBtn = rightGrp.createEl('button', { cls: 'ms-hud-pill-btn', text: '미니로' });
    miniBtn.setAttribute('title', '미니 플레이어로 작아지기 (I)');
    miniBtn.addEventListener('click', (evt) => {
      evt.stopPropagation();
      miniBtn.blur();
      this._toggleFloatingMiniplayer();
    });

    const fsBtn = rightGrp.createEl('button', { cls: 'ms-hud-btn' });
    obsidian.setIcon(fsBtn, 'maximize');
    fsBtn.setAttribute('title', '전체화면 (F)');
    fsBtn.addEventListener('click', (evt) => {
      evt.stopPropagation();
      fsBtn.blur();
      this.toggleFullscreen();
    });

    const syncHud = () => {
      playBtn.empty();
      obsidian.setIcon(playBtn, videoEl.paused ? 'play' : 'pause');
      muteBtn.empty();
      obsidian.setIcon(muteBtn, videoEl.muted || videoEl.volume === 0 ? 'volume-x' : 'volume-2');
      volSlider.value = String(videoEl.muted ? 0 : videoEl.volume);
      if (speedBtn) {
        const rate = Number(videoEl.playbackRate) || this.speed || 1;
        speedBtn.setText(`${rate.toFixed(2).replace(/\.00$/, '.0')}x`);
      }

      if (!isLive) {
        const cur = Number(videoEl.currentTime) || this.currentTime || 0;
        const dur = Number(videoEl.duration) || this.duration || 0;
        timeEl.setText(`${formatSecondsToTimestamp(cur)} / ${formatSecondsToTimestamp(dur)}`);
        if (fillEl && dur > 0) {
          fillEl.style.width = `${Math.max(0, Math.min(100, (cur / dur) * 100))}%`;
        }
        if (bufEl && dur > 0 && videoEl.buffered && videoEl.buffered.length > 0) {
          const end = videoEl.buffered.end(videoEl.buffered.length - 1);
          bufEl.style.width = `${Math.max(0, Math.min(100, (end / dur) * 100))}%`;
        }
      }
    };

    videoEl.addEventListener('timeupdate', syncHud);
    videoEl.addEventListener('loadedmetadata', syncHud);
    videoEl.addEventListener('progress', syncHud);
    videoEl.addEventListener('volumechange', syncHud);
    videoEl.addEventListener('ratechange', syncHud);
    videoEl.addEventListener('play', () => {
      syncHud();
      showHud(false);
    });
    videoEl.addEventListener('pause', () => {
      syncHud();
      showHud(true);
    });
    syncHud();
  }

  _populateQualitySelector(tracks) {
    if (!this.qualitySelectEl) return;
    this.qualitySelectEl.empty();
    if (!tracks || tracks.length === 0) {
      this.qualitySelectEl.style.display = 'none';
      return;
    }
    const chosen = pickPreferredTrack(tracks, this.plugin.settings.preferredStreamQuality);
    for (const t of tracks) {
      const opt = this.qualitySelectEl.createEl('option', { value: String(t.height), text: t.label });
      if (chosen && t.height === chosen.height) opt.selected = true;
    }
    this.qualitySelectEl.style.display = '';
    this._syncQualityActualLabel();
  }

  _syncQualityActualLabel() {
    if (!this.qualitySelectEl) return;
    const el = this.mediaEl;
    const w = el && el.tagName === 'VIDEO' ? Number(el.videoWidth) || 0 : 0;
    const h = el && el.tagName === 'VIDEO' ? Number(el.videoHeight) || 0 : 0;
    let tip = '화질 선택';
    if (w > 0 && h > 0) {
      tip += ` (실제 재생: ${w}×${h}`;
      const hls = this._vodHlsEngine && this._vodHlsEngine.hls;
      const lv = hls && Array.isArray(hls.levels) && hls.currentLevel >= 0 ? hls.levels[hls.currentLevel] : null;
      if (lv && lv.bitrate) tip += `, ${Math.round(lv.bitrate / 1000)}kbps`;
      tip += ')';
    }
    this.qualitySelectEl.setAttribute('title', tip);
  }

  _switchStreamQuality(targetHeight) {
    if (this._vodHlsEngine && typeof this._vodHlsEngine.setPreferredHeight === 'function') {
      if (this._vodHlsEngine.setPreferredHeight(targetHeight, true)) {
        new obsidian.Notice(`화질 변경: ${targetHeight}p`);
        this._syncQualityActualLabel();
      }
    }
  }

  _applyPitchPreservation(el) {
    const keep = Boolean(this.plugin.settings.preservePitch);
    if ('preservesPitch' in el) el.preservesPitch = keep;
    if ('mozPreservesPitch' in el) el.mozPreservesPitch = keep;
    if ('webkitPreservesPitch' in el) el.webkitPreservesPitch = keep;
  }

  _mountHlsStream(hlsUrl, targetStart, autoPlay) {
    const HlsCtor = loadLocalHlsConstructor(this.plugin);
    if (HlsCtor && typeof HlsCtor.isSupported === 'function' && HlsCtor.isSupported()) {
      this._destroyActiveLiveEngine();
      this.stageEl.empty();
      this.stageEl.addClass('is-video');
      this.ytIframe = null;
      this.embedIframe = null;

      const el = document.createElement('video');
      el.dataset.msManaged = '1';
      el.dataset.mediaSpeedController = 'media-studio';
      el.dataset.msTransport = 'hls';
      el.controls = true;
      el.playsInline = true;
      el.crossOrigin = 'anonymous';
      this._applyPitchPreservation(el);
      el.playbackRate = this.speed;
      el.volume = Number.isFinite(this.plugin.settings.volume) ? this.plugin.settings.volume : 1;
      el.muted = autoPlay === false ? true : Boolean(this.plugin.settings.muted);
      el.addEventListener('timeupdate', () => {
        this.currentTime = Number(el.currentTime) || 0;
        this.duration = Number(el.duration) || this.duration;
        this._saveCurrentPosition(false);
      });
      el.addEventListener('play', () => { this.isPlaying = true; this._updateMiniResumeBarUi(); });
      el.addEventListener('pause', () => { this.isPlaying = false; this._updateMiniResumeBarUi(); this._saveCurrentPosition(true); });
      el.addEventListener('ended', () => { this.isPlaying = false; this._updateMiniResumeBarUi(); this._onMediaEnded(); });

      this.stageEl.appendChild(el);
      this.mediaEl = el;
      this._attachPlayerHud(el, false);
      this._attachStagePosterAndLoader(el, (this.mediaSource && this.mediaSource.thumbnail) || '', 'HLS 스트림 로딩 중...');
      this._vodHlsEngine = new VodHlsEngine(el, hlsUrl, HlsCtor, {
        startPosition: targetStart > 0 ? targetStart : -1,
        autoPlay: autoPlay !== false,
        playbackRate: this.speed,
        preferredHeight: this.plugin.settings.preferredStreamQuality || 1080,
        fastStart: true,
        onManifestReady: () => {
          if (this.mediaEl !== el) return;
          this._applyPitchPreservation(el);
          el.playbackRate = this.speed;
          this._syncQualityActualLabel();
        },
      });
      this._vodHlsEngine.start();
      return;
    }
    this._mountNativeVideo(hlsUrl, targetStart, autoPlay, 0, targetStart);
  }

  _mountNativeVideo(streamUrl, initialSeek, autoPlay, savedPos, explicitStart) {
    this._destroyActiveLiveEngine();
    this.stageEl.empty();
    this.stageEl.addClass('is-video');
    this.ytIframe = null;
    this.embedIframe = null;

    const el = document.createElement('video');
    el.dataset.msManaged = '1';
    el.dataset.mediaSpeedController = 'media-studio';
    el.dataset.msTransport = 'native';
    el.controls = true;
    el.preload = 'metadata';
    el.playsInline = true;
    el.crossOrigin = 'anonymous';
    el.src = streamUrl;
    this._applyPitchPreservation(el);
    el.playbackRate = this.speed;
    el.volume = Number.isFinite(this.plugin.settings.volume) ? this.plugin.settings.volume : 1;
    el.autoplay = false;
    el.playsInline = true;
    el.muted = autoPlay === false ? true : Boolean(this.plugin.settings.muted);

    el.addEventListener('loadedmetadata', () => {
      this.duration = Number(el.duration) || this.duration || 0;
      const target =
        Number.isFinite(explicitStart) && explicitStart >= 0
          ? explicitStart
          : computeResumeSeconds(savedPos, this.duration, this.plugin.settings.nearEndResetSeconds);
      if (target > 0 && (this.duration === 0 || target < this.duration)) {
        el.currentTime = target;
      }
      el.playbackRate = this.speed;
      this._applyPitchPreservation(el);
      if (autoPlay !== false) {
        el.play().catch(() => {});
      }
    });

    el.addEventListener('timeupdate', () => {
      this.currentTime = Number(el.currentTime) || 0;
      this.duration = Number(el.duration) || this.duration;
      this._saveCurrentPosition(false);
    });

    el.addEventListener('play', () => {
      this.isPlaying = true;
      this._updateMiniResumeBarUi();
    });
    el.addEventListener('pause', () => {
      this.isPlaying = false;
      this._updateMiniResumeBarUi();
      this._saveCurrentPosition(true);
    });
    el.addEventListener('ended', () => {
      this.isPlaying = false;
      this._updateMiniResumeBarUi();
      this._onMediaEnded();
    });
    el.addEventListener('volumechange', () => {
      this.plugin.settings.volume = el.volume;
      this.plugin.settings.muted = el.muted;
      this.plugin.scheduleSaveSettings();
    });
    this.stageEl.appendChild(el);
    this.mediaEl = el;
    this.currentTime = initialSeek || 0;
    this._attachPlayerHud(el, false);
    this._attachStagePosterAndLoader(el, (this.mediaSource && this.mediaSource.thumbnail) || '', '영상 스트림 로딩 중...');
  }

  _mountGenericIframe(embedUrl, initialSeek) {
    this.stageEl.empty();
    this.stageEl.addClass('is-video');
    this.mediaEl = null;
    this.ytIframe = null;
    const iframe = document.createElement('iframe');
    iframe.src = embedUrl;
    iframe.setAttribute('scrolling', 'no');
    iframe.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    iframe.setAttribute('allowfullscreen', 'true');
    iframe.setAttribute(
      'allow',
      'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen'
    );
    this.stageEl.appendChild(iframe);
    this.embedIframe = iframe;
    this.currentTime = initialSeek || 0;
  }

  _mountYouTubeIframe(videoId, initialSeek, autoPlay, endSeconds) {
    this.stageEl.empty();
    this.stageEl.addClass('is-video');
    this.ytHandshakeReady = false;
    this._stageOverlayEl = null;

    const iframe = document.createElement('iframe');
    iframe.src = buildYouTubeEmbedUrl(videoId, initialSeek, autoPlay, this._ytUseNoCookie, endSeconds);
    iframe.setAttribute('scrolling', 'no');
    iframe.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    iframe.setAttribute('allowfullscreen', 'true');
    iframe.setAttribute(
      'allow',
      'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen'
    );
    iframe.addEventListener('load', () => {
      this._sendYouTubeHandshake();
      window.setTimeout(() => {
        if (!this.ytHandshakeReady) this._sendYouTubeHandshake();
      }, 450);
      window.setTimeout(() => {
        if (!this.ytHandshakeReady) this._sendYouTubeHandshake();
      }, 1200);
      if (this.speed !== 1) {
        this._queueYouTubeOp({ speed: this.speed });
      }
      if (this.plugin.settings.muted) {
        this._sendYouTubeCmd('mute', []);
      } else if (Number.isFinite(this.plugin.settings.volume)) {
        this._sendYouTubeCmd('setVolume', [Math.round(this.plugin.settings.volume * 100)]);
      }
    });
    this.stageEl.appendChild(iframe);
    this.ytIframe = iframe;
    this.currentTime = initialSeek;
  }

  _queueYouTubeOp(op) {
    this._ytPendingOps = Object.assign({}, this._ytPendingOps || {}, op);
  }

  _flushYouTubePendingOps() {
    if (!this._ytPendingOps || !this.ytIframe) return;
    const ops = this._ytPendingOps;
    this._ytPendingOps = null;
    if (Number.isFinite(ops.seekTo)) {
      this._sendYouTubeCmd('seekTo', [ops.seekTo, true]);
      if (ops.autoPlay !== false) {
        this._sendYouTubeCmd('playVideo', []);
        this.isPlaying = true;
      }
    }
    if (Number.isFinite(ops.speed)) {
      this._sendYouTubeCmd('setPlaybackRate', [Math.min(2, ops.speed)]);
    }
  }

  _handleYouTubeError(errorCode) {
    const code = Number(errorCode);
    if (!this.mediaSource || this.mediaSource.kind !== 'youtube') return;

    if (!this._ytFallbackTried && [101, 150, 152, 153].includes(code)) {
      this._ytFallbackTried = true;
      this._ytUseNoCookie = !this._ytUseNoCookie;
      const hostName = this._ytUseNoCookie ? 'youtube-nocookie.com' : 'youtube.com';
      new obsidian.Notice(`YouTube 오류(${code}) 감지 — ${hostName} 임베드로 자동 재시도합니다.`);
      this._mountYouTubeIframe(this.mediaSource.videoId, this.currentTime || 0, true);
      return;
    }

    this._renderYouTubeErrorOverlay(code);
  }

  _renderYouTubeErrorOverlay(errorCode) {
    if (!this.stageEl) return;
    if (this._stageOverlayEl) this._stageOverlayEl.remove();
    const overlay = this.stageEl.createDiv({ cls: 'ms-error-overlay' });
    this._stageOverlayEl = overlay;
    overlay.createDiv({
      cls: 'ms-error-title',
      text: `YouTube 임베드 재생 제한 (오류 코드 ${errorCode})`,
    });
    overlay.createDiv({
      cls: 'ms-error-desc',
      text: '업로더가 외부 임베드를 막았거나 쿠키/Referer 캐시가 만료되었습니다.',
    });
    const row = overlay.createDiv({ cls: 'ms-top-actions' });

    const retryHostBtn = row.createEl('button', { cls: 'ms-btn', text: '임베드 도메인 전환 재시도' });
    retryHostBtn.addEventListener('click', () => {
      this._ytUseNoCookie = !this._ytUseNoCookie;
      this._mountYouTubeIframe(this.mediaSource.videoId, this.currentTime || 0, true);
    });

    const clearCookieBtn = row.createEl('button', { cls: 'ms-btn', text: '쿠키 초기화 후 재시도' });
    clearCookieBtn.addEventListener('click', async () => {
      await this.plugin.clearYouTubeCookies();
      this._mountYouTubeIframe(this.mediaSource.videoId, this.currentTime || 0, true);
    });

    const openExtBtn = row.createEl('button', { cls: 'mod-cta', text: '외부 브라우저에서 열기' });
    openExtBtn.addEventListener('click', () => this.openCurrentExternally());
  }

  _getMediaKey() {
    return computeMediaIdentityKey(this.mediaSource);
  }

  _saveCurrentPosition(force) {
    if (!this.plugin.settings.rememberPosition || !this.mediaSource) return;
    if (this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return;
    const now = Date.now();
    if (!force && now - this._lastSavePosMs < 10000) return;
    this._lastSavePosMs = now;
    const key = this._getMediaKey();
    if (!key) return;
    const sec = Math.floor(this.currentTime || 0);
    if (this.duration > 0 && sec >= this.duration - this.plugin.settings.nearEndResetSeconds) {
      delete this.plugin.settings.savedPositions[key];
    } else if (sec >= 3) {
      this.plugin.settings.savedPositions[key] = sec;
    }
    // Zero disk I/O during active fullscreen playback to prevent frame drops
    if (!force && typeof document !== 'undefined' && document.fullscreenElement) {
      return;
    }
    this.plugin.scheduleSaveSettings();
  }

  _sendYouTubeHandshake() {
    if (!this.ytIframe || !this.ytIframe.contentWindow) return;
    try {
      this.ytIframe.contentWindow.postMessage(
        JSON.stringify({ event: 'listening', id: this.ytPlayerId, channel: 'widget' }),
        '*'
      );
      for (const evName of ['onReady', 'onStateChange', 'onError']) {
        this.ytIframe.contentWindow.postMessage(
          JSON.stringify({ event: 'command', func: 'addEventListener', args: [evName], id: this.ytPlayerId }),
          '*'
        );
      }
    } catch (_err) {
      // ignore
    }
  }

  _sendYouTubeCmd(func, args) {
    if (!this.ytIframe || !this.ytIframe.contentWindow) return false;
    try {
      this.ytIframe.contentWindow.postMessage(
        JSON.stringify({ event: 'command', func, args: args || [], id: this.ytPlayerId }),
        '*'
      );
      return true;
    } catch (_err) {
      return false;
    }
  }

  _onYouTubeMessage(evt) {
    if (!this.ytIframe || evt.source !== this.ytIframe.contentWindow) return;
    let payload = evt.data;
    if (typeof payload === 'string') {
      try {
        payload = JSON.parse(payload);
      } catch (_err) {
        return;
      }
    }
    if (!payload || typeof payload !== 'object') return;
    const wasReady = this.ytHandshakeReady;
    this.ytHandshakeReady = true;
    if (!wasReady) {
      this._flushYouTubePendingOps();
    }

    if (payload.event === 'onError' && payload.info !== undefined) {
      this._handleYouTubeError(payload.info);
      return;
    }

    // Zero-DOM-mutation fast path during 60fps YouTube playback!
    if (payload.event === 'infoDelivery' && payload.info) {
      const info = payload.info;
      if (typeof info.errorCode === 'number' && info.errorCode > 0) {
        this._handleYouTubeError(info.errorCode);
        return;
      }
      if (typeof info.currentTime === 'number') {
        this.currentTime = info.currentTime;
        this._saveCurrentPosition(false);
      }
      if (typeof info.duration === 'number' && info.duration > 0) {
        this.duration = info.duration;
      }
      if (typeof info.playerState === 'number') {
        const prevPlaying = this.isPlaying;
        this.isPlaying = info.playerState === 1;
        if (info.playerState === 2 && prevPlaying) {
          this._saveCurrentPosition(true);
        }
        if (this.viewMode === 'hub') {
          this._updateMiniResumeBarUi();
        }
        if (info.playerState === 0 && this._lastYtState !== 0) {
          this._lastYtState = 0;
          this._onMediaEnded();
        } else {
          this._lastYtState = info.playerState;
        }
      }
      if (
        info.videoData &&
        info.videoData.title &&
        this.mediaSource &&
        info.videoData.title !== this.mediaSource.title
      ) {
        this.mediaSource.title = info.videoData.title;
        if (this.titleEl) this.titleEl.setText(info.videoData.title);
        this.plugin.rememberRecentMedia(this.mediaSource);
      }
    }
  }

  togglePlayPause() {
    if (this.mediaEl) {
      if (this.mediaEl.paused) this.mediaEl.play().catch(() => {});
      else this.mediaEl.pause();
      return;
    }
    if (this.ytIframe) {
      if (this.isPlaying) {
        this._sendYouTubeCmd('pauseVideo', []);
        this.isPlaying = false;
      } else {
        this._sendYouTubeCmd('playVideo', []);
        this.isPlaying = true;
      }
      if (this.viewMode === 'hub') this._updateMiniResumeBarUi();
    }
  }

  pause() {
    if (this.mediaEl) {
      this.mediaEl.pause();
    } else if (this.ytIframe) {
      this._sendYouTubeCmd('pauseVideo', []);
      this.isPlaying = false;
      if (this.viewMode === 'hub') this._updateMiniResumeBarUi();
    }
  }

  seekTo(seconds, autoPlay) {
    if (this.mediaSource && this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return false;
    const target = Math.max(0, Number(seconds) || 0);
    if (this.mediaEl) {
      this.mediaEl.currentTime = target;
      if (autoPlay !== false && this.mediaEl.paused) {
        this.mediaEl.play().catch(() => {});
      }
      this.currentTime = target;
      return true;
    }
    if (this.ytIframe) {
      if (!this.ytHandshakeReady) {
        this._queueYouTubeOp({ seekTo: target, autoPlay });
      }
      this._sendYouTubeCmd('seekTo', [target, true]);
      if (autoPlay !== false) {
        this._sendYouTubeCmd('playVideo', []);
        this.isPlaying = true;
      }
      this.currentTime = target;
      return true;
    }
    if (this.embedIframe && this.mediaSource) {
      this.embedIframe.src = buildPlatformEmbedUrl(this.mediaSource, target, autoPlay !== false);
      this.currentTime = target;
      return true;
    }
    return false;
  }

  seekRelative(deltaSeconds) {
    if (this.mediaSource && this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return false;
    const cur = this.mediaEl ? Number(this.mediaEl.currentTime) || 0 : this.currentTime || 0;
    const dur = this.mediaEl && Number.isFinite(this.mediaEl.duration) ? this.mediaEl.duration : this.duration || 0;
    let target = Math.max(0, cur + deltaSeconds);
    if (dur > 0) target = Math.min(dur, target);
    const keepPlaying = this.mediaEl ? !this.mediaEl.paused : this.isPlaying;
    return this.seekTo(target, keepPlaying);
  }

  seekPercent(percent) {
    if (this.mediaSource && this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return null;
    const dur = this.mediaEl && Number.isFinite(this.mediaEl.duration) ? this.mediaEl.duration : this.duration || 0;
    if (dur <= 0) return null;
    const clampedPct = Math.max(0, Math.min(100, Number(percent) || 0));
    const target = (dur * clampedPct) / 100;
    const keepPlaying = this.mediaEl ? !this.mediaEl.paused : this.isPlaying;
    this.seekTo(target, keepPlaying);
    return { percent: clampedPct, target };
  }

  stepFrame(frames) {
    if (this.mediaSource && this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return false;
    const step = (Number(frames) || 0) / 30;
    if (!step) return false;
    if (this.mediaEl) {
      if (!this.mediaEl.paused) this.mediaEl.pause();
      const dur = Number.isFinite(this.mediaEl.duration) ? this.mediaEl.duration : this.duration || 0;
      let next = Math.max(0, (Number(this.mediaEl.currentTime) || 0) + step);
      if (dur > 0) next = Math.min(dur, next);
      this.mediaEl.currentTime = next;
      this.currentTime = next;
      return true;
    }
    if (this.ytIframe) {
      this.pause();
      const next = Math.max(0, (this.currentTime || 0) + step);
      this.seekTo(next, false);
      return true;
    }
    return false;
  }

  setVolume(val) {
    const v = Math.max(0, Math.min(1, Number.isFinite(val) ? val : 1));
    this.plugin.settings.volume = v;
    if (this.mediaEl) {
      this.mediaEl.volume = v;
      if (v > 0 && this.mediaEl.muted) this.mediaEl.muted = false;
    } else if (this.ytIframe) {
      this._sendYouTubeCmd('setVolume', [Math.round(v * 100)]);
      if (v > 0) this._sendYouTubeCmd('unMute', []);
    }
    this.plugin.scheduleSaveSettings();
  }

  adjustVolume(delta) {
    const baseVol = this.mediaEl
      ? this.mediaEl.muted
        ? 0
        : Number(this.mediaEl.volume)
      : this.plugin.settings.muted
        ? 0
        : Number(this.plugin.settings.volume);
    const cur = Number.isFinite(baseVol) ? baseVol : 1;
    const next = Math.round(Math.max(0, Math.min(1, cur + delta)) * 100) / 100;
    this.setVolume(next);
    if (next === 0) {
      this.plugin.settings.muted = true;
      if (this.mediaEl) this.mediaEl.muted = true;
      else if (this.ytIframe) this._sendYouTubeCmd('mute', []);
    } else {
      this.plugin.settings.muted = false;
    }
    return next;
  }

  toggleMute(silentNotice) {
    const currentlyMuted = this.mediaEl
      ? Boolean(this.mediaEl.muted || this.mediaEl.volume === 0)
      : Boolean(this.plugin.settings.muted);
    const nextMuted = !currentlyMuted;
    this.plugin.settings.muted = nextMuted;
    if (this.mediaEl) {
      if (!nextMuted && this.mediaEl.volume === 0) {
        const restore = this.plugin.settings.volume > 0 ? this.plugin.settings.volume : 0.5;
        this.mediaEl.volume = restore;
        this.plugin.settings.volume = restore;
      }
      this.mediaEl.muted = nextMuted;
    } else if (this.ytIframe) {
      this._sendYouTubeCmd(nextMuted ? 'mute' : 'unMute', []);
    }
    this.plugin.scheduleSaveSettings();
    if (!silentNotice) {
      new obsidian.Notice(nextMuted ? '음소거 켜짐' : '음소거 해제됨');
    }
    return nextMuted;
  }

  setSpeed(rate) {
    if (this.mediaSource && this.mediaSource.kind === 'hls' && !Number.isFinite(this.duration)) return;
    const clamped = Math.max(0.25, Math.min(5, Number(rate) || 1));
    this.speed = clamped;
    if (this.mediaEl) {
      this.mediaEl.playbackRate = clamped;
    } else if (this.ytIframe) {
      const ytRate = Math.min(2, clamped);
      if (clamped > 2 && !this._ytSpeedNoticeShown) {
        this._ytSpeedNoticeShown = true;
        new obsidian.Notice('YouTube 임베드는 최대 2.0x까지 지원합니다 (직접 영상·HLS는 최대 5.0x 지원).');
      }
      if (!this.ytHandshakeReady) {
        this._queueYouTubeOp({ speed: ytRate });
      }
      this._sendYouTubeCmd('setPlaybackRate', [ytRate]);
    }
  }
}

// ============================================================================
// Quick URL Modal (Secondary Command for pasting a URL directly)
// ============================================================================

class QuickUrlModal extends obsidian.Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
  }

  async onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.addClass('ms-modal-form');
    contentEl.createEl('h3', { text: 'Media Studio · URL 직접 열기' });

    const urlRow = contentEl.createDiv({ cls: 'ms-topbar' });
    const urlInput = urlRow.createEl('input', {
      type: 'text',
      placeholder: 'YouTube / Twitch / Vimeo / Bilibili / HLS (.m3u8) / MP4 URL...',
    });
    urlInput.style.flex = '1';

    try {
      if (navigator.clipboard && typeof navigator.clipboard.readText === 'function') {
        const clip = (await navigator.clipboard.readText()).trim();
        if (parseOnlineVideoPlatform(clip)) {
          urlInput.value = clip;
          urlInput.select();
        }
      }
    } catch (_err) {
      // ignore
    }

    const playUrlBtn = urlRow.createEl('button', { cls: 'mod-cta', text: '재생' });
    const createNoteBtn = urlRow.createEl('button', { text: '노트+재생' });

    const doPlayUrl = async () => {
      const raw = urlInput.value.trim();
      if (!raw) return;
      const parsedTs = parseMediaTimestampLink(raw);
      if (parsedTs) {
        await this.plugin.openMediaFromRaw(parsedTs.rawUrl || raw, parsedTs.seconds, parsedTs.endSeconds);
      } else {
        await this.plugin.openMediaFromRaw(raw, -1);
      }
      this.close();
    };

    const doCreateNote = async () => {
      const raw = urlInput.value.trim();
      if (!raw) return;
      await this.plugin.createMediaNoteAndPlay(raw);
      this.close();
    };

    playUrlBtn.addEventListener('click', doPlayUrl);
    createNoteBtn.addEventListener('click', doCreateNote);
    urlInput.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter') {
        evt.preventDefault();
        if (evt.shiftKey) doCreateNote();
        else doPlayUrl();
      }
    });
    urlInput.focus();
  }
}

// ============================================================================
// Settings Tab
// ============================================================================

class MediaStudioSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'Media Studio v3.0 설정 (YouTube · RSS · HLS)' });

    new obsidian.Setting(containerEl)
      .setName('타임스탬프 오프셋 (초)')
      .setDesc('타임스탬프 삽입 시 현재 시각에 더할 보정값입니다 (기본: -2초).')
      .addText((text) =>
        text.setValue(String(this.plugin.settings.timestampOffsetSeconds)).onChange(async (val) => {
          const n = parseFloat(val);
          if (Number.isFinite(n)) {
            this.plugin.settings.timestampOffsetSeconds = n;
            await this.plugin.saveSettings();
          }
        })
      );

    new obsidian.Setting(containerEl)
      .setName('앞/뒤 이동 간격 (초)')
      .setDesc('J / L / 좌우 화살표 단축키 1회 이동 간격 (기본: 5초).')
      .addText((text) =>
        text.setValue(String(this.plugin.settings.seekStepSeconds)).onChange(async (val) => {
          const n = parseFloat(val);
          if (Number.isFinite(n) && n > 0) {
            this.plugin.settings.seekStepSeconds = n;
            await this.plugin.saveSettings();
          }
        })
      );

    new obsidian.Setting(containerEl)
      .setName('타임스탬프 삽입 시 자동 일시정지')
      .setDesc('Alt+K로 타임스탬프를 찍을 때 영상을 자동으로 일시정지합니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.pauseOnTimestampInsert)).onChange(async (val) => {
          this.plugin.settings.pauseOnTimestampInsert = val;
          await this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('HLS 스트림 기본 화질')
      .setDesc('HLS 스트림 재생 시 우선 선택할 해상도입니다 (기본: 1080p).')
      .addDropdown((dd) =>
        dd
          .addOption('1080', '1080p (FHD)')
          .addOption('720', '720p (HD)')
          .addOption('480', '480p')
          .addOption('360', '360p')
          .setValue(String(this.plugin.settings.preferredStreamQuality || 1080))
          .onChange(async (val) => {
            this.plugin.settings.preferredStreamQuality = parseInt(val, 10) || 1080;
            await this.plugin.saveSettings();
          })
      );

    new obsidian.Setting(containerEl)
      .setName('YouTube Error 153 자동 방어 (비파괴 Referer 보정)')
      .setDesc('Electron 세션에서 YouTube 임베드 요청의 Referer/Origin 헤더를 안전하게 보정합니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.autoFixYoutubeReferer)).onChange(async (val) => {
          this.plugin.settings.autoFixYoutubeReferer = val;
          await this.plugin.saveSettings();
          if (val) this.plugin._installYouTubeRefererFix();
          else this.plugin._removeYouTubeRefererFix();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('YouTube No-Cookie 도메인 우선 사용')
      .setDesc('youtube-nocookie.com 우선 임베드 (Error 150/153 시 자동으로 youtube.com 폴백).')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.preferNoCookieYoutube)).onChange(async (val) => {
          this.plugin.settings.preferNoCookieYoutube = val;
          await this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('피드에서 YouTube Shorts 기본 숨김')
      .setDesc('구독 피드 홈에서 #shorts 짧은 영상을 기본적으로 숨깁니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.hideYoutubeShorts)).onChange(async (val) => {
          this.plugin.settings.hideYoutubeShorts = val;
          await this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('스크린샷 저장 폴더')
      .setDesc('프레임 캡처 PNG 저장 위치 (기본값: attachments/media-studio).')
      .addText((text) =>
        text
          .setPlaceholder(DEFAULT_SCREENSHOT_FOLDER)
          .setValue(this.plugin.settings.screenshotFolder || DEFAULT_SCREENSHOT_FOLDER)
          .onChange(async (val) => {
            this.plugin.settings.screenshotFolder = val.trim() || DEFAULT_SCREENSHOT_FOLDER;
            await this.plugin.saveSettings();
          })
      );

    new obsidian.Setting(containerEl)
      .setName('타임스탬프 삽입 템플릿')
      .setDesc('변수: {ts}, {link}, {sec}, \\n')
      .addText((text) =>
        text.setValue(this.plugin.settings.timestampTemplate).onChange(async (val) => {
          this.plugin.settings.timestampTemplate = val || DEFAULT_SETTINGS.timestampTemplate;
          await this.plugin.saveSettings();
        })
      );
  }
}

// ============================================================================
// Main Plugin
// ============================================================================

class MediaStudioPlugin extends obsidian.Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, (await this.loadData()) || {});
    if (!Array.isArray(this.settings.searchAliasGroups)) this.settings.searchAliasGroups = [];
    msSetSearchAliasGroups(this.settings.searchAliasGroups);
    if (!this.settings.savedPositions || typeof this.settings.savedPositions !== 'object') {
      this.settings.savedPositions = {};
    }
    if (!this.settings.localWatchedIds || typeof this.settings.localWatchedIds !== 'object') {
      this.settings.localWatchedIds = {};
    }
    if (!this.settings.localStarredIds || typeof this.settings.localStarredIds !== 'object') {
      this.settings.localStarredIds = {};
    }
    if (!Array.isArray(this.settings.recentMedia)) {
      this.settings.recentMedia = [];
    } else {
      this.settings.recentMedia = this.settings.recentMedia.filter((x) => x && x.kind !== 'local');
    }
    ensurePlaylistsInitialized(this.settings, null);

    this.rssBridge = new RssFeedBridge(this.app, this);
    this.smartFeedData = null;
    this._localDismissedIds = new Set();
    this._saveTimer = null;
    this._blockedClickUntil = 0;
    this._lastMarkdownLeaf = null;
    this._dismissedBannerFiles = new Set();
    this._fsManagedWindow = false;
    this._wasWinFullScreenBeforeDomFs = false;

    this.registerView(VIEW_TYPE_MEDIA_STUDIO, (leaf) => new MediaStudioView(leaf, this));
    this.addSettingTab(new MediaStudioSettingTab(this.app, this));

    this.registerObsidianProtocolHandler('media-studio', (params) => {
      this.handleMediaStudioProtocol(params).catch((err) => {
        console.error('[media-studio] protocol handler failed:', err);
      });
    });

    this.addRibbonIcon('play-circle', 'Media Studio (YouTube · RSS · HLS)', () => {
      this.openMediaStudioHub();
    });

    this.addCommand({
      id: 'open-media-switcher',
      name: 'Media Studio: 미니 YouTube · RSS 허브 열기 (구독 피드 · URL)',
      callback: () => this.openMediaStudioHub(true),
    });

    this.addCommand({
      id: 'open-url-modal',
      name: 'Media Studio: 영상 URL 빠른 입력 팝업',
      callback: () => this.openUrlModal(),
    });

    this.addCommand({
      id: 'open-active-note-media',
      name: 'Media Studio: 현재 노트 연결 영상(media_link/video/url) 열기',
      callback: () => this.openActiveNoteMedia(),
    });

    this.addCommand({
      id: 'save-to-playlist',
      name: 'Media Studio: 현재 영상을 플레이리스트에 저장',
      callback: () => {
        const v = this.getActivePlayerView();
        if (v) v.openSaveToPlaylistForCurrent();
      },
    });

    this.addCommand({
      id: 'toggle-fullscreen',
      name: 'Media Studio: 전체화면 토글 (작업표시줄 숨김)',
      callback: () => {
        const v = this.getActivePlayerView();
        if (v) v.toggleFullscreen();
      },
    });

    this.addCommand({
      id: 'navigate-back',
      name: 'Media Studio: 이전 화면으로 돌아가기',
      callback: () => {
        const v = this.getActivePlayerView();
        if (v) v.goBack();
      },
    });

    this.addCommand({
      id: 'navigate-forward',
      name: 'Media Studio: 다음 화면으로 이동',
      callback: () => {
        const v = this.getActivePlayerView();
        if (v) v.goForward();
      },
    });

    this.addCommand({
      id: 'toggle-play-pause',
      name: 'Media Studio: 재생 / 일시정지',
      callback: () => this.togglePlayPauseAny(),
    });

    this.addCommand({
      id: 'seek-backward',
      name: 'Media Studio: 뒤로 이동 (-5초)',
      callback: () => this.seekRelativeAny(-this.settings.seekStepSeconds),
    });

    this.addCommand({
      id: 'seek-forward',
      name: 'Media Studio: 앞으로 이동 (+5초)',
      callback: () => this.seekRelativeAny(this.settings.seekStepSeconds),
    });

    this.addCommand({
      id: 'insert-timestamp',
      name: 'Media Studio: 현재 시각 타임스탬프 삽입',
      callback: () => this.insertTimestampIntoActiveNote(Boolean(this.settings.pauseOnTimestampInsert)),
    });

    this.addCommand({
      id: 'insert-timestamp-and-pause',
      name: 'Media Studio: 일시정지 후 타임스탬프 삽입',
      callback: () => this.insertTimestampIntoActiveNote(true),
    });

    this.addCommand({
      id: 'capture-screenshot',
      name: 'Media Studio: 현재 프레임 스크린샷 캡처 및 노트 삽입',
      callback: () => this.captureFrameScreenshot(),
    });

    this.addCommand({
      id: 'speed-up',
      name: 'Media Studio: 배속 빠르게 (+0.25x, 직접 영상 최대 5x)',
      callback: () => this.adjustSpeed(0.25),
    });

    this.addCommand({
      id: 'speed-down',
      name: 'Media Studio: 배속 느리게 (-0.25x)',
      callback: () => this.adjustSpeed(-0.25),
    });

    this.addCommand({
      id: 'speed-reset',
      name: 'Media Studio: 배속 1.0x 초기화',
      callback: () => this.setSpeedAny(1),
    });

    this.addCommand({
      id: 'clear-youtube-cookies',
      name: 'Media Studio: YouTube 쿠키/임베드 캐시 초기화 (Error 153 복구)',
      callback: () => this.clearYouTubeCookies(),
    });

    if (this.settings.autoFixYoutubeReferer) {
      this._installYouTubeRefererFix();
    }

    // Sync Electron BrowserWindow.setFullScreen so Windows 11 taskbar NEVER clips YouTube fullscreen subtitles/bar!
    this.registerDomEvent(document, 'fullscreenchange', () => this._onGlobalFullscreenChange());

    this.registerDomEvent(document, 'pointerdown', (evt) => this._handleGlobalTimestampClick(evt, true), {
      capture: true,
    });
    this.registerDomEvent(document, 'click', (evt) => this._handleGlobalTimestampClick(evt, false), {
      capture: true,
    });

    this.registerEvent(
      this.app.workspace.on('active-leaf-change', (leaf) => {
        if (leaf && leaf.view instanceof obsidian.MarkdownView) {
          this._lastMarkdownLeaf = leaf;
          this._syncMediaBanner(leaf.view.file, leaf.view);
        }
      })
    );
    this.registerEvent(
      this.app.workspace.on('file-open', (file) => {
        const mdView = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
        if (mdView) {
          this._lastMarkdownLeaf = mdView.leaf;
          this._syncMediaBanner(file, mdView);
        }
      })
    );
    this.registerEvent(
      this.app.metadataCache.on('changed', (file) => {
        const mdView = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
        if (mdView && mdView.file && file && mdView.file.path === file.path) {
          this._syncMediaBanner(file, mdView);
        }
      })
    );

    this.app.workspace.onLayoutReady(() => {
      this._cleanupOrphanMediaLeaves();
      const mdView = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
      if (mdView) {
        this._lastMarkdownLeaf = mdView.leaf;
        this._syncMediaBanner(mdView.file, mdView);
      }
    });
  }

  _cleanupOrphanMediaLeaves() {
    try {
      const toDetach = [];
      const liveLeaves = [];
      if (typeof this.app.workspace.iterateAllLeaves === 'function') {
        this.app.workspace.iterateAllLeaves((leaf) => {
          if (!leaf) return;
          const st = typeof leaf.getViewState === 'function' ? leaf.getViewState() : null;
          const vType = leaf.view && typeof leaf.view.getViewType === 'function' ? leaf.view.getViewType() : '';
          const dispText =
            leaf.view && typeof leaf.view.getDisplayText === 'function' ? String(leaf.view.getDisplayText() || '') : '';
          const tabTitle =
            leaf.tabHeaderInnerTitleEl && leaf.tabHeaderInnerTitleEl.textContent
              ? String(leaf.tabHeaderInnerTitleEl.textContent)
              : '';
          if (leaf.view instanceof MediaStudioView) {
            liveLeaves.push(leaf);
            return;
          }
          const isOrphanGhost =
            (st && st.type === VIEW_TYPE_MEDIA_STUDIO) ||
            vType === VIEW_TYPE_MEDIA_STUDIO ||
            dispText === VIEW_TYPE_MEDIA_STUDIO ||
            tabTitle.trim() === VIEW_TYPE_MEDIA_STUDIO;
          if (isOrphanGhost) {
            toDetach.push(leaf);
          }
        });
      }
      for (const ghost of toDetach) {
        try {
          ghost.detach();
        } catch (_err) {
          // ignore
        }
      }
      // Keep at most one live hub leaf if duplicates accumulated across hot reloads
      if (liveLeaves.length > 1) {
        const active = this.app.workspace.activeLeaf;
        const keep = liveLeaves.includes(active) ? active : liveLeaves[liveLeaves.length - 1];
        for (const lf of liveLeaves) {
          if (lf !== keep) {
            try {
              lf.detach();
            } catch (_err) {
              // ignore
            }
          }
        }
      }
    } catch (_err) {
      // ignore
    }
  }

  onunload() {
    this._restoreWindowFullScreenIfManaged();
    this._removeYouTubeRefererFix();
    if (this._saveTimer !== null) {
      window.clearTimeout(this._saveTimer);
      this._saveTimer = null;
    }
    try {
      for (const banner of Array.from(document.querySelectorAll('.ms-note-banner'))) {
        banner.remove();
      }
    } catch (_err) {
      // ignore
    }
    this.saveSettings();
  }

  _onGlobalFullscreenChange() {
    try {
      const fsEl = typeof document !== 'undefined' ? document.fullscreenElement : null;
      const { remote } = getElectronRemoteSafe();
      const win = remote && typeof remote.getCurrentWindow === 'function' ? remote.getCurrentWindow() : null;

      if (fsEl) {
        const isMediaStudioFs =
          isManagedByMediaStudio(fsEl) ||
          (typeof fsEl.querySelector === 'function' && Boolean(fsEl.querySelector('.ms-stage')));
        if (isMediaStudioFs && win && typeof win.isFullScreen === 'function' && typeof win.setFullScreen === 'function') {
          if (!this._fsManagedWindow) {
            this._wasWinFullScreenBeforeDomFs = Boolean(win.isFullScreen());
            if (!this._wasWinFullScreenBeforeDomFs) {
              win.setFullScreen(true);
              this._fsManagedWindow = true;
            }
          }
        }
      } else {
        this._restoreWindowFullScreenIfManaged();
        // Flush deferred savedPositions once exiting fullscreen
        this.scheduleSaveSettings();
      }
    } catch (_err) {
      // ignore
    }
  }

  _restoreWindowFullScreenIfManaged() {
    if (!this._fsManagedWindow) return;
    this._fsManagedWindow = false;
    try {
      const { remote } = getElectronRemoteSafe();
      const win = remote && typeof remote.getCurrentWindow === 'function' ? remote.getCurrentWindow() : null;
      if (
        win &&
        !this._wasWinFullScreenBeforeDomFs &&
        typeof win.isFullScreen === 'function' &&
        typeof win.setFullScreen === 'function' &&
        win.isFullScreen()
      ) {
        win.setFullScreen(false);
      }
    } catch (_err) {
      // ignore
    }
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  scheduleSaveSettings() {
    if (this._saveTimer !== null) return;
    this._saveTimer = window.setTimeout(() => {
      this._saveTimer = null;
      this.saveSettings();
    }, 5000);
  }

  async loadSmartFeed(forceReload) {
    if (!forceReload && this.smartFeedData) return this.smartFeedData;
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      if (!adapter || typeof adapter.exists !== 'function') return this.smartFeedData;
      if (!(await adapter.exists(SMART_FEED_VAULT_PATH))) return this.smartFeedData;
      const raw = await adapter.read(SMART_FEED_VAULT_PATH);
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        this.smartFeedData = parsed;
      }
    } catch (_err) {
      // keep existing cache
    }
    return this.smartFeedData;
  }

  async appendLocalWatchEvent(platform, item) {
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      if (!adapter || !platform) return;
      const pKind = platform.kind === 'youtube' ? 'youtube' : platform.kind === 'twitch' ? 'twitch' : '';
      const vid = platform.videoId || (platform.videoNo ? `vod_${platform.videoNo}` : platform.channelId) || '';
      if (!pKind || !vid) return;
      const ev = {
        ts: new Date().toISOString(),
        epoch_ms: Date.now(),
        platform: pKind,
        video_id: vid,
        url: platform.canonicalUrl || platform.url || (item && item.url) || '',
        title: platform.title || (item && item.title) || '',
        channel: platform.channelTitle || (item && item.channelTitle) || '',
        cluster: (item && (item.sourceTopic || item.aiCategoryLabel)) || '',
        source: 'media-studio-play',
        weight: 1.5,
      };
      const line = JSON.stringify(ev) + '\n';
      if (typeof adapter.append === 'function') {
        await adapter.append(WATCH_EVENTS_VAULT_PATH, line);
      } else {
        const prev = (await adapter.exists(WATCH_EVENTS_VAULT_PATH)) ? await adapter.read(WATCH_EVENTS_VAULT_PATH) : '';
        await adapter.write(WATCH_EVENTS_VAULT_PATH, prev + line);
      }
    } catch (_err) {
      // fire-and-forget local watch event
    }
  }

  recordGhostFeedback(item, action) {
    if (!item || !item.videoId) return;
    if (action === 'dismiss') {
      this._localDismissedIds.add(item.videoId);
    }
    try {
      const basePath = this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath;
      if (!basePath) return;
      const cp = require('child_process');
      const nodePath = require('path');
      if (!GHOST_RECOMMENDER_PY_REL) return;
      const scriptAbs = nodePath.join(basePath, GHOST_RECOMMENDER_PY_REL);
      cp.spawn(
        'python',
        [
          '-B',
          '-X',
          'utf8',
          scriptAbs,
          'feedback',
          '--video-id',
          String(item.videoId),
          '--action',
          String(action || 'watch'),
          '--category',
          String(item.aiCategoryId || ''),
          '--channel',
          String(item.channelTitle || ''),
          '--topic',
          String(item.sourceTopic || ''),
        ],
        { cwd: basePath, windowsHide: true, stdio: 'ignore', detached: true }
      ).unref();
    } catch (_err) {
      // desktop-only local feedback
    }
  }

  triggerGhostRecommenderRefresh() {
    return new Promise((resolve) => {
      try {
        const basePath = this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath;
        if (!basePath) {
          resolve(false);
          return;
        }
        const cp = require('child_process');
        const nodePath = require('path');
        if (!GHOST_RECOMMENDER_PY_REL) {
          resolve(false);
          return;
        }
        const scriptAbs = nodePath.join(basePath, GHOST_RECOMMENDER_PY_REL);
        const child = cp.spawn(
          'python',
          ['-B', '-X', 'utf8', scriptAbs, 'run', '--json'],
          { cwd: basePath, windowsHide: true, stdio: 'ignore' }
        );
        child.on('error', () => resolve(false));
        child.on('close', (code) => resolve(code === 0));
      } catch (_err) {
        resolve(false);
      }
    });
  }

  searchYouTubeAnonymous(query, limit) {
    return new Promise((resolve) => {
      try {
        const q = String(query || '').trim();
        if (!q) {
          resolve([]);
          return;
        }
        const basePath = this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath;
        if (!basePath) {
          resolve([]);
          return;
        }
        const cp = require('child_process');
        const nodePath = require('path');
        if (!GHOST_RECOMMENDER_PY_REL) {
          resolve([]);
          return;
        }
        const scriptAbs = nodePath.join(basePath, GHOST_RECOMMENDER_PY_REL);
        const child = cp.spawn(
          'python',
          ['-B', '-X', 'utf8', scriptAbs, 'search', '--query', q, '--limit', String(limit || 12), '--json'],
          { cwd: basePath, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] }
        );
        let out = '';
        if (child.stdout) {
          child.stdout.setEncoding('utf8');
          child.stdout.on('data', (chunk) => {
            out += String(chunk || '');
          });
        }
        child.on('error', () => resolve([]));
        child.on('close', () => {
          try {
            const data = JSON.parse(out);
            resolve(Array.isArray(data.items) ? data.items : []);
          } catch (_err) {
            resolve([]);
          }
        });
      } catch (_err2) {
        resolve([]);
      }
    });
  }

  _installYouTubeRefererFix() {
    try {
      const { remote } = getElectronRemoteSafe();
      const ses = remote && remote.session && remote.session.defaultSession;
      if (!ses || !ses.webRequest || typeof ses.webRequest.onBeforeSendHeaders !== 'function') return;

      if (!globalThis.__msYtRefererState) {
        globalThis.__msYtRefererState = { active: true, registered: false, filterVersion: 0 };
      }
      globalThis.__msYtRefererState.active = true;

      if (!globalThis.__msYtRefererState.registered || globalThis.__msYtRefererState.filterVersion !== 3) {
        ses.webRequest.onBeforeSendHeaders(
          {
            urls: [
              '*://www.youtube.com/embed/*',
              '*://www.youtube-nocookie.com/embed/*',
              '*://*.youtube.com/youtubei/*',
            ],
          },
          (details, callback) => {
            const headers = Object.assign({}, details.requestHeaders || {});
            const reqUrl = String(details.url || '');
            // Strict Ghost Privacy: strip ANY cookies on youtube-nocookie.com embeds so Google never links sessions
            if (reqUrl.includes('youtube-nocookie.com/embed/')) {
              delete headers.Cookie;
              delete headers.cookie;
            }
            if (globalThis.__msYtRefererState && globalThis.__msYtRefererState.active) {
              const ref = headers.Referer || headers.referer || '';
              if (!ref || ref.startsWith('app://') || ref.startsWith('file://')) {
                let targetOrigin = 'https://www.youtube.com';
                try {
                  targetOrigin = new URL(reqUrl).origin;
                } catch (_err) {
                  // fallback
                }
                headers.Referer = `${targetOrigin}/`;
                headers.Origin = targetOrigin;
              }
            }
            callback({ requestHeaders: headers });
          }
        );
        globalThis.__msYtRefererState.registered = true;
        globalThis.__msYtRefererState.filterVersion = 3;
      }
    } catch (_err) {
      // Desktop Electron only
    }
  }

  _removeYouTubeRefererFix() {
    if (globalThis.__msYtRefererState) {
      globalThis.__msYtRefererState.active = false;
    }
  }

  async clearYouTubeCookies() {
    try {
      const { remote } = getElectronRemoteSafe();
      const ses = remote && remote.session && remote.session.defaultSession;
      if (!ses) {
        new obsidian.Notice('데스크톱 Electron 환경에서만 쿠키 정리가 가능합니다.');
        return;
      }
      await ses.clearStorageData({ origin: 'https://www.youtube.com', storages: ['cookies', 'cachestorage'] });
      await ses.clearStorageData({ origin: 'https://www.youtube-nocookie.com', storages: ['cookies', 'cachestorage'] });
      new obsidian.Notice('YouTube 쿠키·임베드 캐시 초기화 완료 — 영상을 다시 열어보세요.');
    } catch (_err) {
      new obsidian.Notice('YouTube 쿠키 초기화에 실패했습니다.');
    }
  }

  getActivePlayerView() {
    const activeLeaf = this.app && this.app.workspace && this.app.workspace.activeLeaf;
    if (activeLeaf && activeLeaf.view instanceof MediaStudioView) {
      this._lastFocusedPlayerView = activeLeaf.view;
      return activeLeaf.view;
    }
    const leaves = this.app.workspace.getLeavesOfType(VIEW_TYPE_MEDIA_STUDIO);
    if (this._lastFocusedPlayerView) {
      for (const leaf of leaves) {
        if (leaf && leaf.view === this._lastFocusedPlayerView) return leaf.view;
      }
    }
    for (const leaf of leaves) {
      if (leaf && leaf.view instanceof MediaStudioView) return leaf.view;
    }
    return null;
  }

  async createNewMediaTab(activate) {
    this._cleanupOrphanMediaLeaves();
    const leaf = this.app.workspace.getLeaf('tab');
    const shouldActivate = activate !== false;
    await leaf.setViewState({ type: VIEW_TYPE_MEDIA_STUDIO, active: shouldActivate });
    if (shouldActivate) {
      this.app.workspace.revealLeaf(leaf);
    }
    const view = leaf.view;
    if (view instanceof MediaStudioView) {
      this._lastFocusedPlayerView = view;
      return view;
    }
    return null;
  }

  async openFeedItemInNewTab(item) {
    if (!item || !item.url) return null;
    const view = await this.createNewMediaTab(true);
    if (!view) return null;
    view.activePlaylistId = null;
    await view.playFeedItem(item);
    return view;
  }

  async openPlaylistItemInNewTab(playlist, item) {
    if (!playlist || !item || !item.url) return null;
    const view = await this.createNewMediaTab(true);
    if (!view) return null;
    await view.playPlaylistItem(playlist, item);
    return view;
  }

  async openHubInNewTab(scope) {
    const s = scope || {};
    const view = await this.createNewMediaTab(true);
    if (!view) return null;
    if (s.hubTab) view.hubTab = s.hubTab;
    view.selectedFolder = s.selectedFolder || 'all';
    view.selectedChannelKey = s.selectedChannelKey || null;
    if (view.hubTab === 'playlists') {
      ensurePlaylistsInitialized(this.settings, this.rssBridge.items);
      view.selectedPlaylistId =
        s.selectedPlaylistId ||
        view.selectedPlaylistId ||
        (this.settings.playlists.length > 0 ? this.settings.playlists[0].id : null);
    }
    view.visibleLimit = PAGE_SIZE;
    view._lastHubScrollTop = 0;
    view._syncTabButtonsUi();
    view.showHubMode(true);
    view._renderSidebarChannels();
    view._renderVideoGrid();
    view._pushNavSnapshot();
    if (s.refreshChannel) {
      view.setStatusText(`${s.refreshChannel.title} 최신 피드 확인 중...`);
      this.rssBridge
        .refreshSingleChannelLive(s.refreshChannel)
        .then((fetched) => {
          view.setStatusText(`${s.refreshChannel.title} · 최신 ${fetched}건`);
          view._renderSidebarChannels();
          if (view.viewMode === 'hub') view._renderVideoGrid();
        })
        .catch(() => {});
    }
    return view;
  }

  async openMediaStudioHub(focusSearch) {
    this._cleanupOrphanMediaLeaves();
    const existing = this.getActivePlayerView();
    if (existing) {
      this.app.workspace.revealLeaf(existing.leaf);
      existing.navigateToHub();
      await existing.ensureRssLoaded(false);
      if (focusSearch) existing.focusSearchInput();
      return existing;
    }
    const leaf = this.app.workspace.getLeaf('tab');
    await leaf.setViewState({ type: VIEW_TYPE_MEDIA_STUDIO, active: true });
    this.app.workspace.revealLeaf(leaf);
    const view = leaf.view;
    if (view instanceof MediaStudioView) {
      view.showHubMode(true);
      if (focusSearch) view.focusSearchInput();
    }
    return view;
  }

  async ensurePlayerView(preferRightSidebar) {
    this._cleanupOrphanMediaLeaves();
    const existing = this.getActivePlayerView();
    if (existing) {
      this.app.workspace.revealLeaf(existing.leaf);
      return existing;
    }
    const leaf = preferRightSidebar
      ? this.app.workspace.getRightLeaf(false) || this.app.workspace.getLeaf('split', 'vertical')
      : this.app.workspace.getLeaf('tab');
    await leaf.setViewState({ type: VIEW_TYPE_MEDIA_STUDIO, active: true });
    this.app.workspace.revealLeaf(leaf);
    return leaf.view;
  }

  async dockCurrentVideoToRightSidebar() {
    const cur = this.getActivePlayerView();
    const src = cur && cur.mediaSource;
    const t = cur ? cur.currentTime : 0;
    const playing = cur ? cur.isPlaying : true;
    const activePl = cur ? cur.activePlaylistId : null;
    const rightLeaf = this.app.workspace.getRightLeaf(false);
    if (!rightLeaf) return;
    if (cur && cur.leaf !== rightLeaf) {
      cur.leaf.detach();
    }
    await rightLeaf.setViewState({ type: VIEW_TYPE_MEDIA_STUDIO, active: true });
    this.app.workspace.revealLeaf(rightLeaf);
    if (rightLeaf.view instanceof MediaStudioView && src) {
      rightLeaf.view.activePlaylistId = activePl;
      await rightLeaf.view.loadMedia(src, t, playing);
    }
  }

  openUrlModal() {
    new QuickUrlModal(this.app, this).open();
  }

  rememberRecentMedia(source) {
    if (!source || source.kind === 'local') return;
    const list = Array.isArray(this.settings.recentMedia) ? this.settings.recentMedia : [];
    const entry = {
      kind: source.kind,
      platformLabel: source.platformLabel || '',
      title: source.title || '',
      channelTitle: source.channelTitle || '',
      thumbnail: source.thumbnail || '',
      videoId: source.videoId || '',
      videoNo: source.videoNo || '',
      clipUid: source.clipUid || '',
      channelId: source.channelId || '',
      bvid: source.bvid || '',
      url: source.url || '',
      watchedAtMs: Date.now(),
    };
    const key = entry.videoId || entry.videoNo || entry.clipUid || entry.channelId || entry.bvid || entry.url;
    const filtered = list.filter(
      (x) => x && x.kind !== 'local' && (x.videoId || x.videoNo || x.clipUid || x.channelId || x.bvid || x.url) !== key
    );
    filtered.unshift(entry);
    this.settings.recentMedia = filtered.slice(0, 40);
    if (typeof document === 'undefined' || !document.fullscreenElement) {
      this.scheduleSaveSettings();
    }
  }

  removeRecentMediaItem(urlOrId) {
    if (!urlOrId || !Array.isArray(this.settings.recentMedia)) return false;
    const before = this.settings.recentMedia.length;
    this.settings.recentMedia = this.settings.recentMedia.filter(
      (x) => x && x.url !== urlOrId && `recent:${x.url || x.videoId || x.videoNo || x.channelId}` !== urlOrId
    );
    if (this.settings.recentMedia.length !== before) {
      this.scheduleSaveSettings();
      return true;
    }
    return false;
  }

  clearAllRecentMedia() {
    this.settings.recentMedia = [];
    this.scheduleSaveSettings();
  }

  async openMediaFromRaw(rawTarget, startSeconds, endSeconds, preferRightSidebar, forceNewTab) {
    const clean = unwrapFrontmatterMediaValue(rawTarget);
    if (!clean) return false;

    const platform = parseOnlineVideoPlatform(clean);
    if (!platform) {
      new obsidian.Notice('지원되는 온라인 영상 URL이 아닙니다 (YouTube · Twitch · Vimeo · Bilibili · HLS · 웹 영상 URL).');
      return false;
    }

    const view = forceNewTab
      ? await this.createNewMediaTab(true)
      : await this.ensurePlayerView(Boolean(preferRightSidebar));
    if (!view) return false;
    await view.loadMedia(platform, startSeconds, true, endSeconds);
    return true;
  }

  async handleMediaStudioProtocol(params) {
    const p = params && typeof params === 'object' ? params : {};
    const kind = String(p.kind || '').trim().toLowerCase();
    const id = String(p.id || '').trim();
    let rawUrl = String(p.url || '').trim();
    if (!rawUrl && kind && id) {
      if (kind === 'youtube') rawUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(id)}`;
    }
    const clean = unwrapFrontmatterMediaValue(rawUrl);
    if (!clean) {
      await this.openMediaStudioHub();
      return false;
    }
    const platform = parseOnlineVideoPlatform(clean);
    if (!platform) {
      new obsidian.Notice('지원되는 온라인 영상 URL이 아닙니다.');
      return false;
    }
    if (p.title) platform.title = String(p.title).trim().slice(0, 140);
    if (p.channel) platform.channelTitle = String(p.channel).trim().slice(0, 80);
    if (p.thumb) platform.thumbnail = String(p.thumb).trim();

    const startSec = Number.isFinite(Number(p.t)) && Number(p.t) > 0 ? Math.floor(Number(p.t)) : -1;
    const view = await this.ensurePlayerView(false);
    if (!view) return false;
    await view.loadMedia(platform, startSec, true, null);
    return true;
  }

  async getActiveNoteVideoUrls() {
    const mdView = this._getTargetMarkdownEditor();
    const file = (mdView && mdView.file) || this.app.workspace.getActiveFile();
    if (!file) return [];
    const out = [];
    const seen = new Set();
    const cache = this.app.metadataCache.getFileCache(file);
    const fmRaw = resolveFrontmatterMediaRaw(cache && cache.frontmatter);
    if (fmRaw) {
      const p = parseOnlineVideoPlatform(fmRaw);
      if (p) {
        if (cache && cache.frontmatter && cache.frontmatter.title) {
          p.title = String(cache.frontmatter.title);
        }
        const k = p.videoId || p.videoNo || p.clipUid || p.channelId || p.bvid || p.url;
        seen.add(k);
        out.push(p);
      }
    }
    try {
      const body = await this.app.vault.cachedRead(file);
      for (const p of extractVideoUrlsFromMarkdown(body)) {
        const k = p.videoId || p.videoNo || p.clipUid || p.channelId || p.bvid || p.url;
        if (!seen.has(k)) {
          seen.add(k);
          out.push(p);
        }
      }
    } catch (_err) {
      // ignore
    }
    return out;
  }

  async openActiveNoteMedia() {
    const mdView = this._getTargetMarkdownEditor();
    const file = (mdView && mdView.file) || this.app.workspace.getActiveFile();
    if (!file) {
      new obsidian.Notice('활성 노트가 없습니다.');
      return;
    }
    const cache = this.app.metadataCache.getFileCache(file);
    const fmRaw = resolveFrontmatterMediaRaw(cache && cache.frontmatter);
    if (fmRaw) {
      await this.openMediaFromRaw(fmRaw, -1, null, true);
      return;
    }
    const bodyVideos = await this.getActiveNoteVideoUrls();
    if (bodyVideos.length > 0) {
      await this.openMediaFromRaw(bodyVideos[0].url, -1, null, true);
      return;
    }
    new obsidian.Notice('현재 노트에 연결된 온라인 영상 링크가 없습니다.');
  }

  async createMediaNoteAndPlay(rawUrl) {
    const clean = unwrapFrontmatterMediaValue(rawUrl);
    if (!parseOnlineVideoPlatform(clean)) {
      new obsidian.Notice('지원되는 온라인 영상 URL을 입력해주세요.');
      return;
    }
    const hasRaw = false;
    const info = buildMediaNoteTargetPath(clean, hasRaw, Date.now());
    await this._ensureFolderPath(info.dir);

    let file = this.app.vault.getAbstractFileByPath(info.path);
    if (!file) {
      const content = buildMediaNoteContent(clean, info.slug, new Date().toISOString());
      file = await this.app.vault.create(info.path, content);
    }
    if (file instanceof obsidian.TFile) {
      await this.app.workspace.getLeaf(false).openFile(file);
    }
    await this.openMediaFromRaw(clean, 0, null, true);
  }

  async _ensureFolderPath(folderPath) {
    const parts = String(folderPath || '')
      .replace(/\\/g, '/')
      .split('/')
      .filter(Boolean);
    let cur = '';
    for (const part of parts) {
      cur = cur ? `${cur}/${part}` : part;
      if (!(await this.app.vault.adapter.exists(cur))) {
        await this.app.vault.adapter.mkdir(cur);
      }
    }
  }

  togglePlayPauseAny() {
    const view = this.getActivePlayerView();
    if (view && view.mediaSource) {
      view.togglePlayPause();
    }
  }

  seekRelativeAny(delta) {
    const view = this.getActivePlayerView();
    if (view && view.mediaSource) {
      view.seekRelative(delta);
    }
  }

  adjustSpeed(delta) {
    const view = this.getActivePlayerView();
    if (view && view.mediaSource) {
      view.setSpeed((view.speed || 1) + delta);
      new obsidian.Notice(`재생 배속: ${view.ytIframe ? Math.min(2, view.speed) : view.speed}x`);
    }
  }

  setSpeedAny(rate) {
    const view = this.getActivePlayerView();
    if (view && view.mediaSource) {
      view.setSpeed(rate);
      new obsidian.Notice(`재생 배속: ${view.ytIframe ? Math.min(2, view.speed) : view.speed}x`);
    }
  }

  _getTargetMarkdownEditor() {
    const activeView = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
    if (activeView && activeView.editor) return activeView;
    if (
      this._lastMarkdownLeaf &&
      this._lastMarkdownLeaf.view instanceof obsidian.MarkdownView &&
      this._lastMarkdownLeaf.view.editor
    ) {
      return this._lastMarkdownLeaf.view;
    }
    const leaves = this.app.workspace.getLeavesOfType('markdown');
    for (const l of leaves) {
      if (l && l.view && l.view.editor) return l.view;
    }
    return null;
  }

  insertTextAtCursor(text) {
    const mdView = this._getTargetMarkdownEditor();
    if (!mdView || !mdView.editor) {
      new obsidian.Notice('열려 있는 마크다운 노트가 없습니다.');
      return false;
    }
    const ed = mdView.editor;
    const hasSel = typeof ed.somethingSelected === 'function' ? ed.somethingSelected() : Boolean(ed.getSelection());
    const cur = ed.getCursor();
    const lineText = typeof ed.getLine === 'function' ? ed.getLine(cur.line) : '';
    const finalInsert = computeCursorInsertion(lineText, cur.ch, text, hasSel);

    if (typeof ed.replaceSelection === 'function') {
      ed.replaceSelection(finalInsert);
    } else {
      ed.replaceRange(finalInsert, cur);
    }
    if (typeof ed.focus === 'function') {
      ed.focus();
    }
    return true;
  }

  insertTimestampIntoActiveNote(pauseAfter) {
    const view = this.getActivePlayerView();
    if (view && view.mediaSource) {
      if (pauseAfter) view.pause();
      const sec = view.mediaEl ? view.mediaEl.currentTime || view.currentTime : view.currentTime;
      const md = buildTimestampMarkdown(view.mediaSource, sec, this.settings);
      this.insertTextAtCursor(md);
      return;
    }
    new obsidian.Notice('재생 중인 온라인 영상이 없습니다. Ctrl+Y로 Media Studio를 열어주세요.');
  }

  async captureFrameScreenshot() {
    const view = this.getActivePlayerView();
    if (!view || !view.mediaSource) {
      new obsidian.Notice('캡처할 활성 미디어 플레이어가 없습니다.');
      return;
    }

    let pngBytes = null;
    if (view.mediaEl && view.mediaEl.tagName === 'VIDEO' && view.mediaEl.videoWidth > 0) {
      try {
        const canvas = document.createElement('canvas');
        canvas.width = view.mediaEl.videoWidth;
        canvas.height = view.mediaEl.videoHeight;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(view.mediaEl, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
        if (blob) pngBytes = new Uint8Array(await blob.arrayBuffer());
      } catch (_err) {
        // fallback below
      }
    }

    if (!pngBytes || pngBytes.byteLength === 0) {
      const targetEl = view.ytIframe || view.embedIframe || view.mediaEl;
      const { remote } = getElectronRemoteSafe();
      const win = remote && typeof remote.getCurrentWindow === 'function' ? remote.getCurrentWindow() : null;
      if (targetEl && win && win.webContents && typeof win.webContents.capturePage === 'function') {
        const rect = targetEl.getBoundingClientRect();
        if (rect.width > 20 && rect.height > 20) {
          const img = await win.webContents.capturePage({
            x: Math.max(0, Math.round(rect.left)),
            y: Math.max(0, Math.round(rect.top)),
            width: Math.round(rect.width),
            height: Math.round(rect.height),
          });
          pngBytes = new Uint8Array(img.toPNG());
        }
      }
    }

    if (!pngBytes || pngBytes.byteLength === 0) {
      new obsidian.Notice('현재 프레임 스크린샷 캡처에 실패했습니다.');
      return;
    }

    const sec = Math.floor(view.mediaEl ? view.mediaEl.currentTime || view.currentTime : view.currentTime || 0);
    const tsTag = formatSecondsToTimestamp(sec).replace(/:/g, '-');
    const slug = (view.mediaSource.videoId || view.mediaSource.videoNo || view.mediaSource.title || 'video')
      .replace(/[^a-zA-Z0-9가-힣_-]+/g, '_')
      .slice(0, 32);
    const fname = `media_shot_${slug}_${tsTag}_${Date.now() % 10000}.png`;
    const folder = resolveScreenshotFolder(this.settings.screenshotFolder);
    const outPath = `${folder}/${fname}`;

    await this._ensureFolderPath(folder);
    await this.app.vault.adapter.writeBinary(outPath, pngBytes.buffer);
    const tsMd = buildTimestampMarkdown(view.mediaSource, sec, { ...this.settings, timestampOffsetSeconds: 0 }).trim();
    this.insertTextAtCursor(`\n${tsMd}\n![[${fname}]]\n`);
    new obsidian.Notice(`스크린샷 저장 및 삽입 완료: ${outPath}`);
  }

  _extractHrefFromEvent(evt) {
    const rawTarget = evt.target;
    let target =
      rawTarget && typeof Element !== 'undefined' && rawTarget instanceof Element ? rawTarget : null;
    if (target && target.shadowRoot && typeof evt.composedPath === 'function') {
      const p = evt.composedPath();
      target = p.find((n) => typeof Element !== 'undefined' && n instanceof Element) || target;
    }
    if (!target || typeof target.closest !== 'function') return null;

    const link = target.closest('a[href]');
    if (link) {
      return (
        link.getAttribute('href') ||
        link.getAttribute('data-href') ||
        link.getAttribute('aria-label') ||
        link.href ||
        null
      );
    }

    const cmLink = target.closest('.cm-link, .cm-url, .cm-underline, .cm-hmd-barelink');
    if (cmLink && target.closest('.markdown-source-view')) {
      const mdView = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
      const ed = mdView && mdView.editor;
      const cm = ed && ed.cm;
      if (cm && typeof cm.posAtCoords === 'function' && cm.state && cm.state.doc) {
        const offset = cm.posAtCoords({ x: evt.clientX, y: evt.clientY });
        if (typeof offset === 'number' && offset >= 0) {
          const lineObj = cm.state.doc.lineAt(offset);
          const ch = offset - lineObj.from;
          const extracted = extractMarkdownLinkAtColumn(lineObj.text, ch);
          if (extracted) return extracted;
        }
      }
      const rawAttr = cmLink.getAttribute('data-href') || cmLink.getAttribute('href') || cmLink.textContent || '';
      if (parseMediaTimestampLink(rawAttr)) return rawAttr;
    }

    return null;
  }

  _seekInlineYouTubeIfPresent(scope, videoId, seconds) {
    const iframes = queryDeepAll(scope || document, 'iframe').filter(
      (ifr) => !isManagedByMediaStudio(ifr) && extractYouTubeVideoId(ifr.getAttribute('src') || ifr.src || '') === videoId
    );
    if (iframes.length === 0) return false;
    const iframe = iframes[0];
    try {
      if (iframe.contentWindow) {
        const send = () => {
          iframe.contentWindow.postMessage(
            JSON.stringify({ event: 'command', func: 'seekTo', args: [seconds, true] }),
            '*'
          );
          iframe.contentWindow.postMessage(JSON.stringify({ event: 'command', func: 'playVideo', args: [] }), '*');
        };
        send();
        window.setTimeout(send, 120);
      }
      const rawSrc = iframe.getAttribute('src') || iframe.src || '';
      if (rawSrc && !rawSrc.includes('enablejsapi=1')) {
        const u = new URL(rawSrc, window.location.href);
        u.searchParams.set('start', String(Math.max(0, Math.floor(seconds))));
        u.searchParams.set('autoplay', '1');
        u.searchParams.set('enablejsapi', '1');
        iframe.setAttribute('src', u.toString());
      }
      return true;
    } catch (_err) {
      return false;
    }
  }

  _isSameLoadedMedia(view, parsed) {
    if (!view || !view.mediaSource || !parsed) return false;
    return computeMediaIdentityKey(view.mediaSource) === computeMediaIdentityKey(parsed);
  }

  _handleGlobalTimestampClick(evt, isEarlyPointer) {
    if (Date.now() < this._blockedClickUntil) {
      if (!isEarlyPointer) {
        evt.preventDefault();
        evt.stopPropagation();
      }
      return;
    }
    if (evt.defaultPrevented || evt.button !== 0 || evt.ctrlKey || evt.metaKey || evt.altKey || evt.shiftKey) return;

    // <0.01ms fast-exit guard so normal Obsidian clicks never walk CM6 lines!
    const t = evt.target;
    if (!t || (typeof Element !== 'undefined' && !(t instanceof Element))) return;
    if (
      !t.shadowRoot &&
      typeof t.closest === 'function' &&
      !t.closest('a, .cm-link, .cm-url, .cm-underline, .cm-hmd-barelink, .external-link')
    ) {
      return;
    }

    const rawHref = this._extractHrefFromEvent(evt);
    if (!rawHref) return;
    const parsed = parseMediaTimestampLink(rawHref);
    if (!parsed) return;

    evt.preventDefault();
    evt.stopPropagation();
    if (typeof evt.stopImmediatePropagation === 'function') {
      evt.stopImmediatePropagation();
    }
    this._blockedClickUntil = Date.now() + 450;

    if (parsed.kind === 'youtube' && parsed.endSeconds === null) {
      const targetEl = evt.target && typeof evt.target.closest === 'function' ? evt.target : null;
      const scope = (targetEl && targetEl.closest('.workspace-leaf-content')) || document;
      if (this._seekInlineYouTubeIfPresent(scope, parsed.videoId, parsed.seconds)) {
        return;
      }
    }

    const view = this.getActivePlayerView();
    if (parsed.kind === 'relative' && view && view.mediaSource) {
      view.navigateToWatchCurrent();
      view.seekTo(parsed.seconds, true);
      return;
    }
    if (this._isSameLoadedMedia(view, parsed) && parsed.endSeconds === null) {
      view.navigateToWatchCurrent();
      view.seekTo(parsed.seconds, true);
      return;
    }

    this.openMediaFromRaw(parsed.rawUrl || parsed.url, parsed.seconds, parsed.endSeconds, true);
  }

  _syncMediaBanner(file, mdView) {
    window.setTimeout(() => {
      const view = mdView || this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
      if (!view || !view.containerEl) return;
      const container = view.containerEl.querySelector('.view-content');
      if (!container) return;

      const existing = container.querySelector('.ms-note-banner');
      if (!file || !(file instanceof obsidian.TFile) || file.extension !== 'md') {
        if (existing) existing.remove();
        return;
      }
      if (!view.file || view.file.path !== file.path) return;
      if (this._dismissedBannerFiles.has(file.path)) {
        if (existing) existing.remove();
        return;
      }

      const cache = this.app.metadataCache.getFileCache(file);
      const fmRaw = resolveFrontmatterMediaRaw(cache && cache.frontmatter);
      if (!fmRaw) {
        if (existing) existing.remove();
        return;
      }

      if (existing && existing.dataset.msFile === file.path && existing.dataset.msMedia === fmRaw) {
        return;
      }
      if (existing) existing.remove();

      const platform = parseOnlineVideoPlatform(fmRaw);
      const badge = (platform && platform.platformLabel) || 'VIDEO';

      const banner = document.createElement('div');
      banner.className = 'ms-note-banner';
      banner.dataset.msFile = file.path;
      banner.dataset.msMedia = fmRaw;
      banner.createSpan({ cls: 'ms-platform-badge', text: badge });
      banner.createSpan({ cls: 'ms-banner-label', text: fmRaw.slice(0, 72) });

      const actWrap = banner.createDiv({ cls: 'ms-top-actions' });
      const btn = actWrap.createEl('button', { cls: 'ms-btn is-active', text: 'Media Studio로 재생' });
      btn.setAttribute('title', '재생 (Ctrl+클릭: 새 탭)');
      btn.addEventListener('click', (evt) => this.openMediaFromRaw(fmRaw, -1, null, !shouldOpenInNewTab(evt), shouldOpenInNewTab(evt)));
      btn.addEventListener('auxclick', (evt) => {
        if (evt.button === 1) {
          evt.preventDefault();
          this.openMediaFromRaw(fmRaw, -1, null, false, true);
        }
      });

      const closeBtn = actWrap.createEl('button', { cls: 'ms-btn', text: '닫기' });
      closeBtn.addEventListener('click', () => {
        this._dismissedBannerFiles.add(file.path);
        banner.remove();
      });

      container.prepend(banner);
    }, 80);
  }
}

MediaStudioPlugin._internals = {
  VIEW_TYPE_MEDIA_STUDIO,
  SPEED_PRESETS,
  DEFAULT_SCREENSHOT_FOLDER,
  DEFAULT_SETTINGS,
  extractYouTubeVideoId,
  parseOnlineVideoPlatform,
  classifyRssFeedPlatform,
  parseOpmlFeeds,
  parseYouTubeAtomXml,
  parseRssXmlItems,
  normalizeRssVideoItem,
  filterAndSortFeedVideos,
  msSetSearchAliasGroups,
  msNormalizeSearchText,
  msKanaToRomaji,
  msSearchTextMatches,
  MediaStudioView,
  formatRelativeDateKo,
  parseTimeRange,
  parseTimeToSeconds,
  formatSecondsToTimestamp,
  parseMediaTimestampLink,
  extractMarkdownLinkAtColumn,
  extractVideoUrlsFromMarkdown,
  unwrapFrontmatterMediaValue,
  resolveFrontmatterMediaRaw,
  loadLocalHlsConstructor,
  VodHlsEngine,
  pickPreferredTrack,
  parseHlsAttributeList,
  parseHlsMasterVariants,
  parseHlsMediaPlaylist,
  buildYouTubeEmbedUrl,
  buildPlatformEmbedUrl,
  buildTimestampMarkdown,
  computeResumeSeconds,
  shouldLoopBackToA,
  resolveScreenshotFolder,
  buildMediaNoteTargetPath,
  buildMediaNoteContent,
  computeCursorInsertion,
  normalizePlaylistMediaEntry,
  ensurePlaylistsInitialized,
  createPlaylist,
  renamePlaylist,
  deletePlaylist,
  isVideoInPlaylist,
  toggleVideoInPlaylist,
  removeVideoFromPlaylist,
  MediaNavHistory,
  resolveMediaChannelContext,
  CmafHlsLiveEngine,
  computeChannelAvatarVisual,
  formatCompactCount,
  isRawYouTubeChannelId,
  isLowQualityChannelSlug,
  resolvePreferredChannelTitle,
  formatSidebarFolderLabel,
  normalizeRecentMediaEntry,
  dedupeRecentMediaItems,
  fixThumbnailUrl,
  queryDeepAll,
  resolveYouTubeShortcutAction,
  shouldOpenInNewTab,
  isManagedByMediaStudio,
  SMART_FEED_VAULT_PATH,
  WATCH_EVENTS_VAULT_PATH,
  GHOST_RECOMMENDER_PY_REL,
  normalizeGhostSmartItem,
  filterSmartAlgorithmItems,
  buildGhostPrivacyTooltip,
};

module.exports = MediaStudioPlugin;

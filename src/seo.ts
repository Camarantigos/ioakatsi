import type { HeadTag } from '@solidjs/web';
import type { Page } from './content';
import { youtubeId } from './content';
import { SITE } from './site';

/** "13/9/2011" -> "2011-09-13", "2012" -> "2012"; month-only forms ("11ος/2010") -> "2010-11". */
export function isoDate(label?: string) {
  if (!label) return undefined;
  let m = label.match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/);
  if (m) {
    const y = m[3].length === 2 ? '20' + m[3] : m[3];
    return `${y}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`;
  }
  if ((m = label.match(/^(\d{1,2})ος\/(\d{4})$/))) return `${m[2]}-${m[1].padStart(2, '0')}`;
  return label.match(/^\d{4}/)?.[0];
}

export function headTags(page: Page): HeadTag[] {
  const url = SITE.url + encodeURI(page.path);
  const home = page.path === '/';
  const title = home ? SITE.name : `${page.title} | ${SITE.name}`;
  const vid = page.youtube[0] && youtubeId(page.youtube[0]);
  const image = page.image ?? (vid ? `https://i.ytimg.com/vi/${vid}/hqdefault.jpg` : SITE.logo);
  const imageUrl = image.startsWith('http') ? image : SITE.url + encodeURI(image);
  const ld = home
    ? { '@context': 'https://schema.org', '@type': 'Person', name: SITE.name, url: SITE.url, email: SITE.email }
    : {
        '@context': 'https://schema.org',
        '@type': vid && !page.pdf ? 'MusicRecording' : 'CreativeWork',
        name: page.title,
        url,
        inLanguage: 'el',
        author: { '@type': 'Person', name: SITE.name, url: SITE.url },
        ...(isoDate(page.date) && { datePublished: isoDate(page.date) }),
        ...(page.description && { description: page.description }),
      };
  return [
    { tag: 'title', props: { children: title } },
    { tag: 'meta', props: { name: 'description', content: page.description ?? '' } },
    { tag: 'link', props: { rel: 'canonical', href: url } },
    { tag: 'meta', props: { property: 'og:type', content: home ? 'website' : 'article' } },
    { tag: 'meta', props: { property: 'og:title', content: page.title || SITE.name } },
    { tag: 'meta', props: { property: 'og:url', content: url } },
    { tag: 'meta', props: { property: 'og:image', content: imageUrl } },
    { tag: 'meta', props: { property: 'og:locale', content: 'el_GR' } },
    { tag: 'meta', props: { property: 'og:site_name', content: SITE.name } },
    { tag: 'script', props: { type: 'application/ld+json', children: JSON.stringify(ld) } },
  ];
}

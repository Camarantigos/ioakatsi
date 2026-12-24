import { createMemo, For, Loading, Show } from 'solid-js';
import { useHead } from '@solidjs/web';
import { createRouter, useLocation } from '@solidjs/router';
import { loadPage, normalizePath, type Page } from './content';
import { MENU, SITE } from './site';
import { YouTube } from './YouTube';
import { headTags } from './seo';

// One catch-all route: the URL picks the .md file (see content.ts).
const Router = createRouter({ routes: [{ path: '*rest', component: PageRoute }] });

export default function App() {
  return (
    <Router>
      {props => (
        <div class="wrapper">
          <header class="site-header">
            <nav aria-label="Κύριο μενού">
              <ul>
                <For each={MENU}>{item => <li><a href={item.path}>{item.title}</a></li>}</For>
              </ul>
            </nav>
          </header>
          <main>{props.children}</main>
          <footer class="copyright">
            ΓΙΑΝΝΗΣ ΚΑΤΣΙΛΑΜΠΡΟΣ © {new Date().getFullYear()} · <a href={`mailto:${SITE.email}`}>{SITE.email}</a>
          </footer>
        </div>
      )}
    </Router>
  );
}

function PageRoute() {
  const location = useLocation();
  const page = createMemo(() => loadPage(location.pathname));
  return (
    <Loading fallback={<p class="loading">…</p>}>
      <Show when={page()} fallback={<NotFound path={normalizePath(location.pathname)} />}>
        {p => <Article page={p()} />}
      </Show>
    </Loading>
  );
}

function Article(props: { page: Page }) {
  useHead(() => headTags(props.page));
  const ownTitle = () => /^\s*<h1/.test(props.page.html); // old pages carry their own styled <h1>
  return (
    <article class="page">
      <div class={['page-head', { 'with-title': !ownTitle() }]}>
        <img class="banner" src={SITE.logo} alt="" width="550" height="183" />
        <Show when={!ownTitle()}>
          <h1>{props.page.title}</h1>
          <Show when={props.page.date}>{d => <p class="date">{d()}</p>}</Show>
        </Show>
      </div>
      <div class="content" innerHTML={props.page.html} />
      <For each={props.page.youtube}>{url => <YouTube url={url} title={props.page.title} />}</For>
      <Show when={props.page.pdf}>
        {pdf => (
          <p class="button-wrap">
            <a class="button" href={pdf()} target="_blank" rel="noopener">Κατεβάστε το PDF</a>
          </p>
        )}
      </Show>
    </article>
  );
}

function NotFound(props: { path: string }) {
  useHead(() => [
    { tag: 'title', props: { children: `Η σελίδα δεν βρέθηκε | ${SITE.name}` } },
    { tag: 'meta', props: { name: 'robots', content: 'noindex' } },
  ]);
  return (
    <article class="page">
      <h1>Η σελίδα δεν βρέθηκε</h1>
      <p>Δεν υπάρχει σελίδα στη διεύθυνση {props.path}. <a href="/">Επιστροφή στην αρχική</a></p>
    </article>
  );
}

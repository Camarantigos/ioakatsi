import { createSignal, Show } from 'solid-js';
import { youtubeId } from './content';

/** Thumbnail first; the real player loads only when clicked, so pages with many videos stay fast. */
export function YouTube(props: { url: string; title: string }) {
  const [playing, setPlaying] = createSignal(false);
  const id = () => youtubeId(props.url);
  return (
    <Show when={id()} fallback={<p><a href={props.url} target="_blank" rel="noopener">{props.url}</a></p>}>
      {vid => (
        <div class="youtube">
          <Show
            when={playing()}
            fallback={
              <button type="button" class="yt-thumb" onClick={() => setPlaying(true)} aria-label={`Αναπαραγωγή: ${props.title}`}>
                <img src={`https://i.ytimg.com/vi/${vid()}/hqdefault.jpg`} alt="" loading="lazy" />
                <span class="yt-play" aria-hidden="true" />
              </button>
            }
          >
            <iframe
              src={`https://www.youtube-nocookie.com/embed/${vid()}?autoplay=1`}
              title={props.title}
              allow="autoplay; encrypted-media; picture-in-picture"
              allowfullscreen
            />
          </Show>
        </div>
      )}
    </Show>
  );
}

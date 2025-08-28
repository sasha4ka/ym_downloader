import asyncio
import dotenv
import logging
import os
from time import time
from yandex_music import ClientAsync, TrackShort, Track, Playlist, TracksList

from config import max_active_downloaders


dotenv.load_dotenv()
logging.getLogger().setLevel(logging.INFO)


def serialize_track(track: Track, original_index=None):
    artist = " ".join(list(map(lambda x: x.name, track.artists)))
    title = track.title
    if original_index:
        return "{}. {} - {}".format(original_index, artist, title)
    else:
        return "{} - {}".format(artist, title)


def serialize_playlist(playlist: Playlist):
    title = playlist.title
    count = playlist.track_count
    owner = playlist.owner.display_name
    return "{} - {} #{}".format(owner, title, str(count))


async def download_track(track: TrackShort | Track, dir="."):
    original_index = None
    try:
        if isinstance(track, TrackShort):
            original_index = track.original_index
            track = await track.fetch_track_async()

        serialized_track = serialize_track(track, original_index)
        filename = "{}.mp3".format(serialized_track)
        path = os.path.join(dir, filename)

        if os.path.exists(path):
            print(f"{serialized_track:<80} - Already downloaded")
            return

        await track.download_async(path)
        print(f"{serialized_track:<80} - Downloaded")

    except Exception as er:
        logging.exception(er)


async def download_track_wrapper(track_short: TrackShort, semaphore, dir="."):
    async with semaphore:
        await download_track(track_short, dir=dir)


async def download_tracklist(tracklist: TracksList, dir='.'):
    current_time = time()
    if not os.path.exists(dir):
        os.mkdir(dir)

    semaphore = asyncio.Semaphore(value=max_active_downloaders)
    tasks = []
    for track in tracklist:
        tasks.append(
            download_track_wrapper(track, semaphore, dir=dir)
        )

    await asyncio.gather(*tasks)

    print(f"finished in {time() - current_time:.2f} s")


async def main():
    client = ClientAsync(token=os.getenv("API_KEY"))
    await client.init()

    playlists = await client.users_playlists_list()
    print("Найдены плейлисты:")
    for i in range(len(playlists)):
        print(f"{i}. {serialize_playlist(playlists[i])}")

    i = None
    while True:
        try:
            i = input("Выберите плейлист для загрузки: ")
            i = int(i)
            break
        except ValueError:
            print("Введите число!")
            continue
    playlist: Playlist = playlists[i]

    print(f"Загрузка плейлиста {serialize_playlist(playlist)}...")
    track_list = await playlist.fetch_tracks_async()
    await download_tracklist(track_list, dir=playlist.title)

if __name__ == "__main__":
    asyncio.run(main())

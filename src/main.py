from pathlib import Path
import json

from ytmusicapi import YTMusic
from ytmusicapi.models.content.enums import LikeStatus


# ============================================================
# CONFIG
# ============================================================

AUTH_FILE = "../browser.json"
PROGRESS_FILE = "classification.json"

LIKED_MUSIC_ID = "LM"

PLAYLISTS = {
    "English": "PLDivzH2isNtc",
    "Hindi": "PLfc8WxFC1E3M",
    "Other": "PLW3fLZSd_gMw",
    "Disliked": "PLGBDOTwJBelM",
}


# ============================================================
# SETUP
# ============================================================

yt = YTMusic(AUTH_FILE)


# ============================================================
# HELPERS
# ============================================================

def load_progress():
    path = Path(PROGRESS_FILE)

    if not path.exists():
        return {}

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return {}

        return data

    except (json.JSONDecodeError, OSError):
        print("⚠ classification.json is invalid. Starting fresh.")
        return {}


def save_progress(progress):
    temp_file = Path(PROGRESS_FILE + ".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(progress, file, indent=2, ensure_ascii=False)

    temp_file.replace(PROGRESS_FILE)


def get_liked_songs():
    result = yt.get_liked_songs(limit=100)

    tracks = result.get("tracks", [])
    track_count = result.get("trackCount")

    print()
    print(f"YouTube Music count : {track_count}")
    print(f"API accessible      : {len(tracks)}")

    if track_count is not None and track_count != len(tracks):
        print("⚠ Warning: YouTube Music reports more songs than the API returned.")
        print("  Only API-visible songs will be processed.")

    return tracks


def find_song_in_playlist(playlist_id, video_id):
    tracks = yt.get_playlist(playlist_id, limit=None).get("tracks", [])

    for track in tracks:
        if track.get("videoId") == video_id:
            return track

    return None


# ============================================================
# CLASSIFICATION
# ============================================================

def classify_liked_music():
    print()
    print("========================================")
    print(" CLASSIFY LIKED MUSIC")
    print("========================================")

    songs = get_liked_songs()

    if not songs:
        print("No API-visible songs in Liked Music.")
        return

    progress = load_progress()

    print()
    print("E = English")
    print("H = Hindi")
    print("O = Other")
    print("S = Skip")
    print("Q = Quit and save")
    print()

    changed = False

    for song in songs:
        video_id = song.get("videoId")

        if not video_id:
            continue

        # Already classified
        if video_id in progress:
            continue

        title = song.get("title", "Unknown")
        artists = ", ".join(
            artist.get("name", "")
            for artist in song.get("artists", [])
            if artist.get("name")
        )

        print("----------------------------------------")
        print(f"Song   : {title}")
        print(f"Artist : {artists}")
        print()

        while True:
            choice = input("[E/H/O/S/Q] > ").strip().upper()

            if choice == "E":
                progress[video_id] = {
                    "title": title,
                    "classification": "English",
                }
                changed = True
                break

            elif choice == "H":
                progress[video_id] = {
                    "title": title,
                    "classification": "Hindi",
                }
                changed = True
                break

            elif choice == "O":
                progress[video_id] = {
                    "title": title,
                    "classification": "Other",
                }
                changed = True
                break

            elif choice == "S":
                progress[video_id] = {
                    "title": title,
                    "classification": "Skip",
                }
                changed = True
                break

            elif choice == "Q":
                save_progress(progress)
                print()
                print("✓ Progress saved.")
                return

            else:
                print("Invalid choice. Use E, H, O, S or Q.")

    if changed:
        save_progress(progress)

    print()
    print("✓ Classification complete.")


# ============================================================
# MOVE CLASSIFIED SONGS
# ============================================================

def move_classified_songs():
    print()
    print("========================================")
    print(" MOVE CLASSIFIED SONGS")
    print("========================================")

    progress = load_progress()

    if not progress:
        print("No classifications found.")
        print("Run 'Classify Liked Music' first.")
        return

    songs = get_liked_songs()

    if not songs:
        print("No API-visible songs in Liked Music.")
        return

    song_map = {
        song.get("videoId"): song
        for song in songs
        if song.get("videoId")
    }

    moved_count = 0
    failed_count = 0

    for video_id, info in progress.items():

        classification = info.get("classification")

        if classification not in ("English", "Hindi", "Other"):
            continue

        title = info.get("title", "Unknown")
        destination_id = PLAYLISTS[classification]

        print()
        print("----------------------------------------")
        print(title)
        print(f"→ {classification}", end=" ")

        # ----------------------------------------------------
        # Check if still present in Liked Music
        # ----------------------------------------------------

        if video_id not in song_map:
            print("[NOT IN LIKED MUSIC]")
            continue

        song = song_map[video_id]

        # ----------------------------------------------------
        # Add to destination
        # ----------------------------------------------------

        try:
            destination_song = find_song_in_playlist(
                destination_id,
                video_id
            )

            if destination_song:
                print("[ALREADY THERE]")
            else:
                yt.add_playlist_items(
                    destination_id,
                    [video_id],
                    duplicates=False
                )

                # Verify
                destination_song = find_song_in_playlist(
                    destination_id,
                    video_id
                )

                if destination_song:
                    print("[ADDED]")
                else:
                    print("✗ Could not verify destination.")
                    failed_count += 1
                    continue

        except Exception as error:
            print()
            print("✗ Could not add to destination.")
            print(error)
            failed_count += 1
            continue

        # ----------------------------------------------------
        # Remove Like from Liked Music
        # ----------------------------------------------------

        print("→ Removing Like from Liked Music...")

        try:
            yt.rate_song(
                video_id,
                LikeStatus.INDIFFERENT
            )
        except Exception as error:
            print("✗ Could not remove Like.")
            print(error)
            failed_count += 1
            continue

        # ----------------------------------------------------
        # Verify Like removal
        # ----------------------------------------------------

        try:
            updated_liked = yt.get_liked_songs(limit=100).get(
                "tracks",
                []
            )

            still_liked = any(
                track.get("videoId") == video_id
                for track in updated_liked
            )

            if still_liked:
                print("⚠ YouTube Music still reports this song in Liked Music.")
                print("  It may be a YouTube Music/API inconsistency.")
                failed_count += 1
                continue

        except Exception as error:
            print("⚠ Could not verify Like removal.")
            print(error)
            failed_count += 1
            continue

        print("✓ Like removed.")
        moved_count += 1

    print()
    print("========================================")
    print(f"Successfully processed : {moved_count}")
    print(f"Failed / unresolved    : {failed_count}")
    print("========================================")


# ============================================================
# DISLIKED SONGS
# ============================================================

def move_disliked_songs():
    print()
    print("========================================")
    print(" MOVE DISLIKED SONGS")
    print("========================================")

    sources = [
        ("Liked Music", LIKED_MUSIC_ID),
        ("English", PLAYLISTS["English"]),
        ("Hindi", PLAYLISTS["Hindi"]),
        ("Other", PLAYLISTS["Other"]),
    ]

    disliked_id = PLAYLISTS["Disliked"]

    found = {}

    # --------------------------------------------------------
    # Scan managed playlists
    # --------------------------------------------------------

    for source_name, source_id in sources:

        try:
            if source_id == LIKED_MUSIC_ID:
                tracks = yt.get_liked_songs(limit=100).get(
                    "tracks",
                    []
                )
            else:
                tracks = yt.get_playlist(
                    source_id,
                    limit=None
                ).get("tracks", [])

        except Exception as error:
            print()
            print(f"✗ Could not scan {source_name}.")
            print(error)
            continue

        for track in tracks:

            if track.get("likeStatus") != "DISLIKE":
                continue

            video_id = track.get("videoId")

            if not video_id:
                continue

            # Same video can theoretically exist in multiple
            # managed playlists. Keep all source occurrences.
            found.setdefault(video_id, []).append(
                (source_name, source_id, track)
            )

    if not found:
        print()
        print("No disliked songs found.")
        return

    print()
    print(f"Found {len(found)} disliked song(s).")

    moved_count = 0
    failed_count = 0

    # --------------------------------------------------------
    # Process each disliked song
    # --------------------------------------------------------

    for video_id, occurrences in found.items():

        track = occurrences[0][2]

        title = track.get("title", "Unknown")

        print()
        print("----------------------------------------")
        print(title)

        # ----------------------------------------------------
        # Add to Disliked playlist
        # ----------------------------------------------------

        try:
            already_there = find_song_in_playlist(
                disliked_id,
                video_id
            )

            if already_there:
                print("→ Disliked [ALREADY THERE]")
            else:
                yt.add_playlist_items(
                    disliked_id,
                    [video_id],
                    duplicates=False
                )

                # Verify
                already_there = find_song_in_playlist(
                    disliked_id,
                    video_id
                )

                if already_there:
                    print("→ Disliked [ADDED]")
                else:
                    print("✗ Could not verify Disliked playlist.")
                    failed_count += 1
                    continue

        except Exception as error:
            print("✗ Could not add to Disliked.")
            print(error)
            failed_count += 1
            continue

        # ----------------------------------------------------
        # Remove from source playlists
        # ----------------------------------------------------

        source_failed = False

        for source_name, source_id, source_track in occurrences:

            print(f"→ Removing from {source_name}...")

            if source_id == LIKED_MUSIC_ID:

                # For Liked Music, rate_song is the correct
                # documented removal mechanism.
                try:
                    yt.rate_song(
                        video_id,
                        LikeStatus.INDIFFERENT
                    )

                    # Verify
                    updated_liked = yt.get_liked_songs(
                        limit=100
                    ).get("tracks", [])

                    still_there = any(
                        x.get("videoId") == video_id
                        for x in updated_liked
                    )

                    if still_there:
                        print(
                            "⚠ Could not verify removal from "
                            "Liked Music."
                        )
                        source_failed = True
                    else:
                        print("✓ Removed from Liked Music.")

                except Exception as error:
                    print("✗ Could not remove Like.")
                    print(error)
                    source_failed = True

            else:

                set_video_id = source_track.get("setVideoId")

                if not set_video_id:
                    print(
                        "⚠ Missing setVideoId; cannot safely "
                        "remove playlist item."
                    )
                    source_failed = True
                    continue

                try:
                    yt.remove_playlist_items(
                        source_id,
                        [{
                            "videoId": video_id,
                            "setVideoId": set_video_id
                        }]
                    )

                    # Verify
                    remaining = yt.get_playlist(
                        source_id,
                        limit=None
                    ).get("tracks", [])

                    still_there = any(
                        x.get("videoId") == video_id
                        for x in remaining
                    )

                    if still_there:
                        print(
                            f"⚠ Could not verify removal from "
                            f"{source_name}."
                        )
                        source_failed = True
                    else:
                        print(f"✓ Removed from {source_name}.")

                except Exception as error:
                    print(f"✗ Could not remove from {source_name}.")
                    print(error)
                    source_failed = True

        if source_failed:
            failed_count += 1
        else:
            moved_count += 1

    print()
    print("========================================")
    print(f"Successfully processed : {moved_count}")
    print(f"Failed / unresolved    : {failed_count}")
    print("========================================")


# ============================================================
# RUN ALL
# ============================================================

def run_all():
    classify_liked_music()
    move_classified_songs()
    move_disliked_songs()


# ============================================================
# MENU
# ============================================================

def main():

    while True:

        print()
        print("========================================")
        print("       YOUTUBE MUSIC ORGANIZER")
        print("========================================")
        print("1. Classify Liked Music")
        print("2. Move classified songs")
        print("3. Move disliked songs")
        print("4. Run all")
        print("5. Exit")
        print("========================================")

        choice = input("Choose: ").strip()

        if choice == "1":
            classify_liked_music()

        elif choice == "2":
            move_classified_songs()

        elif choice == "3":
            move_disliked_songs()

        elif choice == "4":
            run_all()

        elif choice == "5":
            print("Bye.")
            break

        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()

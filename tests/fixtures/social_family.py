"""The synthetic social exports: a Facebook and an Instagram "Download your information" export for
the fixture family (Maria Costa and her circle), shaped as the maintainer's *Social Media Export —
Structure & Post Extraction Guide* describes them (Social, R1).

Everything is invented. Names are the fixture family's, with two invented friends (Beatriz Lima,
Carlos Mendes); IP addresses are from the documentation ranges (RFC 5737); places are real towns
with rounded coordinates. Pictures are small, valid images made here; the one video is made with
ffmpeg when it is installed (else a few bytes that only look like an MP4).

Like the real exports: times are Unix seconds; every human-readable text is double-encoded (UTF-8
bytes read as latin-1); `uri` values are relative to the export's top folder.

`build_social_family(out)` writes them all and returns where they are and what they hold
(`Held`), so tests compare with what was built rather than with numbers copied into them.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fixtures import family
from fixtures.builders.meta import _instagram, _messenger, mojibake

OWNER = family.OWNER.name  # Maria Costa
#: Friends who are not in the rest of the fixture family (no identity matches them).
BEATRIZ = "Beatriz Lima"
CARLOS = "Carlos Mendes"
#: The album whose name has an apostrophe and accents.
JOAO_ALBUM = "João's 40th Aniversário"


@dataclass(frozen=True)
class Held:
    """What one export holds, as the readers should find it."""

    posts: int  # posts kept (D2)
    left_out: dict[str, int]  # posts left out, by kind: status, link, reshare, other_profile
    pictures: int  # distinct pictures kept
    videos: int  # distinct videos kept
    albums: tuple[str, ...]  # the platform's own albums, by name (Timeline not among them)
    timeline: int  # pictures kept that no album holds
    tags: tuple[str, ...]  # names tagged in kept posts
    friends: tuple[str, ...] = ()
    removed_friends: tuple[str, ...] = ()
    followers: tuple[str, ...] = ()
    following: tuple[str, ...] = ()
    stories: int = 0
    archived: int = 0
    cross_posts: int = 0
    threads: int = 0  # message threads (read by the Messenger and Instagram importer)
    edited: tuple[str, ...] = ()  # captions changed since the older export (the newer export only)


@dataclass(frozen=True)
class SocialFamily:
    """Where the social exports are and what they hold. Read-only: copy before changing."""

    facebook: Path
    facebook_zip: Path
    facebook_newer: Path  # a year later: two more posts, one caption edited
    instagram: Path
    instagram_zip: Path
    expected: dict[str, Held] = field(default_factory=dict)  # facebook, facebook_newer, instagram

    def roots(self) -> list[Path]:
        return [self.facebook, self.facebook_newer, self.instagram]


# --- Pictures and video ----------------------------------------------------------------------------


def picture(fmt: str, rgb: tuple[int, int, int], size: tuple[int, int] = (64, 48)) -> bytes:
    """A small solid-colour picture in `fmt` (JPEG, PNG, WEBP, AVIF, GIF or HEIF); each colour makes
    a different file."""
    from PIL import Image

    if fmt == "HEIF":
        import pillow_heif

        pillow_heif.register_heif_opener()
    out = io.BytesIO()
    image = Image.new("RGB", size, rgb)
    image.save(out, format=fmt, **({"quality": 90} if fmt in ("JPEG", "WEBP", "AVIF", "HEIF") else {}))
    return out.getvalue()


#: A file that starts as an MP4 does (an `ftyp` box), for a machine without ffmpeg.
FAKE_MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 16


def video(seconds: int = 1, colour: str = "blue") -> bytes:
    """A tiny playable MP4 made with ffmpeg, or `FAKE_MP4` without it."""
    tool = shutil.which("ffmpeg")
    if not tool:
        return FAKE_MP4
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "v.mp4"
        subprocess.run(
            [tool, "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={colour}:s=32x32:d={seconds}",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", str(out)],
            check=True,
        )  # fmt: skip
        return out.read_bytes()


# --- Facebook --------------------------------------------------------------------------------------

FB_ACTIVITY = "your_facebook_activity"
FB_POSTS = f"{FB_ACTIVITY}/posts"
FB_MEDIA = f"{FB_POSTS}/media"


def _ts(moment: datetime) -> int:
    return int(moment.timestamp())


def _text(value: str) -> str:
    return mojibake(value)


class _Facebook:
    """Writes one Facebook export, picture by picture, keeping what it holds."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.colour = 0

    def file(self, folder: str, name: str, data: bytes) -> str:
        uri = f"{FB_MEDIA}/{folder}/{name}"
        path = self.root / uri
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return uri

    def photo(self, folder: str, photo_id: str, fmt: str = "JPEG") -> str:
        self.colour += 1
        rgb = ((self.colour * 37) % 256, (self.colour * 91) % 256, (self.colour * 53) % 256)
        suffix = {"JPEG": "jpg", "HEIF": "heic", "PNG": "png", "WEBP": "webp", "AVIF": "avif",
                  "GIF": "gif"}[fmt]  # fmt: skip
        return self.file(folder, f"{photo_id}.{suffix}", picture(fmt, rgb))

    def write(self, rel: str, value: Any) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _media(uri: str, created: int, title: str, exif: Optional[list[dict[str, Any]]] = None,
           video: bool = False) -> dict[str, Any]:  # fmt: skip
    kind = "video_metadata" if video else "photo_metadata"
    return {
        "uri": uri,
        "creation_timestamp": created,
        "media_metadata": {kind: {"exif_data": exif or [{"upload_ip": "192.0.2.10"}]}},
        "title": _text(title),
        "description": "",
    }


def _post(when: datetime, title: str, caption: Optional[str] = None,
          media: Optional[list[dict[str, Any]]] = None, place: Optional[dict[str, Any]] = None,
          link: Optional[str] = None, tags: Optional[list[str]] = None) -> dict[str, Any]:  # fmt: skip
    data: list[dict[str, Any]] = []
    if caption is not None:
        data.append({"post": _text(caption)})
    data.append({"update_timestamp": _ts(when)})
    attachments: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = [{"media": m} for m in media or []]
    if place:
        items.append({"place": place})
    if link:
        items.append({"external_context": {"url": link}})
    if items:
        attachments.append({"data": items})
    post: dict[str, Any] = {"timestamp": _ts(when), "data": data, "title": _text(title)}
    if attachments:
        post["attachments"] = attachments
    if tags:
        post["tags"] = [{"name": _text(t)} for t in tags]
    return post


def _place(name: str, latitude: float, longitude: float, address: str) -> dict[str, Any]:
    return {"name": _text(name), "coordinate": {"latitude": latitude, "longitude": longitude},
            "address": _text(address), "url": ""}  # fmt: skip


def build_facebook(root: Path, newer: bool = False) -> Held:
    """Write the Facebook export into `root` (its top folder); `newer` writes the export a year
    later: two more posts, and the first post's caption edited."""
    fb = _Facebook(root)
    at = family.at
    me = OWNER
    lake = _place("Lake Placid", 44.2795, -73.9799, "Lake Placid, New York")

    # The albums' folders, named as Facebook names them: the album's name run together, then an id.
    mobile, joao, cover, profile = ("Mobileuploads_491279888082", "Joaos40thAniversario_176939883082",
                                    "Coverphotos_10150398905093083", "Profilepictures_485231463082")  # fmt: skip
    instagram, summer17, summer19 = ("InstagramPhotos_10152211223083", "Summer_10154001112083",
                                     "Summer_10156002223083")  # fmt: skip
    timeline = "your_posts"

    # Pictures. The first is shown by a post, its album and a shared memory: it is one file.
    july4 = fb.photo(mobile, "10154220749953083")
    mobile_only = fb.photo(mobile, "10154220749953999")  # in its album, in no post
    party = [fb.photo(joao, "10166147566838083"), fb.photo(joao, "10166147566838084", "HEIF"),
             fb.photo(joao, "10166147566838085", "PNG")]  # fmt: skip
    cafe = fb.photo(timeline, "10167000000000001", "WEBP")
    crossed = fb.photo(instagram, "10168000000000001", "AVIF")
    dance = fb.photo(timeline, "10169000000000001", "GIF")
    cover_photo = fb.photo(cover, "10150398905108083")
    profile_photo = fb.photo(profile, "10150398905108999")
    summer = [fb.photo(summer17, "10154001112099"), fb.photo(summer19, "10156002223099")]
    uncategorized = fb.photo(timeline, "10170000000000001")
    reshared = fb.photo(timeline, "10171000000000001")  # someone else's: left out
    on_ana = fb.photo(timeline, "10172000000000001")  # on Ana's timeline: left out
    elsewhere = fb.photo(timeline, "10173000000000001")  # on a page: left out
    clip = fb.file("videos", "10175000000000001.mp4", video())
    clip_only = fb.file("videos", "10175000000000002.mp4", video(colour="red"))

    july4_at = at(2016, 7, 4, 21, 30)
    taken = _ts(at(2016, 7, 4, 20, 55))  # taken before it was posted (the post's date wins, D7)
    july4_media = _media(july4, _ts(july4_at), "Mobile uploads",
                         [{"upload_ip": "192.0.2.11", "taken_timestamp": taken,
                           "latitude": 44.2795, "longitude": -73.9799}])  # fmt: skip
    party_at = at(2018, 3, 12, 19, 5)
    party_media = [_media(uri, _ts(party_at), JOAO_ALBUM) for uri in party]
    first_caption = "Fourth of July at the lake 🎆" if not newer else "Fourth of July at the lake 🎆 (Ana took this one)"
    posts = [
        _post(july4_at, f"{me} added a new photo.", first_caption, [july4_media], tags=[family.ANA.name]),
        _post(party_at, f"{me} added 3 new photos.", "Parabéns, João! 40 anos 🎉", party_media,
              tags=[family.JOAO.name, family.RUI.name, BEATRIZ]),
        _post(at(2018, 4, 2, 8, 0), f"{me} updated her status.", "Monday again… coffee first."),
        _post(at(2018, 5, 9, 12, 0), f"{me} shared a link.", "This made me laugh",
              link="https://www.example.org/funny"),
        _post(at(2019, 7, 22, 10, 15), f"{me} was at Café Lisboa.", "Pastéis de nata com a família",
              [_media(cafe, _ts(at(2019, 7, 22, 10, 15)), "Timeline photos")],
              place=_place("Café Lisboa", 38.7139, -9.1394, "Lisboa, Portugal")),
        _post(at(2019, 7, 23, 9, 0), f"{me} was at Lake Placid.", None, place=lake),
        _post(at(2020, 7, 4, 9, 0), f"{me} shared a memory.", "Four years ago today!",
              [_media(july4, _ts(july4_at), "Mobile uploads")]),
        _post(at(2020, 8, 1, 18, 0), f"{me} shared a post.", "So true",
              [_media(reshared, _ts(at(2020, 8, 1, 18, 0)), "Timeline photos")]),
        _post(at(2020, 9, 9, 9, 9), f"{me} wrote on {family.ANA.name}'s timeline.", "Happy birthday!",
              [_media(on_ana, _ts(at(2020, 9, 9, 9, 9)), "Timeline photos")]),
        _post(at(2021, 6, 1, 17, 45), f"{me} shared from Instagram.", "O Douro ao fim da tarde",
              [_media(crossed, _ts(at(2021, 6, 1, 17, 45)), "Instagram Photos")]),
        _post(at(2021, 12, 24, 22, 0), f"{me} added a new video.", "Christmas Eve sparklers",
              [_media(clip, _ts(at(2021, 12, 24, 22, 0)), "Videos", video=True)]),
        _post(at(2022, 2, 14, 13, 0), f"{me} added a new photo.", "Dança na cozinha 💃",
              [_media(dance, _ts(at(2022, 2, 14, 13, 0)), "Timeline photos")]),
        _post(at(2022, 3, 1, 7, 30), f"{me} posted something via Twitter.", "Good morning, world"),
    ]
    held_posts, left_out = 7, {"status": 3, "link": 1, "reshare": 1, "other_profile": 2}
    pictures, timeline_count = 13, 3
    edited: tuple[str, ...] = ()
    if newer:
        new_one = fb.photo(mobile, "10180000000000001")
        new_two = fb.photo(timeline, "10181000000000001")
        posts += [
            _post(at(2023, 5, 20, 15, 0), f"{me} added a new photo.", "Primeiro dia de praia",
                  [_media(new_one, _ts(at(2023, 5, 20, 15, 0)), "Mobile uploads")]),
            _post(at(2023, 8, 8, 11, 0), f"{me} added a new photo.", "Back to school",
                  [_media(new_two, _ts(at(2023, 8, 8, 11, 0)), "Timeline photos")]),
        ]
        held_posts, pictures, timeline_count = held_posts + 2, pictures + 2, timeline_count + 1
        edited = (first_caption,)
    posts.reverse()  # newest first, as Meta writes them
    fb.write(f"{FB_POSTS}/your_posts__check_ins__photos_and_videos_1.json", posts)
    fb.write(f"{FB_POSTS}/posts_on_other_pages_and_profiles.json", [
        _post(at(2021, 3, 3, 12, 0), f"{me} posted in Lisbon Bakers.", "Our first sourdough",
              [_media(elsewhere, _ts(at(2021, 3, 3, 12, 0)), "Timeline photos")]),
    ])  # fmt: skip

    def album(name: str, photos: list[dict[str, Any]], modified: datetime, description: str = "") -> dict[str, Any]:
        return {"name": _text(name), "photos": photos, "cover_photo": photos[0],
                "last_modified_timestamp": _ts(modified), "description": _text(description)}  # fmt: skip

    mobile_photos = [july4_media, _media(mobile_only, _ts(at(2017, 1, 15, 11, 0)), "Mobile uploads")]
    if newer:
        mobile_photos.append(_media(new_one, _ts(at(2023, 5, 20, 15, 0)), "Mobile uploads"))
    albums = [
        album("Mobile uploads", mobile_photos, at(2017, 1, 15, 11, 0)),
        album(JOAO_ALBUM, party_media, at(2018, 3, 13, 9, 0), "A festa surpresa do João"),
        album("Cover photos", [_media(cover_photo, _ts(at(2015, 9, 26, 10, 0)), "Cover photos")],
              at(2015, 9, 26, 10, 0)),
        album("Profile pictures", [_media(profile_photo, _ts(at(2015, 2, 1, 10, 0)), "Profile pictures")],
              at(2015, 2, 1, 10, 0)),
        album("Instagram Photos", [_media(crossed, _ts(at(2021, 6, 1, 17, 45)), "Instagram Photos")],
              at(2021, 6, 1, 17, 45)),
        album("Summer", [_media(summer[0], _ts(at(2017, 8, 5, 16, 0)), "Summer")], at(2017, 8, 5, 16, 0)),
        album("Summer", [_media(summer[1], _ts(at(2019, 8, 10, 16, 0)), "Summer")], at(2019, 8, 10, 16, 0)),
    ]
    for number, value in enumerate(albums):
        fb.write(f"{FB_POSTS}/album/{number}.json", value)
    fb.write(f"{FB_POSTS}/your_uncategorized_photos.json", {"other_photos_v2": [
        _media(uncategorized, _ts(at(2016, 11, 3, 14, 0)), "Uncategorized photos")]})  # fmt: skip
    fb.write(f"{FB_POSTS}/your_videos.json", {"videos_v2": [
        _media(clip, _ts(at(2021, 12, 24, 22, 0)), "Videos", video=True),
        _media(clip_only, _ts(at(2022, 1, 1, 0, 5)), "Videos", video=True)]})  # fmt: skip

    # What is never kept: comments, likes.
    reactions = f"{FB_ACTIVITY}/comments_and_reactions"
    fb.write(f"{reactions}/comments.json", {"comments_v2": [
        {"timestamp": _ts(at(2019, 5, 1, 10, 0)),
         "data": [{"comment": {"timestamp": _ts(at(2019, 5, 1, 10, 0)), "comment": _text("Que lindo!"),
                               "author": _text(me)}}],
         "title": _text(f"{me} commented on {family.ANA.name}'s post.")},
        {"timestamp": _ts(at(2020, 2, 2, 20, 0)),
         "data": [{"comment": {"timestamp": _ts(at(2020, 2, 2, 20, 0)), "comment": _text("Congrats!"),
                               "author": _text(me)}}],
         "title": _text(f"{me} commented on {BEATRIZ}'s post.")}]})  # fmt: skip
    fb.write(f"{reactions}/likes_and_reactions_1.json", [
        {"timestamp": _ts(at(2019, 5, 1, 10, 1)), "data": [{"reaction": {"reaction": "LIKE", "actor": _text(me)}}],
         "title": _text(f"{me} liked {family.ANA.name}'s post.")},
        {"timestamp": _ts(at(2020, 2, 2, 20, 1)), "data": [{"reaction": {"reaction": "LOVE", "actor": _text(me)}}],
         "title": _text(f"{me} reacted to {BEATRIZ}'s post.")},
        {"timestamp": _ts(at(2021, 1, 1, 0, 1)), "data": [{"reaction": {"reaction": "LIKE", "actor": _text(me)}}],
         "title": _text(f"{me} liked {family.RUI.name}'s photo.")},
    ])  # fmt: skip

    friends = (family.ANA.name, family.JOAO.name, family.RUI.name, BEATRIZ)
    fb.write("connections/friends/your_friends.json", {"friends_v2": [
        {"name": _text(name), "timestamp": _ts(at(2012, 1, 1 + n, 12, 0))} for n, name in enumerate(friends)]})  # fmt: skip
    fb.write("connections/friends/removed_friends.json", {"deleted_friends_v2": [
        {"name": _text(CARLOS), "timestamp": _ts(at(2019, 3, 3, 12, 0))}]})  # fmt: skip
    fb.write("personal_information/profile_information/profile_information.json",
             {"profile_v2": {"name": {"full_name": _text(me)}}})
    _messenger(root)  # a message thread, as in the Messenger fixtures

    return Held(
        posts=held_posts,
        left_out=left_out,
        pictures=pictures,
        videos=2,
        albums=("Mobile uploads", JOAO_ALBUM, "Cover photos", "Profile pictures", "Instagram Photos",
                "Summer", "Summer"),  # fmt: skip
        timeline=timeline_count,
        tags=(family.ANA.name, family.JOAO.name, family.RUI.name, BEATRIZ),
        friends=friends,
        removed_friends=(CARLOS,),
        cross_posts=1,
        threads=1,
        edited=edited,
    )


# --- Instagram -------------------------------------------------------------------------------------

IG_MEDIA = "your_instagram_activity/media"


def _ig_media(uri: str, created: int, title: str = "", latitude: Optional[float] = None,
              longitude: Optional[float] = None, cross_post: bool = False) -> dict[str, Any]:  # fmt: skip
    exif: list[dict[str, Any]] = [{"source_type": "library"}]
    if latitude is not None:
        exif.insert(0, {"latitude": latitude, "longitude": longitude})
    media: dict[str, Any] = {
        "uri": uri,
        "creation_timestamp": created,
        "media_metadata": {"photo_metadata": {"exif_data": exif},
                           "camera_metadata": {"has_camera_metadata": False}},
        "title": _text(title),
    }  # fmt: skip
    if cross_post:
        media["cross_post_source"] = {"source_app": "FB"}
    return media


def _labelled(when: datetime, caption: str, media: list[dict[str, Any]], latitude: float,
              longitude: float, tagged: tuple[str, ...] = ()) -> dict[str, Any]:  # fmt: skip
    """A post in `posts.json`'s schema: everything in `label_values`."""
    values: list[dict[str, Any]] = [
        {"label": "Visual reply using existing media"},
        {"label": "Upload identifier", "value": ""},
        {"label": "Caption", "value": _text(caption)},
        {"label": "Media", "media": media},
        {"label": "Draft", "value": "False"},
        {"label": "Published", "value": "True"},
        {"label": "Latitude", "value": str(latitude)},
        {"label": "Longitude", "value": str(longitude)},
        {"label": "Creation time", "timestamp_value": _ts(when)},
    ]
    if tagged:
        values.insert(4, {"label": "Tagged users", "value": ", ".join(tagged)})
    return {"timestamp": _ts(when), "media": [], "label_values": values}


def _follow(username: str, when: datetime) -> dict[str, Any]:
    return {"title": "", "media_list_data": [],
            "string_list_data": [{"href": f"https://www.instagram.com/{username}", "value": username,
                                  "timestamp": _ts(when)}]}  # fmt: skip


def build_instagram(root: Path) -> Held:
    """Write the Instagram export into `root` (its top folder)."""
    ig = _Facebook(root)  # (the same picture maker; Instagram's files sit under `media/`)
    ig.colour = 100
    at = family.at

    def photo(folder: str, photo_id: str) -> str:
        ig.colour += 1
        rgb = ((ig.colour * 37) % 256, (ig.colour * 91) % 256, (ig.colour * 53) % 256)
        uri = f"media/{folder}/{photo_id}.jpg"
        (root / uri).parent.mkdir(parents=True, exist_ok=True)
        (root / uri).write_bytes(picture("JPEG", rgb))
        return uri

    def clip(folder: str, clip_id: str, colour: str) -> str:
        uri = f"media/{folder}/{clip_id}.mp4"
        (root / uri).parent.mkdir(parents=True, exist_ok=True)
        (root / uri).write_bytes(video(colour=colour))
        return uri

    douro_at, view_at = at(2021, 6, 1, 17, 45), at(2022, 5, 3, 20, 0)
    douro = [photo("posts", "18103695548346524"), photo("posts", "18103695548346525")]
    view = photo("posts", "17921548158124744")
    rui = family.RUI.usernames["instagram"]
    posts = [
        _labelled(view_at, "Vista do Douro — que vista!", [
            _ig_media(view, _ts(view_at), "Vista do Douro — que vista!", 41.1621, -7.7891)],
            41.1621, -7.7891),
        _labelled(douro_at, "O Douro ao fim da tarde", [
            _ig_media(uri, _ts(douro_at), "O Douro ao fim da tarde", cross_post=True) for uri in douro],
            41.1579, -7.7860, tagged=(rui,)),
    ]  # fmt: skip
    quiet_at, snow_at = at(2022, 9, 10, 9, 0), at(2023, 1, 5, 8, 30)
    quiet, snow = photo("posts", "17970275481168476"), clip("posts", "17970275481168477", "white")
    older = [
        {"media": [_ig_media(snow, _ts(snow_at), "Neve! ❄️")], "title": _text("Neve! ❄️"),
         "creation_timestamp": _ts(snow_at)},
        {"media": [_ig_media(quiet, _ts(quiet_at))], "title": "", "creation_timestamp": _ts(quiet_at)},
    ]  # fmt: skip
    story_at, story_clip_at = at(2022, 7, 14, 21, 0), at(2022, 7, 14, 21, 5)
    stories = {"ig_stories": [
        _ig_media(photo("stories", "17842238494018169"), _ts(story_at), "Fogo de artifício"),
        _ig_media(clip("stories", "17842238494018170", "orange"), _ts(story_clip_at)),
    ]}  # fmt: skip
    archived_at = at(2020, 1, 20, 12, 0)
    archived = {"ig_archived_post_media": [
        {"media": [_ig_media(photo("other", "17850000000000001"), _ts(archived_at), "Old haircut")],
         "title": _text("Old haircut"), "creation_timestamp": _ts(archived_at)}]}  # fmt: skip
    profile = {"ig_profile_picture": [
        {"uri": photo("other", "17860000000000001"), "creation_timestamp": _ts(at(2019, 4, 1, 9, 0)),
         "title": ""}]}  # fmt: skip
    repost_at = at(2023, 2, 2, 19, 0)
    reposts = [{"media": [_ig_media(photo("other", "17870000000000001"), _ts(repost_at), "Repost")],
                "title": _text("Repost"), "creation_timestamp": _ts(repost_at)}]  # fmt: skip
    for name, value in (("posts.json", posts), ("posts_1.json", older), ("stories.json", stories),
                        ("archived_posts.json", archived), ("profile_photos.json", profile),
                        ("reposts.json", reposts)):  # fmt: skip
        ig.write(f"{IG_MEDIA}/{name}", value)

    ig.write("your_instagram_activity/comments/post_comments_1.json", [
        {"media_list_data": [{"uri": ""}],
         "string_map_data": {"Comment": {"value": _text("Que bonito! 😍")},
                             "Media Owner": {"value": rui},
                             "Time": {"timestamp": _ts(at(2022, 6, 6, 10, 0))}}}])  # fmt: skip
    ig.write("your_instagram_activity/likes/liked_posts.json", [
        {"timestamp": _ts(at(2022, 6, 6, 10, 1)), "media": [],
         "label_values": [{"label": "URL", "value": "https://www.instagram.com/p/EXAMPLE1/"},
                          {"label": "Caption", "value": _text("Lisboa à noite")}]}])  # fmt: skip
    followers = (rui, "ana.costa.example", "beatriz.lima.example")
    following = (rui, "lisbon.bakery.example")
    ig.write("connections/followers_and_following/followers_1.json",
             [_follow(name, at(2015, 5, 1 + n, 12, 0)) for n, name in enumerate(followers)])
    ig.write("connections/followers_and_following/following.json",
             {"relationships_following": [_follow(name, at(2015, 6, 1 + n, 12, 0))
                                          for n, name in enumerate(following)]})  # fmt: skip
    _instagram(root)  # a message thread, as in the Instagram fixtures

    return Held(
        posts=len(posts) + len(older),
        left_out={"status": 0, "link": 0, "reshare": len(reposts), "other_profile": 0},
        pictures=7,  # the Douro pair, the view, a quiet morning, a story, an archived post, a profile picture
        videos=2,
        albums=(),
        timeline=0,
        tags=(rui,),
        followers=followers,
        following=following,
        stories=2,
        archived=1,
        cross_posts=1,
        threads=1,
    )


def _zip(folder: Path) -> Path:
    """The export as Meta zips it: its folders at the top of the zip."""
    import zipfile

    archive = folder.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                out.write(path, path.relative_to(folder).as_posix())
    return archive


# --- The family ------------------------------------------------------------------------------------


def build_social_family(out: Path) -> SocialFamily:
    """Write the social exports into `out` and say where they are and what they hold."""
    out.mkdir(parents=True, exist_ok=True)
    facebook = out / "facebook-mariacosta-2026-12-01-AbCdEf"
    newer = out / "facebook-mariacosta-2027-12-01-GhIjKl"
    instagram = out / "instagram-maria.costa.example-2026-12-01-XyZ12"
    expected = {
        "facebook": build_facebook(facebook),
        "facebook_newer": build_facebook(newer, newer=True),
        "instagram": build_instagram(instagram),
    }
    return SocialFamily(facebook=facebook, facebook_zip=_zip(facebook), facebook_newer=newer,
                        instagram=instagram, instagram_zip=_zip(instagram), expected=expected)  # fmt: skip


__all__ = ["Held", "SocialFamily", "build_facebook", "build_instagram", "build_social_family", "picture", "video"]

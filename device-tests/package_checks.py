"""Checks for the other packages that had to be ported. They run inside an app, after the ones in device_checks.py.

Each one uses the compiled code of its package, not only the parts written in Python.
"""

import base64
import io
import threading
from datetime import UTC, datetime

import bcrypt
import greenlet
import msgpack
import nacl.exceptions
import nacl.pwhash
import nacl.secret
import nacl.signing
import orjson
import pydantic
import regex
import rpds
import yaml
from PIL import Image, ImageCms, ImageDraw, ImageFont, features

# A picture of 12 x 34 pixels with 10 bits per colour: tests/data/clop_irot_imor.avif from libavif 1.4.2
AVIF_10_BIT = (
    "AAAAIGZ0eXBhdmlmAAAAAGF2aWZtaWYxbWlhZk1BMUEAAAHDbWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAcGljdAAAAAAAAAAAAAAAAAAAAAAO"
    "cGl0bQAAAAAAAQAAACxpbG9jAAAAAEQAAAIAAQAAAAEAAAIdAAAAcAACAAAAAQAAAesAAAAyAAAAQmlpbmYAAAAAAAIAAAAaaW5mZQIAAAAA"
    "AQAAYXYwMUNvbG9yAAAAABppbmZlAgAAAAACAABhdjAxQWxwaGEAAAAAGmlyZWYAAAAAAAAADmF1eGwAAgABAAEAAAEAaXBycAAAANdpcGNv"
    "AAAAFGlzcGUAAAAAAAAADAAAACIAAAAQcGl4aQAAAAADCgoKAAAADGF2MUOBIEAAAAAAE2NvbHJuY2x4AAIAAgACgAAAAChjbG9wAAAACAAA"
    "AAEAAAAKAAAAAQAAAAIAAAAB////+gAAAAEAAAAJaXJvdAEAAAAJaW1vcgEAAAAOcGl4aQAAAAABCgAAAAxhdjFDgQBcAAAAADhhdXhDAAAA"
    "AHVybjptcGVnOm1wZWdCOmNpY3A6c3lzdGVtczphdXhpbGlhcnk6YWxwaGEAAAAAIWlwbWEAAAAAAAAAAgABBwECgwQFhgcAAgQBCIkKAAAA"
    "qm1kYXQSAAoFGA1uFjUyJxfANNEA+ij2b+RGEh3WNT3bjacGmgdaMSxYJhHRoS4dL7K17/oXDxIACgU4DW4WKTJlF8ANNNNEAPol7qZ61RaG"
    "/mip/C3rFCvkehapG10WcUIywjgjjkoLuJ0h1e7HTqnwjMhCzixTz00w6GPvINDvxibVy+aWewvWCAPU9drLcP/+tgUNv/EdvNE1XeCFLTfE"
    "zb7lBLI="
)


class Book(pydantic.BaseModel):
    """What the check of pydantic reads from JSON."""

    title: str = pydantic.Field(min_length=1)
    price: float = pydantic.Field(gt=0)
    published: datetime | None = None


def check_pydantic_validates_json() -> str:
    book = Book.model_validate_json(
        '{"title": "ü", "price": "9.5", "published": "2026-01-02T03:04Z"}'
    )
    assert book.price == 9.5
    assert book.published == datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    assert Book.model_validate_json(book.model_dump_json()) == book
    try:
        Book.model_validate({"title": "", "price": -1})
    except pydantic.ValidationError as error:
        problems = [item["type"] for item in error.errors()]
    else:
        raise AssertionError("wrong values were accepted")
    assert problems == ["string_too_short", "greater_than"], problems
    return f"pydantic {pydantic.VERSION}"


def check_orjson_round_trip() -> str:
    value = {"text": "ü😀" * 50, "numbers": [1, -2.5, 2**53], "nothing": None}
    assert orjson.loads(orjson.dumps(value)) == value
    moment = datetime(2026, 1, 2, tzinfo=UTC)
    assert orjson.dumps({"at": moment}) == b'{"at":"2026-01-02T00:00:00+00:00"}'
    try:
        orjson.loads(b'{"a": ')
    except orjson.JSONDecodeError as error:
        return f"orjson {orjson.__version__}: {error}"
    raise AssertionError("broken JSON was accepted")


def check_yaml_with_libyaml() -> str:
    value = {"list": [1, 2.5, True], "text": "ü: #"}
    text = yaml.dump(value, Dumper=yaml.CSafeDumper, allow_unicode=True)
    assert yaml.load(text, Loader=yaml.CSafeLoader) == value
    return f"PyYAML {yaml.__version__}"


def check_pillow_formats() -> str:
    picture = Image.linear_gradient("L").resize((64, 48)).convert("RGB")
    formats = ["PNG", "JPEG", "JPEG2000", "WEBP", "AVIF", "TIFF", "GIF"]
    for name in formats:
        file = io.BytesIO()
        picture.save(file, name)
        with Image.open(io.BytesIO(file.getvalue())) as copy:
            copy.load()
            assert (copy.format, copy.size) == (name, picture.size), name
    compressed = io.BytesIO()
    picture.save(compressed, "TIFF", compression="jpeg")  # goes through libtiff, which uses libjpeg
    with Image.open(compressed) as copy:
        copy.load()
    return ", ".join(formats)


def check_pillow_reads_10_bit_avif() -> str:
    with Image.open(io.BytesIO(base64.b64decode(AVIF_10_BIT))) as picture:
        picture.load()
        assert (picture.size, picture.mode) == ((12, 34), "RGBA")
        extremes = picture.getextrema()
    assert extremes[0] == (0, 255), extremes
    return f"libavif {features.version('avif')}"


def check_pillow_text_and_colours() -> str:
    picture = Image.new("RGB", (80, 24), "white")
    ImageDraw.Draw(picture).text((2, 2), "Python", "black", ImageFont.load_default(16))
    darkest, _ = picture.convert("L").getextrema()
    assert darkest == 0, "no text was drawn"
    profile = ImageCms.createProfile("sRGB")
    lab = ImageCms.createProfile("LAB")
    converted = ImageCms.profileToProfile(picture, profile, lab, outputMode="LAB")
    assert converted is not None
    assert converted.mode == "LAB"
    return f"FreeType {features.version('freetype2')}, Little CMS {features.version('littlecms2')}"


def check_regex_beyond_re() -> str:
    assert regex.findall(r"\p{Script=Devanagari}+", "abc नमस्ते xyz") == ["नमस्ते"]
    found = regex.search(r"(?:python){e<=1}", "a pyton app")
    assert found is not None
    assert sum(found.fuzzy_counts) == 1
    return f"regex {regex.__version__}"


def check_greenlet_switches() -> str:
    steps = []

    def deep(levels: int) -> None:
        # the switch has to save this much of the C stack, and put it back
        if levels:
            list(map(deep, [levels - 1]))  # through a function written in C
        else:
            steps.append("child")
            main.switch()
            raise ValueError("from the child")

    def on_this_thread() -> None:
        nonlocal main
        main = greenlet.getcurrent()
        child = greenlet.greenlet(deep)
        child.switch(20)
        steps.append("main")
        try:
            child.switch()
        except ValueError as error:
            steps.append(str(error))

    main = greenlet.getcurrent()
    on_this_thread()
    thread = threading.Thread(target=on_this_thread)
    thread.start()
    thread.join()
    assert steps == ["child", "main", "from the child"] * 2, steps
    return f"greenlet {greenlet.__version__}, on two threads"


def check_msgpack_round_trip() -> str:
    assert msgpack.Packer.__module__ == "msgpack._cmsgpack", "the slow version is in use"
    value = {
        "bytes": b"\x00\xff",
        "list": [1, -(2**40), 1.5],
        "at": datetime(2026, 1, 2, tzinfo=UTC),
    }
    assert msgpack.unpackb(msgpack.packb(value, datetime=True), timestamp=3) == value
    return f"msgpack {'.'.join(map(str, msgpack.version))}"


def check_bcrypt_passwords() -> str:
    hashed = bcrypt.hashpw(b"secret", bcrypt.gensalt(rounds=5))
    assert bcrypt.checkpw(b"secret", hashed)
    assert not bcrypt.checkpw(b"wrong", hashed)
    return f"bcrypt {bcrypt.__version__}"


def check_nacl_encrypts_and_signs() -> str:
    key = nacl.pwhash.argon2id.kdf(
        nacl.secret.SecretBox.KEY_SIZE,
        b"password",
        b"0123456789abcdef",
        opslimit=nacl.pwhash.argon2id.OPSLIMIT_MIN,
        memlimit=nacl.pwhash.argon2id.MEMLIMIT_MIN,
    )
    box = nacl.secret.SecretBox(key)
    assert box.decrypt(box.encrypt(b"message")) == b"message"
    signer = nacl.signing.SigningKey.generate()
    signed = signer.sign(b"message")
    try:
        signer.verify_key.verify(b"changed", signed.signature)
    except nacl.exceptions.BadSignatureError:
        return "encrypted, signed and noticed a change"
    raise AssertionError("a wrong signature was accepted")


def check_rpds_collections() -> str:
    first = rpds.HashTrieMap({"a": 1})
    second = first.insert("b", 2)
    assert (dict(first), dict(second)) == ({"a": 1}, {"a": 1, "b": 2})
    assert list(rpds.List([1, 2]).push_front(0)) == [0, 1, 2]
    return "the first map stayed as it was"

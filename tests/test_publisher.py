import pytest
from PIL import Image

from instapaylas.publisher import PublishError, publish, validate
from instapaylas.windsor import WindsorError


class FakeClient:
    def __init__(self, post_error=None):
        self.uploaded = None
        self.posted = None
        self.post_error = post_error

    def upload_images(self, paths):
        self.uploaded = [p for p in paths]
        self.uploaded_bytes = [p.read_bytes() for p in paths]
        return [f"https://w/{i}.jpg" for i in range(len(paths))]

    def create_post(self, urls, caption):
        if self.post_error:
            raise self.post_error
        self.posted = (urls, caption)
        return {"id": "M1"}


def _img(path, color="red"):
    Image.new("RGB", (100, 100), color).save(path)
    return path


def test_validate_rejects_zero_and_eleven(tmp_path):
    with pytest.raises(PublishError):
        validate([], "x")
    with pytest.raises(PublishError):
        validate([tmp_path / f"{i}.jpg" for i in range(11)], "x")


def test_validate_rejects_long_caption(tmp_path):
    paths = [tmp_path / "a.jpg"]
    with pytest.raises(PublishError):
        validate(paths, "a" * 2201)
    validate(paths, "a" * 2200)


def test_publish_prepares_uploads_then_posts(tmp_path):
    paths = [_img(tmp_path / "a.png"), _img(tmp_path / "b.jpg")]
    client = FakeClient()
    steps = []
    result = publish(paths, "merhaba", client, steps.append)
    assert result == {"id": "M1"}
    assert [p.suffix for p in client.uploaded] == [".jpg", ".jpg"]
    assert client.posted == (["https://w/0.jpg", "https://w/1.jpg"], "merhaba")
    joined = " ".join(steps)
    for word in ("Hazırlanıyor", "Yükleniyor", "Paylaşılıyor"):
        assert word in joined


def test_same_stem_images_stay_distinct(tmp_path):
    (tmp_path / "x").mkdir()
    paths = [_img(tmp_path / "a.jpg", "red"), _img(tmp_path / "x" / "a.jpg", "blue")]
    client = FakeClient()
    publish(paths, "", client)
    assert len(set(client.uploaded)) == 2
    assert client.uploaded_bytes[0] != client.uploaded_bytes[1]


def test_bad_image_stops_before_upload(tmp_path):
    bad = tmp_path / "bozuk.jpg"
    bad.write_bytes(b"x")
    client = FakeClient()
    with pytest.raises(PublishError) as e:
        publish([_img(tmp_path / "a.jpg"), bad], "", client)
    assert "bozuk.jpg" in str(e.value)
    assert client.uploaded is None


def test_windsor_error_wrapped(tmp_path):
    client = FakeClient(post_error=WindsorError("ağ hatası"))
    with pytest.raises(PublishError) as e:
        publish([_img(tmp_path / "a.jpg")], "", client)
    assert "ağ hatası" in str(e.value)


def test_ambiguous_post_failure_warns_may_be_published(tmp_path):
    err = WindsorError("zaman aşımı")
    err.ambiguous = True
    client = FakeClient(post_error=err)
    with pytest.raises(PublishError) as e:
        publish([_img(tmp_path / "a.jpg")], "", client)
    assert "paylaşılmış olabilir" in str(e.value)
    assert e.value.maybe_published is True


def test_clear_post_failure_is_not_ambiguous(tmp_path):
    client = FakeClient(post_error=WindsorError("geçersiz"))
    with pytest.raises(PublishError) as e:
        publish([_img(tmp_path / "a.jpg")], "", client)
    assert "paylaşılmış olabilir" not in str(e.value)
    assert e.value.maybe_published is False

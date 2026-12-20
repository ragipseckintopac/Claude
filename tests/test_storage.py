from instapaylas import prefs, storage


def test_data_dir_follows_config_env(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "x" / "c.json"))
    assert storage.data_dir() == tmp_path / "x"


def test_write_then_read_roundtrip(tmp_path):
    p = tmp_path / "a" / "d.json"
    storage.write_json(p, [{"t": "çğş"}])
    assert storage.read_json(p, []) == ([{"t": "çğş"}], None)
    assert not list(p.parent.glob("*.tmp"))


def test_read_missing_returns_default(tmp_path):
    assert storage.read_json(tmp_path / "yok.json", []) == ([], None)


def test_read_json_backs_up_corrupt_file(tmp_path):
    p = tmp_path / "d.json"
    p.write_text("{bozuk", encoding="utf-8")
    value, warning = storage.read_json(p, [])
    assert value == [] and warning and "yedeğ" in warning
    assert not p.exists() and len(list(tmp_path.glob("d.json.bozuk-*"))) == 1


def test_read_wrong_type_is_corrupt(tmp_path):
    p = tmp_path / "d.json"
    p.write_text('{"a": 1}', encoding="utf-8")
    assert storage.read_json(p, [])[0] == []


def test_new_id_unique():
    assert len({storage.new_id() for _ in range(200)}) == 200


def test_theme_pref_default_and_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))
    assert prefs.load_theme() == "system"
    prefs.save_theme("dark")
    assert prefs.load_theme() == "dark"
    (tmp_path / "prefs.json").write_text('{"theme": "mor"}', encoding="utf-8")
    assert prefs.load_theme() == "system"

"""One engine service per worker and stage configuration; preserved variants swap per company."""
from marketdata.services import derived_regeneration as dr


class Fake:
    built = 0

    def __init__(self, config, preserve_source=None):
        Fake.built += 1
        self.config, self.preserved = config, preserve_source

    def load_preserved(self, preserve_source=None):
        self.preserved = preserve_source


def test_service_is_reused_per_configuration_and_swaps_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(dr, 'ENGINES', {'basic': Fake, 'conventions': Fake})
    monkeypatch.setattr(dr, '_SERVICES', {})
    Fake.built = 0
    a = tmp_path / 'a.json'; a.write_text('{"x": 1}', 'utf8')
    b = tmp_path / 'b.json'; b.write_text('{"x": 2}', 'utf8')
    first = dr._service('basic', a)
    assert dr._service('basic', a) is first and Fake.built == 1
    assert dr._service('basic', b) is not first and Fake.built == 2  # a new stage replaces the cached service
    conv = dr._service('conventions', a, 'legacy/A.parquet')
    assert conv.preserved == 'legacy/A.parquet'
    assert dr._service('conventions', a, 'legacy/B.parquet') is conv and conv.preserved == 'legacy/B.parquet'
    a.write_text('{"x": 3}', 'utf8')  # same path, changed content: never reuse a stale service
    assert dr._service('conventions', a, 'legacy/C.parquet') is not conv
